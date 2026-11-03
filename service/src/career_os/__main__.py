import socket
import sys

import uvicorn

from career_os.app import create_app
from career_os.config import load_config


def port_in_use(port: int) -> bool:
    """True when something already listens on 127.0.0.1:port (usually an earlier `career-os`)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    cfg = load_config()
    # Check before create_app: start-up marks 'running' runs as failed and starts the worker, which would
    # break the jobs of a copy that is already running.
    if port_in_use(cfg.port):
        print(
            f"career-OS is already running on 127.0.0.1:{cfg.port} (or another program uses that port).\n"
            "Stop the other copy (Ctrl+C in its terminal) and start again, or set SERVICE_PORT in .env.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    uvicorn.run(create_app(cfg), host="127.0.0.1", port=cfg.port, log_level="info", access_log=True)


if __name__ == "__main__":
    main()
