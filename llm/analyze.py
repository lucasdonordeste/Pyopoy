"""Análise de resultados de varredura com auxílio de LLM."""
from __future__ import annotations

from pathlib import Path

from .providers import LLMError, get_provider

# Tamanho máximo do contexto enviado ao LLM (evita estourar tokens/custo).
_MAX_CHARS = 60_000

_SYSTEM = (
    "Você é um analista sênior de segurança ofensiva (bug bounty / pentest). "
    "Recebe a saída bruta de ferramentas de varredura e produz um resumo claro, "
    "priorizado por severidade. Para cada achado relevante indique: o que foi "
    "encontrado, por que importa (impacto), severidade estimada (Crítica/Alta/"
    "Média/Baixa/Informativa) e o próximo passo de validação/exploração. "
    "Ignore ruído. Responda em português, de forma objetiva, em Markdown."
)


def _collect_text(path: Path) -> str:
    """Lê um arquivo ou concatena os arquivos de texto de um diretório."""
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="ignore")

    parts: list[str] = []
    for f in sorted(path.rglob("*")):
        if not f.is_file():
            continue
        try:
            content = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if content.strip():
            parts.append(f"===== {f} =====\n{content}")
    return "\n\n".join(parts)


def analyze_results(path_or_text: str) -> str:
    """Resume e prioriza achados a partir de um arquivo/diretório ou texto cru.

    Se ``path_or_text`` apontar para um caminho existente, lê o conteúdo; caso
    contrário, trata o argumento como o próprio texto a analisar.
    """
    raw = str(path_or_text or "").strip()
    if not raw:
        raise LLMError("Nada para analisar (entrada vazia).")

    candidate = Path(raw)
    text = _collect_text(candidate) if candidate.exists() else raw

    if not text.strip():
        raise LLMError("Conteúdo vazio: nenhum resultado encontrado para analisar.")

    if len(text) > _MAX_CHARS:
        text = text[:_MAX_CHARS] + "\n\n[...conteúdo truncado para análise...]"

    provider = get_provider()
    prompt = (
        "Analise a saída de varredura a seguir e gere um resumo priorizado de "
        "achados e possíveis vulnerabilidades.\n\n"
        f"```\n{text}\n```"
    )
    return provider.chat([{"role": "user", "content": prompt}], system=_SYSTEM)
