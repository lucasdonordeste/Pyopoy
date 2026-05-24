"""Descoberta e enumeração: subdomínios e fuzzing de APIs.

Reescrito para o contrato 2.0:
- Sem ``shell=True`` (usa ``core.shell.run_command`` com lista de args).
- Multiplataforma (``pathlib`` + ``core.paths.target_dir``).
- Saída via ``core.console`` (espelhada para o dashboard web).
- Carregamento preguiçoso da config (nada lido no import).
- Ferramentas externas degradam com mensagem clara quando ausentes.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from core import console
from core.config import get_config
from core.paths import target_dir
from core.shell import run_command, which

# Ferramentas de enumeração de subdomínios: (key, label, função)
_SUBDOMAIN_TOOLS = [
    ("subfinder", "Subfinder (rápido e eficiente)"),
    ("amass", "Amass (mais completo, mais lento)"),
    ("findomain", "Findomain (fontes alternativas)"),
    ("chaos", "Chaos (base do Project Discovery)"),
]


def _enum_dir(domain_path) -> Path:
    """Diretório de saída para subdomínios: <domain>/enumeração/subdomínios."""
    return target_dir(str(domain_path), "enumeração", "subdomínios")


def _read_lines(path: Path) -> set[str]:
    """Lê linhas não vazias de um arquivo (vazio se não existir)."""
    if not path.exists():
        return set()
    return {
        ln.strip()
        for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if ln.strip()
    }


def _run_subdomain_tool(tool: str, target: str, domain_path) -> bool:
    """Executa uma ferramenta de subdomínio e salva o resultado."""
    if not which(tool):
        console.warn(f"{tool} não está instalado (PATH). Pulando.")
        return False

    enum_dir = _enum_dir(domain_path)
    output = enum_dir / f"{tool}_results.txt"

    # Cada ferramenta tem uma sintaxe de CLI ligeiramente diferente.
    commands = {
        "subfinder": [tool, "-d", target, "-o", str(output)],
        "amass": [tool, "enum", "-d", target, "-o", str(output)],
        "findomain": [tool, "-t", target, "-o", str(output)],
        "chaos": [tool, "-d", target, "-o", str(output)],
    }
    args = commands[tool]

    console.step(f"Coletando subdomínios com {tool}...")
    if tool == "amass":
        console.info("Isso pode demorar alguns minutos.")

    # As ferramentas já escrevem em -o; capturamos a saída no console.
    run_command(args)

    found = _read_lines(output)
    if found:
        console.success(f"{tool} encontrou {len(found)} subdomínios!")
        return True
    console.warn(f"Nenhum subdomínio encontrado com {tool}.")
    return False


def _consolidate_subdomains(target: str, domain_path, tools_used: list[str]) -> None:
    """Gera o relatório consolidado de subdomínios."""
    enum_dir = _enum_dir(domain_path)
    all_results = enum_dir / "all_subdomains.txt"
    total: set[str] = set()

    lines: list[str] = [
        "🔍 RELATÓRIO DE ENUMERAÇÃO DE SUBDOMÍNIOS",
        "=" * 50,
        "",
        f"Domínio Alvo: {target}",
        f"Data: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
    ]
    for tool in tools_used:
        found = _read_lines(enum_dir / f"{tool}_results.txt")
        total.update(found)
        lines += [f"=== {tool.upper()} ===", f"Total encontrado: {len(found)}", ""]
        lines += sorted(found)
        lines.append("")

    lines += [
        "=== RESUMO FINAL ===",
        f"Total de subdomínios únicos: {len(total)}",
        f"Ferramentas utilizadas: {', '.join(tools_used)}",
    ]
    all_results.write_text("\n".join(lines) + "\n", encoding="utf-8")

    console.section("Resumo dos Resultados")
    console.info(f"Diretório com resultados: {enum_dir}")
    console.info(f"Relatório completo: {all_results}")
    console.info(f"Ferramentas utilizadas: {', '.join(tools_used)}")
    console.success(f"Total de subdomínios únicos: {len(total)}")


def enumerate_subdomains(target: str, domain_path) -> bool:
    """Enumera subdomínios via subfinder, amass, findomain e chaos.

    Menu interativo de seleção de ferramentas. Retorna True se ao menos
    uma ferramenta rodou com sucesso e produziu resultados.
    """
    console.section("Enumeração de Subdomínios")
    console.info("Descobre subdomínios ativos combinando várias ferramentas.")

    tools_used: list[str] = []
    while True:
        choice = console.menu(
            "Ferramentas de Enumeração",
            _SUBDOMAIN_TOOLS,
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        if _run_subdomain_tool(choice, target, domain_path):
            tools_used.append(choice)
        if not console.confirm("Deseja tentar outra ferramenta?", default=False):
            break

    if tools_used:
        _consolidate_subdomains(target, domain_path, tools_used)
        return True

    console.warn("Nenhuma ferramenta foi executada com sucesso.")
    return False


# Tipos de fuzzing de API: (key, label, sufixo da wordlist, padrão de URL)
_API_FUZZ_TYPES = {
    "1": ("rest_api", "REST API Endpoints", "Discovery/Web-Content/api-endpoints.txt", "{base}/api/FUZZ"),
    "2": ("graphql", "GraphQL Endpoints", "Discovery/Web-Content/graphql.txt", "{base}/FUZZ"),
    "3": ("swagger", "Swagger/OpenAPI Docs", "Discovery/Web-Content/swagger.txt", "{base}/FUZZ"),
}


def _count_words(path: Path) -> int:
    """Conta as linhas (palavras) de uma wordlist."""
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def _run_api_fuzz(key: str, target: str, endpoints_dir: Path, seclists: Path) -> str | None:
    """Roda um tipo de fuzzing de API com ffuf. Retorna o slug da ferramenta usada."""
    slug, label, wordlist_rel, url_tmpl = _API_FUZZ_TYPES[key]

    if not which("ffuf"):
        console.warn("ffuf não está instalado (PATH). Pulando.")
        return None

    wordlist = seclists / Path(wordlist_rel)
    if not wordlist.exists():
        console.error(f"Wordlist de {label} não encontrada: {wordlist}")
        return None

    output_file = endpoints_dir / f"{slug}_endpoints.txt"
    console.step(f"Iniciando fuzzing: {label}...")
    console.info(f"Testando {_count_words(wordlist)} endpoints...")

    url = url_tmpl.format(base=target.rstrip("/"))
    run_command(
        ["ffuf", "-u", url, "-w", str(wordlist), "-o", str(output_file), "-of", "json"],
    )
    return slug


def _consolidate_apis(target: str, endpoints_dir: Path, tools_used: list[str]) -> None:
    """Gera o relatório consolidado de fuzzing de API."""
    all_results = endpoints_dir / "all_endpoints.txt"
    lines: list[str] = [
        "🔍 RELATÓRIO DE FUZZING DE API",
        "=" * 50,
        "",
        f"API Alvo: {target}",
        f"Data: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
    ]
    for tool in tools_used:
        result_file = endpoints_dir / f"{tool}_endpoints.txt"
        if result_file.exists():
            lines.append(f"=== {tool.upper()} ===")
            lines.append(result_file.read_text(encoding="utf-8", errors="ignore"))

    lines += [
        "=== RESUMO FINAL ===",
        f"Tipos de API testados: {', '.join(tools_used)}",
    ]
    all_results.write_text("\n".join(lines) + "\n", encoding="utf-8")

    console.section("Resumo dos Resultados")
    console.info(f"Diretório com resultados: {endpoints_dir}")
    console.info(f"Relatório completo: {all_results}")
    console.success(f"Tipos de API testados: {', '.join(tools_used)}")


def enum_apis(target: str, domain_path) -> bool:
    """Fuzzing específico de APIs (REST, GraphQL, Swagger) via ffuf.

    Retorna True se ao menos um tipo de fuzzing foi executado.
    """
    console.section("Fuzzing de APIs")
    console.info("Descobre endpoints REST, GraphQL e documentação Swagger/OpenAPI.")

    if not target.startswith(("http://", "https://")):
        console.error("URL deve começar com http:// ou https://")
        return False

    seclists = Path(get_config()["seclists_path"])
    if not seclists.exists():
        console.warn(f"Diretório de wordlists (SecLists) não encontrado: {seclists}")

    endpoints_dir = target_dir(str(domain_path), "fuzzing", "endpoints")
    tools_used: list[str] = []

    menu_items = [(k, v[1]) for k, v in _API_FUZZ_TYPES.items()]
    while True:
        choice = console.menu(
            "Tipos de Fuzzing de API",
            menu_items,
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        slug = _run_api_fuzz(choice, target, endpoints_dir, seclists)
        if slug:
            tools_used.append(slug)
        if not console.confirm("Deseja tentar outro tipo de fuzzing?", default=False):
            break

    if tools_used:
        _consolidate_apis(target, endpoints_dir, tools_used)
        return True

    console.warn("Nenhum tipo de fuzzing foi executado com sucesso.")
    return False


def run() -> None:
    """Entrada interativa do módulo de Descoberta e Enumeração."""
    console.section("Descoberta e Enumeração")
    console.info("Enumeração de subdomínios e fuzzing de APIs.")

    target = console.ask("Digite o domínio/URL alvo").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    domain_path = target_dir(target)

    while True:
        choice = console.menu(
            "Módulos de Descoberta",
            [
                ("1", "Enumeração de Subdomínios"),
                ("2", "Fuzzing de APIs"),
            ],
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        if choice == "1":
            enumerate_subdomains(target, domain_path)
        elif choice == "2":
            enum_apis(target, domain_path)
        if not console.confirm("Deseja usar outro módulo?", default=False):
            break

    console.info("Retornando ao menu principal...")
