"""Fuzzing web: descoberta de diretórios, arquivos, parâmetros e endpoints.

Reescrito para o contrato 2.0:
- Sem ``shell=True`` (usa ``core.shell.run_command`` com lista de args).
- Multiplataforma (``pathlib`` + ``core.paths.target_dir``).
- Saída via ``core.console`` (espelhada para o dashboard web).
- Carregamento preguiçoso da config (nada lido no import).
- Ferramentas externas (gobuster/ffuf) degradam com mensagem clara se ausentes.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from core import console
from core.config import get_config
from core.paths import target_dir
from core.shell import run_command, which


def _seclists_path() -> Path:
    """Raiz das wordlists (SecLists), carregada de forma preguiçosa."""
    return Path(get_config()["seclists_path"])


def _fuzzing_dir(domain_path, *parts: str) -> Path:
    """Diretório de saída de fuzzing: <domain>/fuzzing/<parts...>."""
    return target_dir(str(domain_path), "fuzzing", *parts)


def _count_words(path: Path) -> int:
    """Conta as linhas (palavras) de uma wordlist."""
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def gobuster_attack(target: str, domain_path) -> bool:
    """Fuzzing de diretórios e arquivos com Gobuster.

    Retorna True se o gobuster rodou ao menos uma vez (alguma wordlist válida).
    """
    console.step("Iniciando fuzzing com Gobuster...")

    if not which("gobuster"):
        console.warn("gobuster não está instalado (PATH). Pulando.")
        return False

    seclists = _seclists_path()
    dirs_output = _fuzzing_dir(domain_path, "directories")
    files_output = _fuzzing_dir(domain_path, "files")

    # (wordlist relativa, diretório de saída, rótulo)
    jobs = [
        ("Discovery/Web-Content/directory-list-2.3-medium.txt", dirs_output, "diretórios"),
        ("Discovery/Web-Content/common-files.txt", files_output, "arquivos"),
    ]

    ran = False
    for wordlist_rel, out_dir, label in jobs:
        wordlist = seclists / Path(wordlist_rel)
        if not wordlist.exists():
            console.error(f"Wordlist de {label} não encontrada: {wordlist}")
            continue

        console.step(f"Fuzzing de {label}...")
        console.info(f"Testando {_count_words(wordlist)} {label}...")
        output_file = out_dir / "gobuster_results.txt"
        run_command(
            ["gobuster", "dir", "-u", target, "-w", str(wordlist),
             "-o", str(output_file), "-q"],
        )
        ran = True

    return ran


def ffuf_attack(target: str, domain_path) -> bool:
    """Fuzzing de diretórios, parâmetros e endpoints com FFUF.

    Retorna True se o ffuf rodou ao menos uma vez (alguma wordlist válida).
    """
    console.step("Iniciando fuzzing com FFUF...")

    if not which("ffuf"):
        console.warn("ffuf não está instalado (PATH). Pulando.")
        return False

    seclists = _seclists_path()
    base = target.rstrip("/")

    dirs_output = _fuzzing_dir(domain_path, "directories")
    params_output = _fuzzing_dir(domain_path, "parameters")
    endpoints_output = _fuzzing_dir(domain_path, "endpoints")

    # (wordlist relativa, padrão de URL, diretório de saída, rótulo)
    jobs = [
        ("Discovery/Web-Content/directory-list-2.3-medium.txt",
         f"{base}/FUZZ", dirs_output, "diretórios"),
        ("Discovery/Web-Content/burp-parameter-names.txt",
         f"{base}?FUZZ=test", params_output, "parâmetros"),
        ("Discovery/Web-Content/api-endpoints.txt",
         f"{base}/api/FUZZ", endpoints_output, "endpoints"),
    ]

    ran = False
    for wordlist_rel, url, out_dir, label in jobs:
        wordlist = seclists / Path(wordlist_rel)
        if not wordlist.exists():
            console.error(f"Wordlist de {label} não encontrada: {wordlist}")
            continue

        console.step(f"Fuzzing de {label}...")
        console.info(f"Testando {_count_words(wordlist)} {label}...")
        output_file = out_dir / "ffuf_results.txt"
        run_command(
            ["ffuf", "-u", url, "-w", str(wordlist),
             "-o", str(output_file), "-of", "json"],
        )
        ran = True

    return ran


def _consolidate_fuzzing(target: str, domain_path, tools_used: list[str]) -> None:
    """Gera o relatório consolidado de fuzzing."""
    fuzzing_dir = _fuzzing_dir(domain_path)
    all_results = fuzzing_dir / "all_results.txt"

    lines: list[str] = [
        "🔍 RELATÓRIO DE FUZZING",
        "=" * 50,
        "",
        f"Alvo: {target}",
        f"Data: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
        "=== DIRETÓRIOS ===",
    ]
    for tool in ("gobuster", "ffuf"):
        result_file = fuzzing_dir / "directories" / f"{tool}_results.txt"
        if result_file.exists():
            lines.append(f"--- {tool.upper()} ---")
            lines.append(result_file.read_text(encoding="utf-8", errors="ignore"))

    params_file = fuzzing_dir / "parameters" / "ffuf_results.txt"
    if params_file.exists():
        lines.append("=== PARÂMETROS ===")
        lines.append(params_file.read_text(encoding="utf-8", errors="ignore"))

    endpoints_file = fuzzing_dir / "endpoints" / "ffuf_results.txt"
    if endpoints_file.exists():
        lines.append("=== ENDPOINTS ===")
        lines.append(endpoints_file.read_text(encoding="utf-8", errors="ignore"))

    all_results.write_text("\n".join(lines) + "\n", encoding="utf-8")

    console.section("Resumo dos Resultados")
    console.info(f"Diretório com resultados: {fuzzing_dir}")
    console.info(f"Relatório completo: {all_results}")
    console.success(f"Ferramentas utilizadas: {', '.join(sorted(set(tools_used)))}")


def run() -> None:
    """Entrada interativa do módulo de Fuzzing Web."""
    console.section("Fuzzing Web")
    console.info("Descobre diretórios ocultos, parâmetros e endpoints de API.")

    target = console.ask("Digite o alvo (ex: http://exemplo.com)").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return
    if not target.startswith(("http://", "https://")):
        console.error("URL deve começar com http:// ou https://")
        return

    domain_path = target_dir(target)
    tools_used: list[str] = []

    while True:
        choice = console.menu(
            "Ferramentas de Fuzzing",
            [
                ("1", "Gobuster (diretórios e arquivos)"),
                ("2", "FFUF (diretórios, parâmetros e endpoints)"),
            ],
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        if choice == "1":
            if gobuster_attack(target, domain_path):
                tools_used.append("gobuster")
        elif choice == "2":
            if ffuf_attack(target, domain_path):
                tools_used.append("ffuf")
        if not console.confirm("Deseja tentar outra ferramenta?", default=False):
            break

    if tools_used:
        _consolidate_fuzzing(target, domain_path, tools_used)
    else:
        console.warn("Nenhuma ferramenta foi executada com sucesso.")

    console.info("Retornando ao menu principal...")
