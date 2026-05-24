"""Geração de payloads e wordlists com auxílio de LLM."""
from __future__ import annotations

from .providers import LLMError, get_provider

_PAYLOAD_SYSTEM = (
    "Você é um especialista em segurança ofensiva. Gera payloads de teste para "
    "bug bounty/pentest em alvos AUTORIZADOS. Dado um contexto (tipo de "
    "vulnerabilidade, tecnologia, parâmetro), produza uma lista variada e prática "
    "de payloads, com uma breve explicação de cada categoria. Não inclua instruções "
    "para causar dano destrutivo. Responda em português, em Markdown, com blocos de "
    "código para os payloads."
)

_WORDLIST_SYSTEM = (
    "Você é um especialista em reconhecimento e fuzzing. Gera wordlists úteis para "
    "descoberta (diretórios, parâmetros, subdomínios, nomes de usuário, etc.). "
    "Dado um contexto, retorne APENAS a wordlist, uma entrada por linha, sem "
    "numeração, sem comentários e sem texto extra."
)


def generate_payloads(context: str) -> str:
    """Gera payloads de teste a partir de um contexto livre."""
    ctx = str(context or "").strip()
    if not ctx:
        raise LLMError("Contexto vazio: descreva a vulnerabilidade/tecnologia/parâmetro.")
    prompt = f"Gere payloads para o seguinte contexto:\n\n{ctx}"
    return get_provider().chat([{"role": "user", "content": prompt}], system=_PAYLOAD_SYSTEM)


def generate_wordlist(context: str) -> str:
    """Gera uma wordlist (uma entrada por linha) a partir de um contexto livre."""
    ctx = str(context or "").strip()
    if not ctx:
        raise LLMError("Contexto vazio: descreva o alvo do fuzzing/descoberta.")
    prompt = f"Gere uma wordlist para o seguinte contexto:\n\n{ctx}"
    return get_provider().chat([{"role": "user", "content": prompt}], system=_WORDLIST_SYSTEM)
