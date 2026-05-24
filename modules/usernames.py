"""Enumeração de usernames via fuzzing de endpoints (wfuzz).

Refatorado para o núcleo do Pyopoy (``core.*``):
- Sem ``shell=True``; ``wfuzz`` é executado via :func:`core.shell.run_command`.
- Caminhos via :mod:`core.paths`; wordlists do SecLists via :mod:`core.config`
  (carga preguiçosa — nada de I/O em tempo de import).
- Ausência da ferramenta é tratada com mensagem clara (degrada, não quebra).
"""
from __future__ import annotations

from pathlib import Path

from core import console
from core.config import get_config
from core.paths import target_dir
from core.shell import run_command, which


# Endpoints comuns que costumam refletir usernames válidos.
ENDPOINTS = [
    "/user/FUZZ",
    "/profile/FUZZ",
    "/u/FUZZ",
    "/author/FUZZ",
    "/users/FUZZ",
    "/member/FUZZ",
    "/api/users/FUZZ",
]

# Status que sugerem um username existente.
INTERESTING_CODES = {"200", "301", "302", "401", "403"}


def _seclists() -> Path:
    return Path(get_config()["seclists_path"])


def get_username_wordlists() -> list[Path]:
    """Retorna wordlists de usernames válidas (existentes e não vazias)."""
    sl = _seclists()
    username_dir = sl / "Usernames"
    names_dir = username_dir / "Names"

    wordlists: list[Path] = []

    main_lists = [
        "top-usernames-shortlist.txt",
        "cirt-default-usernames.txt",
        "xato-net-10-million-usernames.txt",
        "sap-default-usernames.txt",
    ]
    for name in main_lists:
        path = username_dir / name
        try:
            if path.exists() and path.stat().st_size > 0:
                wordlists.append(path)
        except OSError:
            continue

    if names_dir.exists():
        try:
            for path in sorted(names_dir.glob("*.txt")):
                if path.stat().st_size > 0:
                    wordlists.append(path)
        except OSError:
            pass

    return wordlists


def _parse_wfuzz_line(line: str) -> str | None:
    """Extrai um username de uma linha de resultado do wfuzz, se interessante.

    Linhas típicas trazem: ID, código de resposta, linhas, palavras, chars e o
    payload. Ignora cabeçalhos/progresso.
    """
    if "Target:" in line or "Total requests:" in line or "Warning:" in line:
        return None
    parts = line.split()
    if len(parts) < 6:
        return None
    response_code = parts[1].strip("C").strip()
    payload = parts[-1].strip('"')
    if response_code in INTERESTING_CODES and len(payload) > 2:
        return payload
    return None


def check_usernames(target: str) -> Path:
    """Enumera usernames no alvo via wfuzz e grava o resultado em arquivo.

    Retorna o ``Path`` do arquivo de resultados (criado mesmo que vazio).
    """
    console.section("Enumeração de Usernames")
    console.info(f"Alvo: {target}")

    out_dir = target_dir(target)
    output_file = out_dir / "usernames.txt"

    if not which("wfuzz"):
        console.error("wfuzz não encontrado no PATH. Instale o 'wfuzz' para a enumeração.")
        output_file.write_text("", encoding="utf-8")
        return output_file

    wordlists = get_username_wordlists()
    if not wordlists:
        console.error(f"Nenhuma wordlist de usernames encontrada em {_seclists() / 'Usernames'}.")
        output_file.write_text("", encoding="utf-8")
        return output_file

    console.info(f"{len(wordlists)} wordlist(s) encontrada(s).")
    for wl in wordlists:
        console.hint(f"- {wl.name}")

    found_users: set[str] = set()

    for endpoint in ENDPOINTS:
        url = f"{target}{endpoint}"
        console.step(f"Testando endpoint: {endpoint}")

        for wordlist in wordlists:
            console.info(f"Wordlist: {wordlist.name}")

            def _on_line(line: str) -> None:
                user = _parse_wfuzz_line(line)
                if user and user not in found_users:
                    found_users.add(user)
                    console.success(f"Username encontrado: {user}")

            result = run_command(
                [
                    "wfuzz",
                    "-w", str(wordlist),
                    "--hc", "404",   # esconde 404
                    "--hh", "0",     # esconde respostas vazias
                    "-t", "10",      # threads
                    "-u", url,
                ],
                stream=False,        # filtramos via on_line para não poluir a saída
                on_line=_on_line,
                timeout=900,
            )

            if any("Connection refused" in ln for ln in result.lines):
                console.error("Conexão recusada pelo alvo (possível WAF/proteção anti-bot).")
                break

    if found_users:
        output_file.write_text(
            "\n".join(sorted(found_users)) + "\n", encoding="utf-8"
        )
        console.success(f"{len(found_users)} usernames salvos em: {output_file}")
    else:
        output_file.write_text("", encoding="utf-8")
        console.warn("Nenhum username encontrado.")

    return output_file


def run() -> None:
    """Menu interativo de enumeração de usernames."""
    console.section("Enumeração de Usernames")
    console.hint(
        "Testa endpoints comuns (/user/, /profile/, ...) com wordlists do SecLists.\n"
        "Formato do alvo: http://exemplo.com (sem '/' no final)."
    )

    target = console.ask("Alvo para enumeração").strip()
    if not target:
        console.error("Alvo não pode estar vazio.")
        return
    if not target.startswith(("http://", "https://")):
        console.error("A URL deve começar com http:// ou https://")
        return
    target = target.rstrip("/")

    check_usernames(target)
