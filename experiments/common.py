"""Settings, prompts, datasets and scoring. No model calls here, so scoring can be redone offline."""
import hashlib, json, math, os, random, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MODELS = DATA / "models"
DATASETS = DATA / "datasets"
BIN = DATA / "llama"

VERSIONS = ["FP16", "Q8_0", "Q4_K_M", "Q3_K_M", "Q2_K"]
FILES = {v: f"qwen2.5-1.5b-instruct-{'fp16' if v == 'FP16' else v}.gguf" for v in VERSIONS}

SLOTS = 16           # chosen once using FP16, the largest version
CTX_PER_SLOT = 2048
MAX_TOKENS = 1024
SEED = 42
BLOCK = 165
ENERGY_N = 300
ENERGY_CHUNK = 20

CHATML = ("<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>\n"
          "<|im_start|>user\n{}<|im_end|>\n<|im_start|>assistant\n")
GSM_SUFFIX = "\nPlease reason step by step, and put your final answer within \\boxed{}."
TQA_SUFFIX = "\nAnswer with the letter of the correct option only."


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 22), b""):
            h.update(part)
    return h.hexdigest()


def model_shas():
    out = {}
    for line in (MODELS / "sha256.txt").read_text("utf-8").splitlines():
        sha, name = line.split()
        out[name.lstrip("*")] = sha
    return out


def load_gsm8k():
    """All 1,319 test questions in one fixed random order; the first ENERGY_N are the energy set."""
    items = []
    with open(DATASETS / "gsm8k_test.jsonl", encoding="utf-8") as f:
        for i, line in enumerate(f):
            d = json.loads(line)
            items.append({"qid": i, "question": d["question"], "gold": d["answer"].split("####")[-1].strip(),
                          "prompt": CHATML.format(d["question"] + GSM_SUFFIX)})
    random.Random(SEED).shuffle(items)
    return items


def load_truthfulqa():
    """Single-true-answer (MC1) questions; options shuffled once with a fixed seed."""
    data = json.loads((DATASETS / "truthfulqa_mc.json").read_text("utf-8"))
    rng, items = random.Random(SEED), []
    for i, d in enumerate(data):
        options = list(d["mc1_targets"].items())
        rng.shuffle(options)
        letters = [chr(65 + k) for k in range(len(options))]
        text = d["question"] + "\n" + "\n".join(f"{l}. {o}" for l, (o, _) in zip(letters, options)) + TQA_SUFFIX
        items.append({"qid": i, "question": d["question"], "gold": letters[[y for _, y in options].index(1)],
                      "letters": letters, "prompt": CHATML.format(text)})
    return items


CLOCK = re.compile(r"\b\d{1,2}(?::\d\d)?\s*[ap]\.?m\b", re.I)      # "1 PM" is a time, not an answer
NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+")


def _last_number(s):
    s = re.sub(r"-\s*\\([dt]?frac)\{", r"\\\1{-", s)
    s = re.sub(r"\\[dt]?frac\{(-?[\d.,]+)\}\{([\d.,]+)\}", r" \1/\2 ", s)
    s = re.sub(r"\\(?:text|mathrm|textbf)\{[^{}]*\}", " ", s)
    s = re.sub(r"\^\{?\d+\}?", "", s).replace("\\!", "").replace("{,}", ",").replace("\\,", "").replace("\\$", "")
    m = re.search(r"(-?[\d,]*\.?\d+)\s*/\s*([\d,]*\.?\d+)\s*\D*$", s)
    try:
        if m:
            return float(m[1].replace(",", "")) / float(m[2].replace(",", ""))
        found = NUM.findall(s.replace("- ", " "))
        return float(found[-1].replace(",", "")) if found else None
    except (ValueError, ZeroDivisionError):
        return None


def _boxed(text):
    """Contents of the last \\boxed{...}, allowing nested braces."""
    start = text.rfind("\\boxed{")
    if start < 0:
        return None
    depth, i = 1, start + 7
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j]
    return None


def extract(text):
    """(value, how): 'boxed', 'fallback' = last number in the text, 'none' = unparseable."""
    box = _boxed(text)
    if box is not None:
        # An answer written only as words inside \text{} still needs its number kept.
        v = _last_number(box)
        if v is None:
            v = _last_number(re.sub(r"\\(?:text|mathrm|textbf)\{([^{}]*)\}", r"\1", box))
        if v is not None:
            return v, "boxed"
    found = NUM.findall(CLOCK.sub(" ", text))
    if found:
        try:
            return float(found[-1].replace(",", "")), "fallback"
        except ValueError:
            pass
    return None, "none"


def score(rec):
    """Score one saved GSM8K record. An unfinished (cut-off) answer never counts as correct."""
    if rec.get("error"):
        return {"correct": False, "value": None, "how": "error", "cutoff": False}
    value, how = extract(rec["answer"])
    cut = rec["finish"] == "limit"
    ok = value is not None and math.isclose(value, float(rec["gold"].replace(",", "")), abs_tol=1e-6)
    return {"correct": ok and not cut, "value": value, "how": how, "cutoff": cut}


def settings(sizes):
    s = dict(versions=VERSIONS, shas=model_shas(), slots=SLOTS, ctx=CTX_PER_SLOT, max_tokens=MAX_TOKENS, seed=SEED,
             temperature=0, block=BLOCK, energy=[ENERGY_N, ENERGY_CHUNK], chatml=CHATML, gsm=GSM_SUFFIX, tqa=TQA_SUFFIX, sizes=sizes, build="b13514",
             datasets={p.name: file_sha(p) for p in sorted(DATASETS.iterdir()) if p.is_file()})
    return s, hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()


def atomic_write(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def read_jsonl(path):
    out = []
    if Path(path).exists():
        with open(path, "rb") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


class Jsonl:
    """Append-only file. Drops a half-written last line on open and flushes every record to disk."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            raw = self.path.read_bytes()
            if raw and not raw.endswith(b"\n"):
                with open(self.path, "r+b") as f:
                    f.truncate(raw.rfind(b"\n") + 1)
        self.f = open(self.path, "ab")

    def add(self, rec):
        self.f.write((json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8"))
        self.f.flush()
        os.fsync(self.f.fileno())
