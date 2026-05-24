"""Inicialização do dashboard web local (uvicorn).

Bind APENAS em 127.0.0.1 — o dashboard é local e nunca deve escutar em
``0.0.0.0`` (exposição na rede). Chamável pela CLI: ``web.server.start()``.
"""
from __future__ import annotations

import threading

from core import console
from core.system import open_browser as _open_browser


def start(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,  # noqa: A002 - nome combina com o contrato
) -> None:
    """Sobe o servidor uvicorn e (opcionalmente) abre o navegador.

    Por segurança, qualquer host diferente de loopback é forçado a 127.0.0.1.
    """
    import uvicorn

    from .app import app

    if host not in ("127.0.0.1", "localhost", "::1"):
        console.warn(
            f"Host '{host}' não é loopback; forçando 127.0.0.1 (dashboard é local)."
        )
        host = "127.0.0.1"

    url = f"http://{host}:{port}"
    console.section("Dashboard Web do Pyopoy")
    console.info(f"Servindo em {url}")
    console.hint("Pressione Ctrl+C para encerrar.")

    if open_browser:
        _open_when_ready(url)

    try:
        uvicorn.run(app, host=host, port=port, log_level="info")
    except KeyboardInterrupt:  # pragma: no cover - encerramento manual
        console.info("Dashboard encerrado.")


def _open_when_ready(url: str, delay: float = 1.0) -> None:
    """Abre o navegador após um pequeno atraso (deixa o uvicorn subir)."""

    def _open() -> None:
        import time

        time.sleep(delay)
        if not _open_browser(url):  # usa core.system.open_browser
            console.hint(f"Abra manualmente no navegador: {url}")

    threading.Thread(target=_open, name="pyopoy-open-browser", daemon=True).start()


if __name__ == "__main__":  # pragma: no cover - execução direta
    start()
