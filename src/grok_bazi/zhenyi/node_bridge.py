"""Run the original ZHENYI BlindJudgmentEngine through Node.js when available."""

from __future__ import annotations

import atexit
import json
from pathlib import Path
import shutil
import subprocess
import threading
from typing import Any, Dict, Optional

_RUNNER = Path(__file__).resolve().parent / "js" / "run_judgment.mjs"
_LOCK = threading.Lock()
_WORKER: Optional[subprocess.Popen] = None


def node_available() -> bool:
    return bool(shutil.which("node")) and _RUNNER.exists()


def _stop_worker() -> None:
    global _WORKER
    proc = _WORKER
    _WORKER = None
    if proc is None:
        return
    try:
        if proc.stdin:
            proc.stdin.close()
    except Exception:
        pass
    try:
        proc.terminate()
        proc.wait(timeout=1.5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


atexit.register(_stop_worker)


def _ensure_worker() -> Optional[subprocess.Popen]:
    global _WORKER
    if not node_available():
        return None
    if _WORKER is not None and _WORKER.poll() is None:
        return _WORKER
    try:
        _WORKER = subprocess.Popen(
            ["node", str(_RUNNER), "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
    except OSError:
        _WORKER = None
    return _WORKER


def analyze_with_node(chart: Dict[str, Any], timeout: float = 8.0) -> Optional[Dict[str, Any]]:
    if not node_available():
        return None
    payload = json.dumps(chart, ensure_ascii=False) + "\n"
    with _LOCK:
        proc = _ensure_worker()
        if proc is None or proc.stdin is None or proc.stdout is None:
            return None
        try:
            proc.stdin.write(payload.encode("utf-8"))
            proc.stdin.flush()
            line = proc.stdout.readline()
        except (OSError, ValueError):
            _stop_worker()
            return None
    if not line:
        _stop_worker()
        return None
    try:
        result = json.loads(line.decode("utf-8"))
    except json.JSONDecodeError:
        return None
    if isinstance(result, dict) and result.get("ok"):
        result["runtime"] = "zhenyi-original-node"
        return result
    return None
