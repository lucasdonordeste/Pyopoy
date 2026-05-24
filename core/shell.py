"""Execução segura de comandos externos.

Sem ``shell=True``: nunca interpolamos input do usuário numa string de shell.
A saída é transmitida ao console (e aos sinks da web) linha a linha.
"""
from __future__ import annotations

import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Sequence

from .console import emit_line, error


class CommandResult:
    def __init__(self, returncode: int, lines: list[str]):
        self.returncode = int(returncode)
        self.lines = lines
        self.stdout = "\n".join(lines)

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    def __bool__(self) -> bool:
        return self.ok


def which(tool: str) -> bool:
    return shutil.which(tool) is not None


def run_command(
    args: Sequence[str] | str,
    *,
    output_file: str | Path | None = None,
    stream: bool = True,
    echo: bool = True,
    cwd: str | Path | None = None,
    timeout: int | None = None,
    env: dict | None = None,
    on_line: Callable[[str], None] | None = None,
) -> CommandResult:
    """Executa ``args`` capturando stdout+stderr.

    - ``args`` deve ser uma lista (preferível). Strings passam por ``shlex.split``.
    - ``output_file``: se definido, a saída capturada é escrita nele (substitui
      o redirecionamento ``>`` do shell).
    - ``on_line``: callback chamado para cada linha (além do streaming ao console).
    """
    if isinstance(args, str):
        args = shlex.split(args)
    args = [str(a) for a in args]

    if not args:
        error("Comando vazio.")
        return CommandResult(2, [])

    if not which(args[0]):
        error(f"Ferramenta não encontrada no PATH: {args[0]}")
        return CommandResult(127, [])

    if echo:
        emit_line("$ " + " ".join(shlex.quote(a) for a in args))

    try:
        proc = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, cwd=str(cwd) if cwd else None, env=env, bufsize=1,
        )
    except OSError as exc:
        error(f"Falha ao executar {args[0]}: {exc}")
        return CommandResult(127, [])

    lines: list[str] = []
    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            lines.append(line)
            if stream:
                emit_line(line)
            if on_line is not None:
                on_line(line)
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        error(f"Tempo esgotado ({timeout}s) ao executar {args[0]}")
        return CommandResult(124, lines)
    except KeyboardInterrupt:
        proc.kill()
        error("Interrompido pelo usuário.")
        return CommandResult(130, lines)

    if output_file is not None:
        out = Path(output_file)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    return CommandResult(proc.returncode or 0, lines)
