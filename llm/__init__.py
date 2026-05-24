"""Pacote de integração com LLMs (Claude, OpenAI, Gemini).

Expõe provedores e ferramentas de alto nível (análise de resultados, assistente
interativo, geração de payloads/wordlists e relatório em linguagem natural).

- Carrega variáveis de ambiente de um arquivo ``.env`` (se houver) no import.
- As SDKs (anthropic/openai/google-genai) são importadas preguiçosamente dentro
  dos métodos para que este pacote importe mesmo sem todas instaladas.

Variáveis de ambiente esperadas (uma por provedor usado):
    OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY
"""
from __future__ import annotations

# Carrega .env de forma silenciosa, se python-dotenv estiver disponível.
try:  # pragma: no cover - dependência opcional
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

from .providers import (
    ClaudeProvider,
    GeminiProvider,
    LLMError,
    LLMProvider,
    OpenAIProvider,
    get_provider,
)

__all__ = [
    "LLMProvider",
    "LLMError",
    "OpenAIProvider",
    "ClaudeProvider",
    "GeminiProvider",
    "get_provider",
]
