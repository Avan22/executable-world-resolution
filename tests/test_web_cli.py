from __future__ import annotations

import sys
from pathlib import Path

from ewr import cli


def test_cli_serve_web_invokes_uvicorn(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(app, host, port, reload):
        captured["app"] = app
        captured["host"] = host
        captured["port"] = port
        captured["reload"] = reload

    monkeypatch.setattr(cli.uvicorn, "run", fake_run)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "ewr",
            "serve-web",
            "--artifact-root",
            str(tmp_path / "artifacts"),
            "--host",
            "127.0.0.1",
            "--port",
            "8765",
        ],
    )
    cli.main()

    assert captured["host"] == "127.0.0.1"
    assert captured["port"] == 8765
    assert captured["reload"] is False
    assert hasattr(captured["app"], "routes")
