import uvicorn

from career_os.app import create_app
from career_os.config import load_config


def main() -> None:
    cfg = load_config()
    uvicorn.run(create_app(cfg), host="127.0.0.1", port=cfg.port, log_level="info", access_log=True)


if __name__ == "__main__":
    main()
