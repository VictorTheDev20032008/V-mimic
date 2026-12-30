"""One-click Windows Desktop launcher for V-Mimic Studio v10.3."""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def _no_proxy_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _is_vmimic_alive(host: str, port: int, timeout: float = 1.5) -> bool:
    url = f"http://{host}:{port}/api/v10/status"
    try:
        with _no_proxy_opener().open(url, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return isinstance(data, dict) and ("embodiment" in data or "vault" in data or "scenario" in data)
    except Exception:
        return False


def _is_port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) != 0


def _pick_port(host: str, preferred: int = DEFAULT_PORT) -> tuple[int, bool]:
    """Return (port, already_running_vmimic)."""
    for port in range(preferred, preferred + 10):
        if not _is_port_free(host, port):
            if _is_vmimic_alive(host, port):
                return port, True
            continue
        return port, False
    return preferred, False


def _open_browser_when_ready(host: str, port: int) -> None:
    url = f"http://{host}:{port}"
    opener = _no_proxy_opener()
    for _ in range(120):
        try:
            with opener.open(f"{url}/", timeout=1.5) as resp:
                if resp.status == 200:
                    print(f"\n[V-Mimic Studio] Server da san sang -> Mo trinh duyet: {url}\n", flush=True)
                    webbrowser.open(url, new=2)
                    return
        except Exception:
            time.sleep(0.35)


def main() -> int:
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    host = DEFAULT_HOST
    port, already_running = _pick_port(host, DEFAULT_PORT)
    url = f"http://{host}:{port}"

    if already_running:
        print(f"[V-Mimic Studio] Da phat hien server dang chay tai {url}")
        print("[V-Mimic Studio] Dang mo trinh duyet ngay...")
        webbrowser.open(url, new=2)
        time.sleep(1.0)
        return 0

    print("============================================================")
    print("  V-MIMIC STUDIO v10.3 — B2B Robot Training & Line Control")
    print("============================================================")
    print(f"  Dia chi : {url}")
    print("  Trang thai : Dang khoi dong MuJoCo & FastAPI...")
    print("  (Trinh duyet se tu dong mo trong vai giay.")
    print("   Giu cua so nay mo khi dang dung; dong cua so de tat server.)")
    print("============================================================\n", flush=True)

    t = threading.Thread(target=_open_browser_when_ready, args=(host, port), daemon=True)
    t.start()

    import uvicorn

    uvicorn.run("src.studio_server:app", host=host, port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
