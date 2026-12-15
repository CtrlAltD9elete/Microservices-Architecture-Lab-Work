"""Local process supervisor. All children belong to this instance."""
import os
import socket
import subprocess
import sys
import time
import webbrowser
from contextlib import ExitStack
from pathlib import Path
from urllib.request import urlopen

from common import PORTS

data = Path(os.getenv("DATA_DIR", ".runtime")).resolve()
data.mkdir(exist_ok=True, parents=True)
stop_file = data / "stop"
running = data / "running"


def ready(name, port):
    try:
        with urlopen(f"http://127.0.0.1:{port}/health", timeout=0.4) as resp:
            return f'"service":"{name}"' in resp.read().decode()
    except OSError:
        return False


def serve():
    processes = []
    with ExitStack() as stack:
        try:
            for name, port in PORTS.items():
                log = stack.enter_context((data / (name + ".log")).open("ab"))
                processes.append(subprocess.Popen([
                    sys.executable, "-m", "uvicorn", name + "_service.app:app",
                    "--host", "127.0.0.1", "--port", str(port)
                ], stdout=log, stderr=log, stdin=subprocess.DEVNULL))
            running.write_text(str(os.getpid()))
            while not stop_file.exists() and all(p.poll() is None for p in processes):
                time.sleep(0.3)
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                process.wait()
            running.unlink(missing_ok=True)
            stop_file.unlink(missing_ok=True)


def main(mode):
    if mode == "serve":
        serve()
        return
    if mode == "stop":
        if running.exists():
            stop_file.touch()
            for _ in range(100):
                if not running.exists():
                    break
                time.sleep(0.1)
            else:
                raise SystemExit("Check .runtime/*.log")
        print("NeonGrid stopped")
        return
    if mode == "status":
        for name, port in PORTS.items():
            print(name, port, "OK" if ready(name, port) else "offline")
        return
    if not all(ready(n, p) for n, p in PORTS.items()):
        for port in PORTS.values():
            with socket.socket() as s:
                s.settimeout(0.3)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    raise SystemExit(f"Port {port} is busy")
        stop_file.unlink(missing_ok=True)
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with (data / "start.log").open("ab") as log:
            proc = subprocess.Popen([sys.executable, __file__, "serve"],
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                    creationflags=flags)
        for _ in range(80):
            if proc.poll() is not None:
                raise SystemExit("Start failed. See .runtime/*.log")
            if all(ready(n, p) for n, p in PORTS.items()):
                break
            time.sleep(0.25)
        else:
            stop_file.touch()
            raise SystemExit("Timeout. See .runtime/*.log")
    print("http://127.0.0.1:8080")
    if "--no-browser" not in sys.argv:
        webbrowser.open("http://127.0.0.1:8080")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "start")