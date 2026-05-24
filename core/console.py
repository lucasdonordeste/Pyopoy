"""Console compartilhado (Rich) + helpers de UI.

Todos os módulos devem usar estes helpers em vez de ``print()``. Toda saída passa
por ``_emit_plain`` e pode ser espelhada para "sinks" externos (ex.: o dashboard
web faz streaming dos logs para o navegador) via :func:`add_sink`/:func:`remove_sink`.
"""
from __future__ import annotations

import threading
from typing import Callable

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.progress import track  # noqa: F401  (re-export para os módulos)

THEME_STYLES = {
    "title": "bold cyan",
    "accent": "bold magenta",
    "success": "bold green",
    "warn": "bold yellow",
    "error": "bold red",
    "info": "cyan",
    "dim": "dim",
    "prompt": "bold cyan",
    "key": "bold magenta",
}

from rich.theme import Theme  # noqa: E402

console = Console(theme=Theme(THEME_STYLES))

BANNER = r"""
██████╗ ██╗   ██╗ ██████╗ ██████╗  ██████╗ ██╗   ██╗
██╔══██╗╚██╗ ██╔╝██╔═══██╗██╔══██╗██╔═══██╗╚██╗ ██╔╝
██████╔╝ ╚████╔╝ ██║   ██║██████╔╝██║   ██║ ╚████╔╝
██╔═══╝   ╚██╔╝  ██║   ██║██╔═══╝ ██║   ██║  ╚██╔╝
██║        ██║   ╚██████╔╝██║     ╚██████╔╝   ██║
╚═╝        ╚═╝    ╚═════╝ ╚═╝      ╚═════╝    ╚═╝
"""

# --------------------------------------------------------------------------- #
# Sinks: espelham toda a saída para consumidores externos (dashboard web).
# São thread-local para que cada "job" da web capture apenas o próprio output.
# --------------------------------------------------------------------------- #
_local = threading.local()


def _sinks() -> list[Callable[[str], None]]:
    if not hasattr(_local, "sinks"):
        _local.sinks = []
    return _local.sinks


def add_sink(fn: Callable[[str], None]) -> None:
    _sinks().append(fn)


def remove_sink(fn: Callable[[str], None]) -> None:
    try:
        _sinks().remove(fn)
    except ValueError:
        pass


def _emit_plain(text: str) -> None:
    for fn in list(_sinks()):
        try:
            fn(text)
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Saída estruturada
# --------------------------------------------------------------------------- #
def emit_line(text: str) -> None:
    """Imprime uma linha crua (ex.: saída de ferramenta) e espelha aos sinks."""
    console.print(text, markup=False, highlight=False)
    _emit_plain(text)


def banner() -> None:
    console.print(
        Panel.fit(
            Text(BANNER, style="title"),
            border_style="accent",
            subtitle="[accent]🚀 CLI de Automação de Bug Bounty[/accent]",
        )
    )


def clear() -> None:
    console.clear()


def rule(title: str) -> None:
    console.print(Rule(Text(title, style="title"), style="accent"))
    _emit_plain(f"── {title} ──")


def section(title: str, subtitle: str | None = None) -> None:
    console.print()
    console.print(
        Panel(Text(title, style="title", justify="center"),
              border_style="accent", subtitle=subtitle)
    )
    _emit_plain(f"== {title} ==")


def success(msg: str) -> None:
    console.print(f"[success]✅ {msg}[/success]")
    _emit_plain(f"✅ {msg}")


def warn(msg: str) -> None:
    console.print(f"[warn]⚠️  {msg}[/warn]")
    _emit_plain(f"⚠️  {msg}")


def error(msg: str) -> None:
    console.print(f"[error]❌ {msg}[/error]")
    _emit_plain(f"❌ {msg}")


def info(msg: str) -> None:
    console.print(f"[info]ℹ️  {msg}[/info]")
    _emit_plain(f"ℹ️  {msg}")


def hint(msg: str) -> None:
    console.print(f"[dim]{msg}[/dim]")
    _emit_plain(msg)


def step(msg: str) -> None:
    console.print(f"[accent]⚡[/accent] {msg}")
    _emit_plain(f"⚡ {msg}")


# --------------------------------------------------------------------------- #
# Entrada
# --------------------------------------------------------------------------- #
def ask(prompt: str, default: str | None = None, password: bool = False) -> str:
    return Prompt.ask(f"[prompt]{prompt}[/prompt]", default=default,
                      password=password, console=console)


def confirm(prompt: str, default: bool = False) -> bool:
    return Confirm.ask(f"[prompt]{prompt}[/prompt]", default=default, console=console)


def menu(title: str, items, *, subtitle: str | None = None,
         back: str | None = "0", back_label: str = "Voltar") -> str:
    """Renderiza um menu estilizado e retorna a key escolhida (já validada).

    ``items``: lista de tuplas ``(key, label)``.
    """
    table = Table.grid(padding=(0, 2))
    table.add_column(justify="right", style="key", no_wrap=True)
    table.add_column()
    for key, label in items:
        table.add_row(str(key), label)
    if back is not None:
        table.add_row(str(back), f"[dim]{back_label}[/dim]")

    console.print()
    console.print(
        Panel(table, title=f"[title]{title}[/title]", subtitle=subtitle,
              border_style="accent", expand=False)
    )

    valid = {str(k) for k, _ in items}
    if back is not None:
        valid.add(str(back))
    while True:
        choice = ask("Escolha uma opção").strip()
        if choice in valid:
            return choice
        error("Opção inválida! Tente novamente.")


def spinner(text: str):
    """Context manager de spinner (operações indeterminadas)."""
    return console.status(f"[info]{text}[/info]", spinner="dots")
