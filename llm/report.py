"""Relatório de pentest em linguagem natural com auxílio de LLM."""
from __future__ import annotations

from pathlib import Path

from core.paths import target_dir

from .providers import LLMError, get_provider

# Limite de contexto para o relatório (resultados costumam ser grandes).
_MAX_CHARS = 80_000

_SYSTEM = (
    "Você é um consultor de segurança redigindo um relatório de pentest/bug bounty. "
    "Com base nos resultados brutos das ferramentas, produza um relatório "
    "profissional em português e Markdown, com duas seções:\n"
    "1) SUMÁRIO EXECUTIVO — linguagem acessível para gestores, destacando riscos "
    "e impacto de negócio.\n"
    "2) DETALHES TÉCNICOS — achados por severidade, evidências, e recomendações de "
    "remediação acionáveis.\n"
    "Seja honesto: se houver poucos dados, diga o que falta coletar."
)


def _gather(results_dir_or_target: str) -> tuple[str, str]:
    """Resolve a entrada em (rótulo, texto consolidado dos resultados).

    Aceita um caminho de diretório/arquivo OU um alvo (domínio/URL) — neste caso
    usa ``core.paths.target_dir`` para localizar a pasta de resultados.
    """
    raw = str(results_dir_or_target or "").strip()
    if not raw:
        raise LLMError("Informe um diretório de resultados ou um alvo.")

    path = Path(raw)
    if not path.exists():
        # Trata como alvo (domínio/URL) e resolve a pasta de resultados.
        path = target_dir(raw)

    label = raw
    if path.is_file():
        return label, path.read_text(encoding="utf-8", errors="ignore")

    parts: list[str] = []
    for f in sorted(path.rglob("*")):
        if not f.is_file():
            continue
        try:
            content = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if content.strip():
            parts.append(f"===== {f.name} =====\n{content}")
    return label, "\n\n".join(parts)


def build_report(results_dir_or_target: str) -> str:
    """Gera um relatório em linguagem natural (executivo + técnico)."""
    label, text = _gather(results_dir_or_target)
    if not text.strip():
        raise LLMError(
            f"Nenhum resultado encontrado para '{label}'. "
            "Execute varreduras antes de gerar o relatório."
        )

    if len(text) > _MAX_CHARS:
        text = text[:_MAX_CHARS] + "\n\n[...conteúdo truncado para o relatório...]"

    prompt = (
        f"Gere o relatório de segurança para o alvo/escopo: {label}.\n\n"
        f"Resultados coletados:\n```\n{text}\n```"
    )
    return get_provider().chat([{"role": "user", "content": prompt}], system=_SYSTEM)
