"""Overnight benchmark runner. Needs no network and no Claude. Safe to kill and rerun: it resumes.

  python experiments/overnight.py                     real run (data/runs/main)
  python experiments/overnight.py --run mini --mini 3 every stage, 3 questions per version
  python experiments/overnight.py --run rehearsal --rehearse 20
"""
import argparse, ctypes, datetime as dt, json, os, queue, re, socket, subprocess, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil, pynvml, requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c
import summarize

NOWIN = subprocess.CREATE_NO_WINDOW
TIMEOUT = 300
HOT, COOL = 87, 75


class OutOfTime(Exception): pass
class BlockFailed(Exception): pass


class Monitor(threading.Thread):
    """Samples GPU power, temperature and memory twice a second; also decides when to pause."""
    def __init__(self, out):
        super().__init__(daemon=True)
        pynvml.nvmlInit()
        self.h = pynvml.nvmlDeviceGetHandleByIndex(0)
        self.file = open(out / "power.csv", "a", encoding="utf-8")
        self.samples, self.lock = [], threading.Lock()
        self.vram_peak = self.temp = 0
        self.hot = False
        self.ac = True

    def energy(self):
        return pynvml.nvmlDeviceGetTotalEnergyConsumption(self.h) / 1000

    def vram(self):
        return pynvml.nvmlDeviceGetMemoryInfo(self.h).used / 2**20

    def run(self):
        n = 0
        while True:
            try:
                t, w = time.time(), pynvml.nvmlDeviceGetPowerUsage(self.h) / 1000
                self.temp, v = pynvml.nvmlDeviceGetTemperature(self.h, 0), self.vram()
                self.vram_peak = max(self.vram_peak, v)
                self.hot = self.temp >= HOT or (self.hot and self.temp >= COOL)
                with self.lock:
                    self.samples.append((t, w))
                    del self.samples[:-20000]
                self.file.write(f"{t:.2f},{w:.2f},{self.temp},{v:.0f}\n")
                if n % 10 == 0:
                    b = psutil.sensors_battery()
                    self.ac = b is None or bool(b.power_plugged)
                    self.file.flush()
            except Exception:
                pass                      # a missing sample marks that energy reading invalid
            n += 1
            time.sleep(0.5)

    def check(self, t0, t1, joules):
        """Cross-check the energy counter against the power samples."""
        with self.lock:
            s = [x for x in self.samples if t0 - 1 <= x[0] <= t1 + 1]
        times = [t0] + [t for t, _ in s] + [t1]
        gap = max(b - a for a, b in zip(times, times[1:]))
        sampled = sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(s, s[1:]))
        valid = joules > 0 and gap < 5 and len(s) > 1
        return {"valid": valid, "max_gap_s": round(gap, 2), "sampled_j": round(sampled, 1)}


class Server:
    """One llama-server process, restarted when it dies or hangs."""
    def __init__(self, run):
        self.run, self.p, self.gen, self.lock = run, None, 0, threading.RLock()
        self.pidfile = run.out / "server.pid"
        self.args = None
        self.kill_orphan()

    def kill_orphan(self):
        """Stop a llama-server left over from a killed run of this script, and only that one."""
        try:
            pid, created = json.loads(self.pidfile.read_text())
            p = psutil.Process(pid)
            if p.name().lower().startswith("llama-") and abs(p.create_time() - created) < 2:
                p.kill(); p.wait(20)
                self.run.log(f"stopped leftover llama-server {pid}")
        except Exception:
            pass

    def start(self, version, slots, ctx, gpu=True, threads=None):
        with self.lock:
            self.stop()
            self.args = (version, slots, ctx, gpu, threads)
            time.sleep(1.5)
            self.baseline = self.run.mon.vram()
            self.run.mon.vram_peak = 0
            self._launch()

    def _launch(self):
        version, slots, ctx, gpu, threads = self.args
        model = c.MODELS / c.FILES[version]
        for port in range(8091, 8191):
            with socket.socket() as s:
                try:
                    s.bind(("127.0.0.1", port)); break
                except OSError:
                    continue
        self.url = f"http://127.0.0.1:{port}"
        cmd = [str(c.BIN / "llama-server.exe"), "-m", str(model), "-c", str(ctx * slots), "-np", str(slots),
               "--no-kv-unified", "-fit", "off", "-fa", "on", "--no-cache-prompt", "-cram", "0", "--offline",
               "--seed", str(c.SEED), "--host", "127.0.0.1", "--port", str(port), "-lv", "4"]
        cmd += ["-ngl", "99"] if gpu else ["--device", "none", "-ngl", "0"]
        if threads:
            cmd += ["-t", str(threads), "-tb", str(threads)]
        logpath = self.run.out / "logs" / f"server-{version}.log"
        with open(logpath, "wb") as lg:
            self.p = subprocess.Popen(cmd, stdout=lg, stderr=lg, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        self.gen += 1
        c.atomic_write(self.pidfile, json.dumps([self.p.pid, psutil.Process(self.p.pid).create_time()]))
        end = time.time() + 180
        while time.time() < end:
            if self.p.poll() is not None:
                raise RuntimeError(f"{version}: llama-server exited with {self.p.returncode} while loading")
            if self.healthy():
                break
            time.sleep(0.5)
        else:
            raise RuntimeError(f"{version}: llama-server did not become ready")
        self.verify(version, slots, ctx, gpu, model, logpath)
        self.post("/completion", {"prompt": c.CHATML.format("Say hello."), "n_predict": 8, "temperature": 0}, 120)

    def verify(self, version, slots, ctx, gpu, model, logpath):
        pr = requests.get(self.url + "/props", timeout=10).json()
        if Path(pr["model_path"]).name != model.name or model.stat().st_size != self.run.sizes[version]:
            raise RuntimeError(f"{version}: wrong model file loaded: {pr['model_path']}")
        if pr["total_slots"] != slots or pr["default_generation_settings"]["n_ctx"] < ctx:
            raise RuntimeError(f"{version}: {pr['total_slots']} slots x {pr['default_generation_settings']['n_ctx']} ctx")
        tpl = self.post("/apply-template", {"messages": [{"role": "user", "content": "hi"}]}, 20)["prompt"]
        if tpl != c.CHATML.format("hi"):
            raise RuntimeError(f"{version}: chat template differs from the fixed prompt")
        m = re.search(r"offloaded (\d+)/(\d+) layers", logpath.read_text("utf-8", "replace"))
        if gpu and (not m or m[1] != m[2]):
            raise RuntimeError(f"{version}: not all layers on GPU ({m and m[0]})")
        if not gpu and m and m[1] != "0":
            raise RuntimeError(f"{version}: CPU test is using the GPU")

    def healthy(self):
        try:
            return requests.get(self.url + "/health", timeout=5).ok
        except requests.RequestException:
            return False

    def post(self, path, body, timeout=TIMEOUT):
        r = requests.post(self.url + path, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()

    def recover(self, gen, why):
        """Called after a failed request. Restarts once even if many requests failed together."""
        with self.lock:
            if gen != self.gen:
                return
            time.sleep(1)
            if self.p.poll() is None and "imeout" not in why and self.healthy():
                return
            self.run.log(f"restarting llama-server for {self.args[0]}: {why[:150]}")
            self.run.restarts += 1
            self._kill()
            self._launch()

    def _kill(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
            self.p.wait(30)

    def stop(self):
        with self.lock:
            self._kill()
            self.p = None


class Run:
    def __init__(self, a):
        self.a = a
        self.out = c.DATA / "runs" / a.run
        (self.out / "logs").mkdir(parents=True, exist_ok=True)
        self.logf = open(self.out / "run.log", "a", encoding="utf-8")
        self.take_lock()
        self.restarts = self.errors = 0
        self.stage, self.progress, self.eta = "starting", "", ""
        self.skipped, self.files, self.wlock = [], {}, threading.Lock()
        self.sizes = {v: (c.MODELS / c.FILES[v]).stat().st_size for v in c.VERSIONS}
        self.check_settings()
        self.mon = Monitor(self.out)
        self.mon.start()
        self.srv = Server(self)

    # ---- housekeeping
    def log(self, msg):
        self.logf.write(f"{dt.datetime.now():%m-%d %H:%M:%S} {msg}\n")
        self.logf.flush()

    def take_lock(self):
        f = self.out.parent / "run.lock"
        if f.exists():
            try:
                pid, created = json.loads(f.read_text())
                if abs(psutil.Process(pid).create_time() - created) < 2:
                    self.log("another copy is already running; this one is exiting")
                    sys.exit("Already running. See status.txt")
            except (psutil.Error, ValueError):
                pass
        c.atomic_write(f, json.dumps([os.getpid(), psutil.Process().create_time()]))

    def check_settings(self):
        s, h = c.settings(self.sizes)
        s["mode"] = [self.a.mini, self.a.rehearse]
        f = self.out / "settings.json"
        now = dt.datetime.now()
        if f.exists():
            old = json.loads(f.read_text("utf-8"))
            if old["hash"] != h or old["mode"] != s["mode"]:
                self.log("settings changed since this run started; refusing to resume")
                sys.exit("Settings changed since this run started. Refusing to resume; use a new --run name.")
            self.deadline = old["deadline"]
        else:
            self.deadline = 0
        if self.a.deadline or not self.deadline:
            hh, mm = map(int, (self.a.deadline or "07:30").split(":"))
            end = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            self.deadline = (end if end > now else end + dt.timedelta(days=1)).timestamp()
        c.atomic_write(f, json.dumps({**s, "hash": h, "deadline": self.deadline}, indent=1))
        self.stop_at = self.deadline - 600      # last 10 minutes are for the summary

    def file(self, name):
        if name not in self.files:
            self.files[name] = c.Jsonl(self.out / f"{name}.jsonl")
        return self.files[name]

    def save(self, name, rec):
        with self.wlock:
            self.file(name).add(rec)

    def status(self, done=False):
        left = (self.stop_at - time.time()) / 3600
        c.atomic_write(self.out / "status.txt", "\n".join([
            f"Updated:  {dt.datetime.now():%Y-%m-%d %H:%M:%S}", f"Stage:    {'FINISHED' if done else self.stage}",
            f"Progress: {self.progress}", f"Errors:   {self.errors}   Server restarts: {self.restarts}",
            f"GPU:      {self.mon.temp} C{'  PAUSED (hot)' if self.mon.hot else ''}{'' if self.mon.ac else '  PAUSED (on battery)'}",
            f"Estimated finish of this stage: {self.eta or 'n/a'}", f"Hard stop: {dt.datetime.fromtimestamp(self.deadline):%a %H:%M} ({max(left, 0):.1f} h left)",
            f"Skipped:  {'; '.join(self.skipped) or 'none'}"]) + "\n")

    def paused(self):
        return self.mon.hot or not self.mon.ac

    def summary(self):
        try:
            summarize.build(self.out, self.skipped)
        except Exception:
            self.log("summary failed: " + traceback.format_exc()[-600:])

    # ---- asking questions
    def ask(self, item, body, timeout=TIMEOUT):
        """One question with up to 3 attempts. Returns (response or None, attempts, error)."""
        err = ""
        for attempt in range(1, 4):
            gen = self.srv.gen
            try:
                with self.srv.lock:      # wait here while a restart is in progress
                    gen = self.srv.gen
                return self.srv.post("/completion", {"prompt": item["prompt"], "temperature": 0, "seed": c.SEED,
                                                     "cache_prompt": False, **body}, timeout), attempt, ""
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                try:
                    self.srv.recover(gen, err)
                except Exception as e2:
                    err = f"restart failed: {e2}"
                    self.log(err)
        return None, 3, err

    def questions(self, stage, version, items, workers, block):
        """Run one version over some questions, saving every answer as it arrives."""
        done = {r["qid"] for r in c.read_jsonl(self.out / f"{stage}.jsonl") if r["version"] == version and not r.get("error")}
        todo = [q for q in items if q["qid"] not in done]
        if not todo:
            return
        self.srv.start(version, workers, c.CTX_PER_SLOT)
        tqa = stage == "truthfulqa"
        body = {"n_predict": 1, "n_probs": 60} if tqa else {"n_predict": c.MAX_TOKENS}
        q, state, lock = queue.SimpleQueue(), {"row": 0, "inflight": 0, "n": 0, "tokens": 0}, threading.Lock()
        for x in todo:
            q.put(x)
        stop = threading.Event()

        def worker():
            while not stop.is_set() and time.time() < self.stop_at:
                if self.paused():
                    time.sleep(1); continue
                with lock:
                    try:
                        x = q.get_nowait()
                    except queue.Empty:
                        return
                    state["inflight"] += 1
                t0, e0, ac = time.time(), self.mon.energy(), self.mon.ac
                try:
                    r, attempts, err = self.ask(x, body)
                    t1, e1 = time.time(), self.mon.energy()
                    rec = {"version": version, "qid": x["qid"], "block": block, "gold": x["gold"], "prompt": x["prompt"],
                           "t0": t0, "t1": t1, "attempts": attempts, "temp": self.mon.temp, "slots": workers}
                    if r is None:
                        rec["error"] = err
                    else:
                        tm = r["timings"]
                        rec.update(answer=r["content"], finish=r["stop_type"], truncated=r["truncated"], n_prompt=r["tokens_evaluated"],
                                   n_out=r["tokens_predicted"], prompt_ms=tm["prompt_ms"], gen_ms=tm["predicted_ms"])
                        if tqa:
                            top = {p["token"].strip(): p["logprob"] for p in reversed(r["completion_probabilities"][0]["top_logprobs"])}
                            rec["logprobs"] = {l: top[l] for l in x["letters"] if l in top}
                            rec["choice"] = max(rec["logprobs"], key=rec["logprobs"].get) if rec["logprobs"] else None
                        if workers == 1:
                            chk = self.mon.check(t0, t1, e1 - e0)
                            rec.update(joules=e1 - e0, energy_valid=chk["valid"] and attempts == 1 and ac and self.mon.ac)
                    self.save(stage, rec)
                    with lock:
                        state["n"] += 1
                        state["tokens"] += rec.get("n_out", 0)
                        state["row"] = state["row"] + 1 if r is None else 0
                        if r is None:
                            self.errors += 1
                            self.log(f"{stage} {version} question {x['qid']} failed 3 times: {err[:200]}")
                        if state["row"] >= 5:
                            stop.set()
                finally:
                    with lock:
                        state["inflight"] -= 1

        def segment(t0, e0, n0, k0):
            t1, e1 = time.time(), self.mon.energy()
            with lock:
                n, k = state["n"] - n0, state["tokens"] - k0
            self.save("energy", {"stage": stage, "version": version, "block": block, "t0": t0, "t1": t1, "joules": e1 - e0,
                                 "answers": n, "tokens": k, "vram_peak": self.mon.vram_peak, "vram_base": self.srv.baseline,
                                 **self.mon.check(t0, t1, e1 - e0)})

        began, last = time.time(), 0
        with ThreadPoolExecutor(workers) as ex:
            jobs = [ex.submit(worker) for _ in range(workers)]
            seg = None
            while not all(j.done() for j in jobs):
                time.sleep(0.1)
                if self.paused() and not state["inflight"]:     # do not count paused time as energy
                    if seg:
                        segment(*seg); seg = None
                        self.log(f"paused: {self.mon.temp} C, AC power {self.mon.ac}")
                elif seg is None:
                    seg = (time.time(), self.mon.energy(), state["n"], state["tokens"])
                elif time.time() - seg[0] > 30:
                    segment(*seg)
                    seg = (time.time(), self.mon.energy(), state["n"], state["tokens"])
                if time.time() - last > 5:
                    last = time.time()
                    self.progress = f"{self.where}, {version}: {state['n']}/{len(todo)} questions in this block"
                    self.status()
            if seg:
                segment(*seg)
        for j in jobs:
            j.result()
        self.rate[(stage, version)] = (time.time() - began + 10) / max(state["n"], 1)
        if state["row"] >= 5:
            raise BlockFailed("5 errors in a row")
        if state["n"] < len(todo):
            raise OutOfTime()

    def blocks(self, stage, items, size, workers, default_rate):
        """Blocks in rotating version order. A block only starts if every version can finish it."""
        self.rate = {}
        parts = [items[i:i + size] for i in range(0, len(items), size)]
        if len(parts) > 1 and len(parts[-1]) < size / 2:
            parts[-2] += parts.pop()
        for attempt in (1, 2):           # second pass retries anything that failed
            for b, part in enumerate(parts):
                order = c.VERSIONS[b % 5:] + c.VERSIONS[:b % 5]
                recs = {(r["version"], r["qid"]) for r in c.read_jsonl(self.out / f"{stage}.jsonl") if not r.get("error")}
                def need(vs):
                    return sum((self.rate.get((stage, v)) or default_rate) * sum((v, q["qid"]) not in recs for q in part) for v in vs)
                total = need(order)
                if not total:
                    continue
                if time.time() + total * 1.1 > self.stop_at:
                    self.skip(f"{stage} block {b + 1} onward: not enough time left")
                    return
                self.where = f"{stage} block {b + 1} of {len(parts)}"
                self.stage = self.where
                self.eta = f"{dt.datetime.fromtimestamp(time.time() + total * (len(parts) - b)):%H:%M}"
                for v in order:
                    try:
                        self.questions(stage, v, part, workers, b)
                    except OutOfTime:
                        self.skip(f"{stage} block {b + 1} {v}: deadline reached")
                        return
                    except Exception as e:
                        self.log(f"{self.where} {v} skipped: " + traceback.format_exc()[-500:])
                        if attempt == 2:
                            self.skip(f"{self.where} {v}: {type(e).__name__}: {e}")
                self.log(f"finished {self.where}")
                self.srv.stop()
                self.summary()

    def skip(self, why):
        self.skipped.append(why)
        self.log("SKIPPED " + why)

    # ---- stages
    def idle(self):
        if c.read_jsonl(self.out / "idle.jsonl"):
            return
        self.stage = "idle power"; self.status()
        secs = 60 if not self.a.mini else 5
        time.sleep(5)
        t0, e0 = time.time(), self.mon.energy()
        time.sleep(secs)
        t1, e1 = time.time(), self.mon.energy()
        self.save("idle", {"watts": (e1 - e0) / (t1 - t0), **self.mon.check(t0, t1, e1 - e0)})

    def perplexity(self):
        self.stage = "perplexity"
        for v in c.VERSIONS:
            if any(r["version"] == v for r in c.read_jsonl(self.out / "perplexity.jsonl")):
                continue
            if time.time() + 400 > self.stop_at:
                return self.skip(f"perplexity {v} onward: not enough time left")
            self.gate(); self.progress = v; self.status()
            cmd = [str(c.BIN / "llama-perplexity.exe"), "-m", str(c.MODELS / c.FILES[v]), "-f", str(c.DATASETS / "wiki.test.raw"),
                   "-ngl", "99", "-c", "512", "-b", "2048", "--offline"] + (["--chunks", "5"] if self.a.mini else [])
            try:
                with open(self.out / "logs" / f"ppl-{v}.log", "w+b") as lg:
                    p = subprocess.Popen(cmd, stdout=lg, stderr=lg, stdin=subprocess.DEVNULL, creationflags=NOWIN)
                    c.atomic_write(self.srv.pidfile, json.dumps([p.pid, psutil.Process(p.pid).create_time()]))
                    try:
                        p.wait(1200)
                    finally:
                        if p.poll() is None:
                            p.kill()
                    lg.seek(0)
                    m = re.search(r"Final estimate: PPL\s*=\s*([\d.]+)\s*\+/-\s*([\d.]+)", lg.read().decode("utf-8", "replace"))
                self.save("perplexity", {"version": v, "ppl": float(m[1]), "err": float(m[2])})
            except Exception as e:
                self.skip(f"perplexity {v}: {type(e).__name__}: {e}")
        self.summary()

    def gate(self):
        while self.paused() and time.time() < self.stop_at:
            self.status(); time.sleep(2)

    def speed(self, device):
        """Fixed-length prompts, 64 generated tokens, one at a time, no caching."""
        gpu, reps = device == "gpu", 1 if self.a.mini else 5 if device == "gpu" else 2
        self.stage = f"speed ({device})"
        text = (c.DATASETS / "wiki.test.raw").read_text("utf-8")[:40000]
        have = {(r["device"], r["version"], r["n"], r["rep"]) for r in c.read_jsonl(self.out / "speed.jsonl")}
        for v in c.VERSIONS:
            todo = [(n, k) for k in range(reps) for n in ((128, 512, 2048) if gpu else (128, 512)) if (device, v, n, k) not in have]
            if not todo:
                continue
            if time.time() + 300 > self.stop_at:
                return self.skip(f"speed ({device}) {v} onward: not enough time left")
            try:
                self.progress = v; self.status()
                self.srv.start(v, 1, 4096, gpu, None if gpu else 4)
                toks = self.srv.post("/tokenize", {"content": text}, 60)["tokens"]
                rss = psutil.Process(self.srv.p.pid)
                for n, k in todo:
                    self.gate()
                    r, _, err = self.ask({"prompt": toks[k * 2048:k * 2048 + n]}, {"n_predict": 64, "ignore_eos": True})
                    if r is None:
                        raise RuntimeError(err)
                    tm = r["timings"]
                    self.save("speed", {"device": device, "version": v, "n": n, "rep": k, "prompt_tokens": r["tokens_evaluated"],
                                        "ttft_ms": tm["prompt_ms"] + tm["predicted_per_token_ms"], "prompt_tps": tm["prompt_per_second"],
                                        "gen_tps": tm["predicted_per_second"], "vram_delta": self.mon.vram_peak - self.srv.baseline,
                                        "ram_mb": rss.memory_info().peak_wset / 2**20})
            except Exception as e:
                self.skip(f"speed ({device}) {v}: {type(e).__name__}: {e}")
        self.srv.stop()
        self.summary()

    def preflight(self):
        if not self.mon.ac:
            sys.exit("Plug in the charger first.")
        if psutil.disk_usage(str(c.ROOT)).free < 5 * 2**30:
            sys.exit("Less than 5 GB of disk space free.")
        try:                              # unload Ollama models if Ollama is running
            for m in requests.get("http://127.0.0.1:11434/api/ps", timeout=3).json().get("models", []):
                requests.post("http://127.0.0.1:11434/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=30)
                self.log(f"unloaded Ollama model {m['name']}")
                time.sleep(3)
        except Exception:
            pass
        free = 6141 - self.mon.vram()
        if free < 4400:
            sys.exit(f"Only {free:.0f} MiB of GPU memory free; FP16 needs about 4,100. Close other GPU programs.")

    def main(self):
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # keep Windows awake
        self.log(f"started, pid {os.getpid()}, deadline {dt.datetime.fromtimestamp(self.deadline)}")
        time.sleep(1.5)
        self.preflight()
        gsm, tqa = c.load_gsm8k(), c.load_truthfulqa()
        m, r = self.a.mini, self.a.rehearse
        if r:
            stages = [("gsm8k batched", lambda: self.blocks("batch", gsm[-r:], r, c.SLOTS, 1.5))]
        else:
            stages = [("idle power", self.idle),
                      ("energy", lambda: self.blocks("single", gsm[:m or c.ENERGY_N], c.ENERGY_CHUNK, 1, 8)),
                      ("gsm8k batched", lambda: self.blocks("batch", gsm[:m or None], c.BLOCK, c.SLOTS, 1.5)),
                      ("perplexity", self.perplexity),
                      ("speed gpu", lambda: self.speed("gpu")), ("speed cpu", lambda: self.speed("cpu")),
                      ("truthfulqa", lambda: self.blocks("truthfulqa", tqa[:m or None], 800, c.SLOTS, 0.3))]
        try:
            for name, f in stages:
                if time.time() > self.stop_at:
                    self.skip(f"{name}: no time left"); continue
                try:
                    self.eta = ""
                    f()
                except Exception:
                    self.skip(f"{name}: stage failed, see run.log")
                    self.log(traceback.format_exc()[-1500:])
                finally:
                    self.srv.stop()
        finally:
            self.srv.stop()
            self.summary()
            self.status(done=True)
            self.log("finished")
            (self.out.parent / "run.lock").unlink(missing_ok=True)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="main")
    ap.add_argument("--mini", type=int, default=0)
    ap.add_argument("--rehearse", type=int, default=0)
    ap.add_argument("--deadline", help="HH:MM; default 07:30 on first launch, then remembered")
    a = ap.parse_args()
    if sys.stdout is None or a.run == "main":      # detached: no console to print to
        (c.DATA / "runs" / a.run).mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(c.DATA / "runs" / a.run / "console.log", "a", encoding="utf-8", buffering=1)
    Run(a).main()
