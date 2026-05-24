"""Dashboard web local do Pyopoy.

Servidor FastAPI que reaproveita o núcleo (``core/`` + ``modules/`` + ``llm/``)
e faz streaming dos logs para o navegador via SSE, usando os *sinks* de
``core.console``. Bind apenas em ``127.0.0.1`` (somente local).

Pontos de entrada:
    - ``web.app:app``       -> instância FastAPI.
    - ``web.server.start()`` -> sobe o uvicorn e abre o navegador.
"""
from __future__ import annotations

__all__ = ["app", "start"]


def __getattr__(name: str):  # pragma: no cover - conveniência de import preguiçoso
    if name == "app":
        from .app import app

        return app
    if name == "start":
        from .server import start

        return start
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
