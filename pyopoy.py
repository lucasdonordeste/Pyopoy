#!/usr/bin/env python3
"""Pyopoy — CLI de Automação de Bug Bounty.

Ponto de entrada. Menu Rich com dispatch preguiçoso (um módulo com defeito não
derruba o app inteiro). Também aceita subcomandos:

    python pyopoy.py            # abre o menu interativo
    python pyopoy.py web        # sobe o dashboard web local
    python pyopoy.py mcp        # roda o servidor MCP (stdio)
    python pyopoy.py setup      # executa a instalação/configuração completa
"""
from __future__ import annotations

import importlib
import sys

from rich.columns import Columns
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from core import console as c
from core.console import console

# (key, rótulo, alvo)  — alvo é "modules.x" (chama run()) ou um callable especial.
MENU = [
    ("1", "🕵  Enumeração", "modules.discovery"),
    ("2", "📂 Fuzzing", "modules.fuzzing"),
    ("3", "🔑 Bruteforce", "modules.passwords"),
    ("4", "👤 Usernames", "modules.usernames"),
    ("5", "🔍 Padrões", "modules.pattern_matching"),
    ("6", "🧬 Payloads", "modules.payloads"),
    ("7", "🐚 Web Shells", "modules.web_shells"),
    ("8", "🤖 IA / LLM", "modules.ai_security"),
    ("9", "🛠  Misc", "modules.miscellaneous"),
    ("10", "⚙  Modo Automático", "modules.auto"),
    ("11", "📊 Relatório", "modules.report"),
    ("12", "✨ Dashboard Web", "_web"),
    ("13", "🔧 Config / Instalar", "_config"),
]


def _run_module(modpath: str) -> None:
    """Importa o módulo só na hora de usar e chama run() com proteção."""
    try:
        mod = importlib.import_module(modpath)
    except Exception as exc:  # import quebrado não derruba o menu
        c.error(f"Não foi possível carregar {modpath}: {exc}")
        return
    run = getattr(mod, "run", None)
    if run is None:
        c.error(f"O módulo {modpath} não tem função run().")
        return
    try:
        run()
    except KeyboardInterrupt:
        c.warn("Operação cancelada pelo usuário.")
    except Exception as exc:
        c.error(f"Erro ao executar {modpath}: {exc}")


def _web() -> None:
    """Sobe o dashboard web local."""
    try:
        from web.server import start
    except Exception as exc:
        c.error(f"Dashboard indisponível: {exc}")
        return
    c.info("Iniciando o dashboard web local em http://127.0.0.1:8765 ...")
    c.hint("Pressione Ctrl+C para parar e voltar ao menu.")
    try:
        start()
    except KeyboardInterrupt:
        c.warn("Dashboard encerrado.")
    except Exception as exc:
        c.error(f"Erro no dashboard: {exc}")


def _config() -> None:
    """Submenu de configuração/instalação."""
    try:
        from core import setup, tools
    except Exception as exc:
        c.error(f"Módulo de configuração indisponível: {exc}")
        return

    while True:
        choice = c.menu(
            "Configuração / Instalação",
            [
                ("1", "🔧 Instalação completa (ferramentas, SecLists, etc.)"),
                ("2", "🔎 Verificar ferramentas instaladas"),
                ("3", "🤖 Escolher provedor de LLM"),
            ],
        )
        if choice == "0":
            return
        if choice == "1":
            try:
                setup.run_setup(force=True)
            except Exception as exc:
                c.error(f"Falha na instalação: {exc}")
        elif choice == "2":
            try:
                tools.check_installed_tools()
            except Exception as exc:
                c.error(f"Falha ao verificar ferramentas: {exc}")
        elif choice == "3":
            _choose_llm_provider()


def _choose_llm_provider() -> None:
    from core.config import get_config, save_config

    cfg = get_config()
    provider = c.menu(
        "Provedor de LLM",
        [("1", "Claude (Anthropic)"), ("2", "OpenAI"), ("3", "Gemini (Google)")],
        back=None,
    )
    mapping = {"1": "claude", "2": "openai", "3": "gemini"}
    cfg["llm"]["provider"] = mapping[provider]
    save_config(cfg)
    c.success(f"Provedor de LLM definido como: {mapping[provider]}")


def render_menu() -> None:
    """Renderiza o menu principal em duas colunas dentro de um painel."""
    half = (len(MENU) + 1) // 2
    left, right = MENU[:half], MENU[half:]

    grid = Table.grid(padding=(0, 5))
    grid.add_column(justify="left", min_width=20)
    grid.add_column(justify="left")
    for i in range(half):
        lk, ll, _ = left[i]
        cells = [f"[key]{lk:>2}[/key]  {ll}"]
        if i < len(right):
            rk, rl, _ = right[i]
            cells.append(f"[key]{rk:>2}[/key]  {rl}")
        else:
            cells.append("")
        grid.add_row(*cells)
    grid.add_row("", "")
    grid.add_row("[key] 0[/key]  [dim]Sair[/dim]", "")

    console.print()
    console.print(
        Panel(grid, title="[title]Escolha um módulo[/title]",
              border_style="accent", expand=False)
    )


def interactive() -> None:
    # ensure_setup é rápido: garante config.json e results/, sem reinstalar nada.
    try:
        from core.setup import ensure_setup
        ensure_setup()
    except Exception as exc:
        c.warn(f"Setup inicial pulado: {exc}")

    c.clear()
    c.banner()

    targets = {key: target for key, _, target in MENU}
    while True:
        render_menu()
        choice = c.ask("Digite o número").strip()
        if choice == "0":
            c.info("Até a próxima! 👋")
            return
        target = targets.get(choice)
        if target is None:
            c.error("Opção inválida!")
            continue
        if target == "_web":
            _web()
        elif target == "_config":
            _config()
        else:
            _run_module(target)


def main(argv: list[str]) -> int:
    cmd = argv[1].lower() if len(argv) > 1 else ""

    if cmd == "web":
        _web()
        return 0
    if cmd == "mcp":
        from mcp_server.server import main as mcp_main  # type: ignore
        mcp_main()
        return 0
    if cmd == "setup":
        from core.setup import run_setup
        run_setup(force=True)
        return 0

    try:
        interactive()
    except KeyboardInterrupt:
        c.warn("\nEncerrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
