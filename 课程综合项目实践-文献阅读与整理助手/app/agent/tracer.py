"""Trace creation, step recording and persistence."""
import json
import re
import threading
import time

from .. import config

_lock = threading.Lock()
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
INDEX_FILE = config.TRACES_DIR / "index.json"


def _trace_files():
    if not config.TRACES_DIR.exists():
        return []
    return [path for path in config.TRACES_DIR.glob("*.json") if path.name != "index.json"]


def _next_serial():
    return len(_trace_files()) + 1


def create(question, intent, routing_reason=""):
    """Create an in-memory trace object."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    trace = {
        "trace_id": f"{stamp}-{intent}-{_next_serial():03d}",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "question": question,
        "intent": intent,
        "routing_reason": routing_reason,
        "skill_triggered": None,
        "steps": [],
        "retrieved": [],
        "citations": [],
        "answer": "",
        "termination": "running",
        "duration_ms": 0,
        "mode": "",
        "_started": time.time(),
    }
    return trace


def add_step(trace, name, status="ok", detail="", duration_ms=None):
    """Append one step to the trace timeline."""
    trace["steps"].append({
        "name": name,
        "status": status,
        "detail": detail,
        "duration_ms": duration_ms,
    })
    return trace


def complete(trace, termination, answer="", citations=None, retrieved=None, mode=""):
    """Finalize a trace with result fields and elapsed time."""
    trace["termination"] = termination
    trace["answer"] = answer or ""
    trace["citations"] = citations or []
    trace["retrieved"] = retrieved or []
    trace["mode"] = mode
    trace["duration_ms"] = int((time.time() - trace.get("_started", time.time())) * 1000)

    if not trace["steps"] or trace["steps"][-1]["name"] != "check_termination":
        trace["steps"].append({
            "name": "check_termination",
            "status": "ok" if termination in {"answer_found", "refused"} else "error",
            "detail": termination,
            "duration_ms": None,
        })
    return trace


def save(trace):
    """Persist the trace JSON and refresh traces/index.json."""
    config.TRACES_DIR.mkdir(parents=True, exist_ok=True)
    payload = {key: value for key, value in trace.items() if not key.startswith("_")}
    target = config.TRACES_DIR / f"{payload['trace_id']}.json"
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)

    with _lock:
        try:
            with open(INDEX_FILE, "r", encoding="utf-8") as handle:
                index = json.load(handle)
        except (OSError, json.JSONDecodeError):
            index = {"traces": []}

        entries = [item for item in index.get("traces", []) if item.get("trace_id") != payload["trace_id"]]
        entries.insert(0, {
            "trace_id": payload["trace_id"],
            "question": payload["question"],
            "intent": payload["intent"],
            "skill_triggered": payload["skill_triggered"],
            "termination": payload["termination"],
            "created_at": payload["created_at"],
            "duration_ms": payload["duration_ms"],
        })
        index["traces"] = entries[:50]
        with open(INDEX_FILE, "w", encoding="utf-8") as handle:
            json.dump(index, handle, ensure_ascii=False, indent=2)

    return target


def list_traces(limit=20):
    """Return recent trace summaries."""
    if not INDEX_FILE.exists():
        return []
    try:
        with open(INDEX_FILE, "r", encoding="utf-8") as handle:
            index = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return []
    return index.get("traces", [])[:limit]


def load_trace(trace_id):
    """Load one trace file, rejecting unsafe IDs."""
    if not trace_id or not SAFE_ID.match(trace_id):
        return None
    path = config.TRACES_DIR / f"{trace_id}.json"
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None