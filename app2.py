from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import psutil
import requests
import streamlit as st

DEFAULT_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
REQUEST_TIMEOUT = 3

st.set_page_config(
    page_title="Ollama Observatory",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.2rem; padding-bottom: 2.5rem; }
    div[data-testid="stMetric"] { border: 1px solid rgba(128,128,128,.20); padding: .6rem .8rem; border-radius: .7rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path: str, host: str, timeout: float = REQUEST_TIMEOUT) -> dict[str, Any] | None:
    try:
        response = requests.get(f"{host}{path}", timeout=timeout)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return None


def api_post(path: str, host: str, payload: dict[str, Any], timeout: float = REQUEST_TIMEOUT) -> dict[str, Any] | None:
    try:
        response = requests.post(f"{host}{path}", json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return None


def get_model_names(host: str) -> list[str]:
    data = api_get("/api/tags", host)
    if not data:
        return []
    return sorted({str(item.get("name") or item.get("model")) for item in data.get("models", []) if item.get("name") or item.get("model")})


def get_nvidia_stats() -> dict[str, Any]:
    """Read current NVIDIA GPU telemetry with nvidia-smi, if available."""
    base_fields = ["name", "utilization.gpu", "memory.used", "memory.total", "temperature.gpu"]
    fields_with_power = base_fields + ["power.draw"]
    command = [
        "nvidia-smi",
        f"--query-gpu={','.join(fields_with_power)}",
        "--format=csv,noheader,nounits",
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=2, check=False)
        if result.returncode != 0 or not result.stdout.strip():
            command[1] = f"--query-gpu={','.join(base_fields)}"
            result = subprocess.run(command, capture_output=True, text=True, timeout=2, check=False)
        if result.returncode != 0 or not result.stdout.strip():
            return {"available": False, "error": (result.stderr or result.stdout or "nvidia-smi returned no data").strip()}
        # The first GPU is used for this laptop-oriented starter app.
        parts = [p.strip() for p in result.stdout.strip().splitlines()[0].split(",")]
        if len(parts) < 5:
            return {"available": False, "error": f"Unexpected nvidia-smi output: {result.stdout.strip()}"}

        def parse_num(value: str) -> float | None:
            value = value.strip()
            if not value or value.upper() in {"N/A", "[N/A]", "NOT SUPPORTED"}:
                return None
            try:
                return float(value)
            except ValueError:
                return None

        return {
            "available": True,
            "name": parts[0],
            "gpu_util_pct": parse_num(parts[1]),
            "vram_used_mib": parse_num(parts[2]),
            "vram_total_mib": parse_num(parts[3]),
            "temperature_c": parse_num(parts[4]),
            "power_w": parse_num(parts[5]) if len(parts) > 5 else None,
        }
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return {"available": False, "error": str(exc)}


def get_system_stats() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=None)
    matching = []
    process_rss = 0
    process_cpu = 0.0
    for proc in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if "ollama" in name or "llama" in name:
                rss = getattr(proc.info.get("memory_info"), "rss", 0) or 0
                cpu = proc.info.get("cpu_percent") or 0.0
                process_rss += rss
                process_cpu += float(cpu)
                matching.append({"pid": proc.info.get("pid"), "name": proc.info.get("name"), "rss_mib": rss / (1024**2), "cpu_pct": cpu})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return {
        "cpu_pct": float(cpu_pct),
        "ram_used_gib": vm.used / (1024**3),
        "ram_total_gib": vm.total / (1024**3),
        "ram_pct": float(vm.percent),
        "ollama_rss_mib": process_rss / (1024**2),
        "ollama_cpu_pct": process_cpu,
        "ollama_processes": matching,
    }


def get_loaded_models(host: str) -> list[dict[str, Any]]:
    data = api_get("/api/ps", host)
    if not data:
        return []
    return data.get("models", []) or []


def get_cli_ps() -> str:
    try:
        result = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=3, check=False)
        return result.stdout.strip() or result.stderr.strip() or f"ollama ps exited with code {result.returncode}"
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return f"Could not run `ollama ps`: {exc}"


def fmt_num(value: Any, suffix: str = "", digits: int = 1) -> str:
    if value is None:
        return "N/A"
    try:
        return f"{float(value):,.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return "N/A"


def model_store_root() -> Path:
    override = os.environ.get("OLLAMA_MODELS")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".ollama" / "models"


def ollama_log_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "Ollama"
    return Path.home() / "AppData" / "Local" / "Ollama"


def find_manifests(root: Path) -> list[Path]:
    manifest_root = root / "manifests"
    if not manifest_root.exists():
        return []
    return sorted((p for p in manifest_root.rglob("*") if p.is_file()), key=lambda p: str(p).lower())


def safe_read_tail(path: Path, max_lines: int = 250, max_bytes: int = 1_000_000) -> str:
    try:
        if not path.is_file():
            return "File does not exist."
        size = path.stat().st_size
        with path.open("rb") as f:
            if size > max_bytes:
                f.seek(max(0, size - max_bytes))
            data = f.read(max_bytes).decode("utf-8", errors="replace")
        return "\n".join(data.splitlines()[-max_lines:])
    except OSError as exc:
        return f"Could not read file: {exc}"


def render_live_telemetry(host: str, enabled: bool, interval: float) -> None:
    @st.fragment(run_every=interval if enabled else None, parallel=True)
    def fragment_body() -> None:
        gpu = get_nvidia_stats()
        system = get_system_stats()
        loaded = get_loaded_models(host)
        now = datetime.now().strftime("%H:%M:%S")

        st.caption(f"Last sample: {now} · Poll interval: {interval:.1f}s · Sampling is observational and has some overhead.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("CPU utilization", fmt_num(system["cpu_pct"], "%"))
        c2.metric("System RAM", f"{system['ram_used_gib']:.2f} / {system['ram_total_gib']:.2f} GiB", f"{system['ram_pct']:.1f}% used")
        c3.metric("Ollama/runner RSS", fmt_num(system["ollama_rss_mib"], " MiB"))
        if gpu.get("available"):
            vram = "N/A"
            if gpu.get("vram_used_mib") is not None and gpu.get("vram_total_mib") is not None:
                vram = f"{gpu['vram_used_mib']:.0f} / {gpu['vram_total_mib']:.0f} MiB"
            c4.metric("GPU utilization", fmt_num(gpu.get("gpu_util_pct"), "%"), vram)
        else:
            c4.metric("GPU telemetry", "Unavailable", "Check NVIDIA driver / nvidia-smi")
            st.warning(f"Could not read NVIDIA telemetry: {gpu.get('error', 'unknown error')}")

        c5, c6, c7, c8 = st.columns(4)
        c5.metric("GPU", str(gpu.get("name", "Not detected")))
        c6.metric("GPU temperature", fmt_num(gpu.get("temperature_c"), " °C"))
        c7.metric("GPU power draw", fmt_num(gpu.get("power_w"), " W"))
        c8.metric("Ollama runner CPU", fmt_num(system.get("ollama_cpu_pct"), "%"))

        if "telemetry_history" not in st.session_state:
            st.session_state.telemetry_history = []
        hist = st.session_state.telemetry_history
        hist.append({
            "time": now,
            "CPU %": system["cpu_pct"],
            "RAM %": system["ram_pct"],
            "GPU %": gpu.get("gpu_util_pct"),
            "VRAM %": (100.0 * gpu["vram_used_mib"] / gpu["vram_total_mib"])
            if gpu.get("vram_used_mib") is not None and gpu.get("vram_total_mib") not in (None, 0) else None,
        })
        del hist[:-180]
        if len(hist) > 1:
            df = pd.DataFrame(hist).set_index("time")
            st.line_chart(df, height=230)
        else:
            st.info("The live chart will fill in as samples accumulate.")

        st.subheader("Ollama's loaded-model allocation")
        if loaded:
            rows = []
            for item in loaded:
                size = item.get("size")
                size_vram = item.get("size_vram")
                rows.append({
                    "Model": item.get("name") or item.get("model"),
                    "Reported size (GiB)": round(size / (1024**3), 3) if isinstance(size, (int, float)) else "N/A",
                    "Reported VRAM size (GiB)": round(size_vram / (1024**3), 3) if isinstance(size_vram, (int, float)) else "N/A",
                    "Context length": item.get("context_length", "N/A"),
                    "Expires at": item.get("expires_at", "N/A"),
                })
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("Ollama currently reports no loaded models. Send a chat message to load one.")

        with st.expander("Raw `ollama ps` output / CPU-GPU split"):
            st.code(get_cli_ps(), language="text")
        with st.expander("Ollama-related processes"):
            st.dataframe(system["ollama_processes"], use_container_width=True, hide_index=True) if system["ollama_processes"] else st.write("No process name matching Ollama/llama was found by this scan.")

    fragment_body()


def render_chat(host: str, model: str, system_prompt: str, temperature: float, context: int, max_tokens: int) -> None:
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "last_chat_metrics" not in st.session_state:
        st.session_state.last_chat_metrics = None

    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and message.get("metrics"):
                with st.expander("This response's inference metrics"):
                    st.json(message["metrics"])

    prompt = st.chat_input("Chat with your local model…")
    if not prompt:
        return

    st.session_state.chat_history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    request_messages = [{"role": "system", "content": system_prompt}] if system_prompt.strip() else []
    request_messages.extend({"role": m["role"], "content": m["content"]} for m in st.session_state.chat_history if m["role"] in {"user", "assistant"})
    payload = {
        "model": model,
        "messages": request_messages,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_ctx": int(context),
            "num_predict": int(max_tokens),
        },
    }
    response_text = ""
    error_message = None
    first_token_seconds = None
    start = time.perf_counter()
    final_obj: dict[str, Any] = {}
    with st.chat_message("assistant"):
        response_placeholder = st.empty()
        try:
            with requests.post(f"{host}/api/chat", json=payload, stream=True, timeout=(5, 600)) as response:
                response.raise_for_status()
                for raw_line in response.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    try:
                        obj = json.loads(raw_line)
                    except json.JSONDecodeError:
                        continue
                    content = (obj.get("message") or {}).get("content", "")
                    if content:
                        if first_token_seconds is None:
                            first_token_seconds = time.perf_counter() - start
                        response_text += content
                        response_placeholder.markdown(response_text + "▌")
                    if obj.get("done"):
                        final_obj = obj
                response_placeholder.markdown(response_text or "*(The model returned an empty response.)*")
        except requests.RequestException as exc:
            error_message = f"Could not reach Ollama at {host}: {exc}"
            response_placeholder.error(error_message)

    elapsed = time.perf_counter() - start
    metrics: dict[str, Any] = {
        "model": model,
        "client_wall_time_seconds": round(elapsed, 3),
        "client_time_to_first_content_seconds": round(first_token_seconds, 3) if first_token_seconds is not None else None,
        "temperature": temperature,
        "context_length_setting": int(context),
        "max_output_tokens_setting": int(max_tokens),
    }
    # Ollama reports durations in nanoseconds.
    duration_fields = ["total_duration", "load_duration", "prompt_eval_duration", "eval_duration"]
    for key in duration_fields:
        value = final_obj.get(key)
        metrics[key + "_seconds"] = round(value / 1e9, 4) if isinstance(value, (int, float)) else None
    metrics["prompt_tokens"] = final_obj.get("prompt_eval_count")
    metrics["generated_tokens"] = final_obj.get("eval_count")
    prompt_duration = final_obj.get("prompt_eval_duration")
    prompt_count = final_obj.get("prompt_eval_count")
    eval_duration = final_obj.get("eval_duration")
    eval_count = final_obj.get("eval_count")
    metrics["prompt_tokens_per_second"] = round(prompt_count / (prompt_duration / 1e9), 3) if isinstance(prompt_count, (int, float)) and isinstance(prompt_duration, (int, float)) and prompt_duration > 0 else None
    metrics["generated_tokens_per_second"] = round(eval_count / (eval_duration / 1e9), 3) if isinstance(eval_count, (int, float)) and isinstance(eval_duration, (int, float)) and eval_duration > 0 else None
    metrics["done_reason"] = final_obj.get("done_reason")
    metrics["error"] = error_message

    if not error_message:
        st.session_state.chat_history.append({"role": "assistant", "content": response_text, "metrics": metrics})
        st.session_state.last_chat_metrics = metrics
        st.rerun()
    else:
        st.session_state.last_chat_metrics = metrics


def render_model_inspector(host: str, model: str) -> None:
    st.subheader("Model metadata from Ollama")
    details = api_post("/api/show", host, {"model": model, "verbose": True}, timeout=10)
    if not details:
        st.error("Could not retrieve model details. Check that Ollama is running and the model tag is valid.")
        return

    d = details.get("details", {}) or {}
    mi = details.get("model_info", {}) or {}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Family", str(d.get("family", "N/A")))
    c2.metric("Parameters", str(d.get("parameter_size", "N/A")))
    c3.metric("Quantization", str(d.get("quantization_level", "N/A")))
    c4.metric("Format", str(d.get("format", "N/A")))

    st.markdown("#### Details")
    st.json(d)
    st.markdown("#### Model metadata / architecture fields")
    with st.expander("Inspect full model_info JSON"):
        st.json(mi)
    st.markdown("#### Effective Modelfile")
    st.caption("This is the Modelfile representation Ollama returns for the model; it is not necessarily the original author's source project file.")
    st.code(details.get("modelfile") or "No Modelfile returned by this Ollama version.", language="dockerfile")
    st.markdown("#### Runtime defaults exposed by Ollama")
    st.code(details.get("parameters") or "No parameters returned.", language="text")
    with st.expander("Prompt template"):
        st.code(details.get("template") or "No template returned.", language="text")
    with st.expander("Capabilities and license metadata"):
        st.write({"capabilities": details.get("capabilities"), "license": details.get("license")})


def render_local_files(host: str) -> None:
    root = model_store_root()
    log_root = ollama_log_root()
    st.subheader("Common Ollama locations on Windows")
    st.write("**Model store**", str(root))
    st.write("**Application/log directory**", str(log_root))
    st.caption("If you set OLLAMA_MODELS to a custom folder, the model-store path above reflects it. Ollama model blobs are binary weight data; the inspector lists their manifests and sizes rather than dumping binary contents.")
    st.markdown("#### Relevant environment configuration")
    env_names = ["OLLAMA_HOST", "OLLAMA_MODELS", "OLLAMA_KEEP_ALIVE", "OLLAMA_NUM_PARALLEL", "OLLAMA_MAX_LOADED_MODELS", "OLLAMA_CONTEXT_LENGTH", "CUDA_VISIBLE_DEVICES"]
    env_values = [{"Variable": name, "Value": os.environ.get(name, "(not set in dashboard process)")} for name in env_names]
    st.dataframe(env_values, use_container_width=True, hide_index=True)
    st.caption("Ollama may also be configured through Windows user/system environment variables or its startup environment. Values shown here are those inherited by this dashboard process, so '(not set)' does not prove Ollama uses a default.")

    st.markdown("#### Model manifests")
    manifests = find_manifests(root)
    if manifests:
        chosen = st.selectbox("Select a manifest", manifests, format_func=lambda p: str(p.relative_to(root)))
        try:
            parsed = json.loads(chosen.read_text(encoding="utf-8"))
            st.json(parsed)
        except (OSError, json.JSONDecodeError) as exc:
            st.warning(f"Could not parse manifest: {exc}")
        st.caption(f"Found {len(manifests)} manifest file(s).")
    else:
        st.info("No manifests found in the default model store. Check whether OLLAMA_MODELS points somewhere else, or whether models have been downloaded yet.")

    st.markdown("#### Log/config text files")
    candidates: list[Path] = []
    if log_root.exists():
        candidates.extend(p for p in log_root.rglob("*") if p.is_file() and (p.suffix.lower() in {".log", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini"}))
    # The model store can contain small text manifests; show these separately above.
    if candidates:
        chosen_log = st.selectbox("Select a log or text config file", sorted(candidates, key=lambda p: str(p).lower()), format_func=lambda p: str(p))
        st.code(safe_read_tail(chosen_log), language="text")
        st.download_button("Download selected text file", data=safe_read_tail(chosen_log, max_lines=5000, max_bytes=5_000_000), file_name=chosen_log.name)
    else:
        st.info("No .log/.txt/.json/.yaml/.yml/.toml/.ini files found under the usual Ollama application directory. You can still use the Modelfile and metadata inspector above.")

    st.markdown("#### Installed model list")
    tags = api_get("/api/tags", host)
    if tags and tags.get("models"):
        rows = []
        for item in tags["models"]:
            size = item.get("size")
            rows.append({
                "name": item.get("name"),
                "size_GiB": round(size / (1024**3), 3) if isinstance(size, (int, float)) else None,
                "modified_at": item.get("modified_at"),
                "digest": item.get("digest"),
                "details": item.get("details", {}),
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("Ollama's model list isn't reachable using the default host. Inspect the other tabs for any custom host setting.")


# Sidebar settings
st.sidebar.title("Experiment controls")
host = st.sidebar.text_input("Ollama API host", value=DEFAULT_HOST, help="Default local API: http://127.0.0.1:11434")
if not host.startswith(("http://", "https://")):
    host = "http://" + host
host = host.rstrip("/")

model_names = get_model_names(host)
if not model_names:
    st.sidebar.error("Ollama API not reachable or no model tags found.")
    st.sidebar.code("ollama list\nollama serve", language="powershell")
    model_names = ["qwen2.5:1.5b-instruct-q4_K_M"]
preferred = "qwen2.5:1.5b-instruct-q4_K_M"
default_index = model_names.index(preferred) if preferred in model_names else 0
selected_model = st.sidebar.selectbox("Model", model_names, index=default_index)
system_prompt = st.sidebar.text_area(
    "System prompt",
    value="You are a helpful technical assistant. Be precise; distinguish observed facts from hypotheses.",
    height=125,
)
temperature = st.sidebar.slider("Temperature", min_value=0.0, max_value=1.5, value=0.7, step=0.1)
context_length = st.sidebar.select_slider("Context length", options=[512, 1024, 2048, 4096, 8192, 16384], value=2048)
max_output = st.sidebar.select_slider("Maximum output tokens", options=[64, 128, 256, 512, 1024], value=256)
if st.sidebar.button("Clear chat", use_container_width=True):
    st.session_state.chat_history = []
    st.session_state.last_chat_metrics = None
    st.rerun()

st.title("🔬 Ollama Observatory")
st.caption("Local LLM chat + live host telemetry + model/config inspection. Intended for learning and controlled experiments.")

if api_get("/api/version", host) is None:
    st.error(f"Cannot reach Ollama at `{host}`. Make sure Ollama is installed and running, then verify that the API responds at `{host}/api/version`.")
    st.code("ollama list\nInvoke-RestMethod http://localhost:11434/api/version", language="powershell")

telemetry_tab, chat_tab, model_tab, files_tab = st.tabs(["Live telemetry", "Chat & experiments", "Model inspector", "Files & logs"])
with telemetry_tab:
    st.markdown("### Live hardware and model state")
    enabled = st.toggle("Auto-refresh telemetry", value=True, key="auto_telemetry")
    interval = st.select_slider("Poll interval", options=[0.5, 1.0, 2.0, 5.0], value=1.0, key="telemetry_interval")
    render_live_telemetry(host, enabled, float(interval))

with chat_tab:
    st.markdown("### Chat with the selected local model")
    st.caption("System prompt and sampling/context settings in the sidebar apply to the next request and its conversation history.")
    render_chat(host, selected_model, system_prompt, temperature, int(context_length), int(max_output))
    if st.session_state.get("last_chat_metrics"):
        with st.expander("Latest request metrics"):
            st.json(st.session_state.last_chat_metrics)

with model_tab:
    render_model_inspector(host, selected_model)

with files_tab:
    render_local_files(host)

st.divider()
st.caption("Interpretation note: GPU utilization and memory are device-wide, not per-layer metrics. Ollama's reported size/VRAM allocation and the `ollama ps` processor split are model-runtime estimates. For kernel timelines, operator-level profiling or memory-allocation traces, use NVIDIA Nsight Systems/Compute next.")
