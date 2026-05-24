"""Servidor MCP (stdio) do Pyopoy.

Expõe as funções não-interativas dos módulos e do pacote ``llm`` como *tools*
MCP, reutilizando o mesmo núcleo (``core/`` + ``modules/``) da CLI e do dashboard
web. Construído sobre o SDK oficial ``mcp`` (API de alto nível ``FastMCP``).

------------------------------------------------------------------------------
COMO REGISTRAR
------------------------------------------------------------------------------
Use o Python do venv do projeto e ``-m mcp_server.server``. Ajuste os caminhos
para a sua máquina.

Cursor  (~/.cursor/mcp.json):

    {
      "mcpServers": {
        "pyopoy": {
          "command": "/Volumes/ssd_external/Jobs/Pyopoy/.venv/bin/python",
          "args": ["-m", "mcp_server.server"],
          "cwd": "/Volumes/ssd_external/Jobs/Pyopoy"
        }
      }
    }

Claude Desktop  (claude_desktop_config.json):

    {
      "mcpServers": {
        "pyopoy": {
          "command": "/Volumes/ssd_external/Jobs/Pyopoy/.venv/bin/python",
          "args": ["-m", "mcp_server.server"],
          "cwd": "/Volumes/ssd_external/Jobs/Pyopoy"
        }
      }
    }

Windows (caminho do Python do venv é ``.venv\\Scripts\\python.exe``):

    {
      "mcpServers": {
        "pyopoy": {
          "command": "C:\\caminho\\para\\Pyopoy\\.venv\\Scripts\\python.exe",
          "args": ["-m", "mcp_server.server"],
          "cwd": "C:\\caminho\\para\\Pyopoy"
        }
      }
    }

------------------------------------------------------------------------------
IMPORTANTE: stdout é o canal do protocolo MCP. Nada além do JSON-RPC pode ir
para o stdout, senão o protocolo é corrompido. Antes de subir o servidor,
redirecionamos o ``console`` do ``core.console`` para o ``stderr`` (ver
:func:`_silence_stdout`), de modo que toda a saída dos helpers e do
``run_command`` vá para o stderr — visível nos logs do cliente, sem quebrar o
protocolo.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Garante que a raiz do projeto está no sys.path mesmo quando o cliente MCP
# inicia o processo de um cwd diferente.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

mcp = FastMCP("pyopoy")


# --------------------------------------------------------------------------- #
# Higiene de stdout (protocolo MCP)
# --------------------------------------------------------------------------- #
def _silence_stdout() -> None:
    """Redireciona a saída do ``core.console`` para o stderr.

    Em modo MCP o stdout pertence ao protocolo JSON-RPC; qualquer impressão ali
    o corromperia. Apontamos o ``Console`` do Rich (e seu ``file``) para o
    stderr para que logs/erros continuem visíveis sem afetar o protocolo.
    """
    try:
        from rich.console import Console
        from rich.theme import Theme

        from core import console as cc

        # Recria o console preservando o tema, mas escrevendo no stderr.
        cc.console = Console(file=sys.stderr, theme=Theme(cc.THEME_STYLES))
    except Exception:
        # Fallback simples: aponta o ``file`` do console existente para o stderr.
        try:
            from core import console as cc

            cc.console.file = sys.stderr  # type: ignore[attr-defined]
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Helpers internos
# --------------------------------------------------------------------------- #
def _target_dir(target: str):
    """``core.paths.target_dir(target)`` com import preguiçoso."""
    from core.paths import target_dir

    return target_dir(target)


def _payload_generators() -> dict:
    """Retorna o mapa de geradores de payload.

    Prefere ``modules.payloads.PAYLOAD_GENERATORS`` (contrato). Se ainda não
    existir, monta um fallback a partir das funções ``generate_*_payloads``.
    """
    from modules import payloads

    gens = getattr(payloads, "PAYLOAD_GENERATORS", None)
    if isinstance(gens, dict) and gens:
        return gens
    fallback = {}
    for kind in ("xss", "sqli", "rce", "lfi", "ssti", "xxe", "ssrf", "nosql"):
        fn = getattr(payloads, f"generate_{kind}_payloads", None)
        if callable(fn):
            fallback[kind] = fn
    return fallback


def _shell_generators() -> dict:
    """Retorna o mapa de geradores de web shell (com fallback equivalente)."""
    from modules import web_shells

    gens = getattr(web_shells, "SHELL_GENERATORS", None)
    if isinstance(gens, dict) and gens:
        return gens
    fallback = {}
    for lang in ("php", "jsp", "aspx", "python"):
        fn = getattr(web_shells, f"generate_{lang}_shells", None)
        if callable(fn):
            fallback[lang] = fn
    return fallback


def _summarize_dict(data: dict, *, head: int = 10) -> str:
    """Resumo textual compacto de um dict de resultados."""
    if not data:
        return "Nenhum resultado."
    parts: list[str] = []
    for key, value in data.items():
        if isinstance(value, dict) and "matches" in value:
            matches = value.get("matches") or []
            sample = ", ".join(str(m) for m in matches[:head])
            extra = f" (+{len(matches) - head})" if len(matches) > head else ""
            parts.append(f"- {key}: {len(matches)} match(es){' -> ' + sample if sample else ''}{extra}")
        else:
            parts.append(f"- {key}: {value}")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #
@mcp.tool()
def enumerate_subdomains(target: str) -> str:
    """Enumera subdomínios do alvo (subfinder/amass/findomain/chaos).

    Salva o relatório consolidado em ``results/<alvo>/enum/all_subdomains.txt``.
    """
    try:
        from modules.discovery import enumerate_subdomains as _enum

        domain_path = _target_dir(target)
        ok = _enum(target, domain_path)
        report = Path(domain_path) / "enum" / "all_subdomains.txt"
        status = "concluída com resultados" if ok else "sem resultados/ferramentas"
        msg = [f"Enumeração de subdomínios para '{target}': {status}."]
        if report.exists():
            msg.append(f"Relatório: {report}")
        else:
            msg.append(f"Diretório do alvo: {domain_path}")
        return "\n".join(msg)
    except Exception as exc:  # degradação amigável
        return (
            f"Não foi possível enumerar subdomínios de '{target}': {exc}. "
            "Verifique se as ferramentas de enumeração estão instaladas."
        )


@mcp.tool()
def fuzz_directories(target: str) -> str:
    """Faz fuzzing de diretórios/arquivos do alvo com gobuster.

    Resultados em ``results/<alvo>/fuzzing/``.
    """
    try:
        from modules.fuzzing import gobuster_attack

        domain_path = _target_dir(target)
        ok = gobuster_attack(target, domain_path)
        status = "concluído" if ok else "não produziu resultados"
        return (
            f"Fuzzing de diretórios para '{target}': {status}.\n"
            f"Saída em: {Path(domain_path) / 'fuzzing'}"
        )
    except Exception as exc:
        return (
            f"Não foi possível executar o fuzzing de '{target}': {exc}. "
            "Verifique se o 'gobuster' está instalado no PATH."
        )


@mcp.tool()
def search_patterns(target_or_path: str) -> str:
    """Procura padrões sensíveis (e-mails, tokens, chaves, etc.) numa URL ou arquivo."""
    try:
        from modules.pattern_matching import search_patterns as _search

        results = _search(target_or_path) or {}
        if not results:
            return f"Nenhum padrão encontrado em '{target_or_path}'."
        return (
            f"Padrões encontrados em '{target_or_path}':\n"
            + _summarize_dict(results)
        )
    except Exception as exc:
        return f"Falha ao buscar padrões em '{target_or_path}': {exc}"


@mcp.tool()
def generate_payloads(kind: str) -> str:
    """Gera payloads de ataque por tipo.

    ``kind``: xss | sqli | rce | lfi | ssti | xxe | ssrf | nosql.
    """
    try:
        gens = _payload_generators()
        key = (kind or "").strip().lower()
        if key not in gens:
            disponiveis = ", ".join(sorted(gens)) or "(nenhum)"
            return f"Tipo de payload desconhecido: '{kind}'. Disponíveis: {disponiveis}."
        data = gens[key]() or {}
        total = sum(len(v) for v in data.values() if isinstance(v, list))
        out: list[str] = [f"Payloads '{key}' gerados ({total} no total):", ""]
        for category, items in data.items():
            out.append(f"# {category} ({len(items)})")
            out.extend(str(p) for p in items)
            out.append("")
        return "\n".join(out).rstrip()
    except Exception as exc:
        return f"Falha ao gerar payloads '{kind}': {exc}"


@mcp.tool()
def generate_web_shell(lang: str) -> str:
    """Gera web shells por linguagem.

    ``lang``: php | jsp | aspx | python.
    """
    try:
        gens = _shell_generators()
        key = (lang or "").strip().lower()
        if key not in gens:
            disponiveis = ", ".join(sorted(gens)) or "(nenhum)"
            return f"Linguagem de shell desconhecida: '{lang}'. Disponíveis: {disponiveis}."
        data = gens[key]() or {}
        out: list[str] = [f"Web shells '{key}' gerados:", ""]
        for category, shells in data.items():
            for i, shell in enumerate(shells, 1):
                out.append(f"# {category} - shell {i}")
                out.append(str(shell))
                out.append("")
        return "\n".join(out).rstrip()
    except Exception as exc:
        return f"Falha ao gerar web shell '{lang}': {exc}"


@mcp.tool()
def analyze_results(target_or_path: str) -> str:
    """Analisa resultados (arquivo, diretório ou texto) usando o LLM configurado."""
    try:
        from llm.analyze import analyze_results as _analyze

        return _analyze(target_or_path)
    except Exception as exc:
        return (
            f"Não foi possível analisar '{target_or_path}': {exc}. "
            "Verifique a configuração do LLM (provedor e API key)."
        )


@mcp.tool()
def build_report(target: str) -> str:
    """Monta um relatório consolidado do alvo com auxílio do LLM."""
    try:
        from llm.report import build_report as _build

        return _build(target)
    except Exception as exc:
        return (
            f"Não foi possível montar o relatório de '{target}': {exc}. "
            "Verifique se há resultados para o alvo e a configuração do LLM."
        )


@mcp.tool()
def list_results() -> str:
    """Lista os alvos e arquivos existentes em ``results/``."""
    try:
        from core.paths import results_root

        root = results_root()
        if not root.exists():
            return f"Nenhum resultado ainda (diretório '{root}' não existe)."
        entries: list[str] = []
        targets = sorted(p for p in root.iterdir() if p.is_dir())
        if not targets:
            return f"Nenhum alvo em '{root}'."
        for target in targets:
            files = sorted(f for f in target.rglob("*") if f.is_file())
            entries.append(f"📁 {target.name} ({len(files)} arquivo(s))")
            for f in files[:20]:
                entries.append(f"   - {f.relative_to(root)}")
            if len(files) > 20:
                entries.append(f"   … (+{len(files) - 20} arquivo(s))")
        return "\n".join(entries)
    except Exception as exc:
        return f"Falha ao listar resultados: {exc}"


def main() -> None:
    """Sobe o servidor MCP em stdio (após silenciar o stdout)."""
    _silence_stdout()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
