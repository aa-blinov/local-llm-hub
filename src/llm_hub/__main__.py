"""Run with: python -m llm_hub  (default 127.0.0.1:8765).

LLM_HUB_HOST and LLM_HUB_UI_PORT override the address from the registry. The application
window uses the port to take a free one, so a second copy can run beside the installed panel.
"""
import os

import uvicorn

from .config import load


def main():
    reg = load()
    host = os.environ.get("LLM_HUB_HOST", "127.0.0.1")
    port = int(os.environ.get("LLM_HUB_UI_PORT", reg.ui_port))
    uvicorn.run("llm_hub.app:create_app", factory=True, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
