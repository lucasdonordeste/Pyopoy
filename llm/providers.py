"""Provedores de LLM unificados (Claude, OpenAI, Gemini).

Todas as implementações expõem a mesma interface (:class:`LLMProvider`):

    provider.chat(messages, system=None, **kw) -> str
    provider.stream(messages, system=None) -> Iterator[str]

onde ``messages`` é uma lista de dicts ``{"role": "user"|"assistant", "content": str}``.

Os imports das SDKs são feitos DENTRO dos métodos (lazy) para que este módulo
possa ser importado mesmo sem todas as bibliotecas instaladas. Quando falta a SDK
ou a chave de API, levantamos :class:`LLMError` com uma mensagem amigável (sem
stacktrace cru) — quem chama decide como exibir via :mod:`core.console`.
"""
from __future__ import annotations

import os
from typing import Iterator, Sequence

from core.config import get_config

# Mensagem default máxima por resposta (streaming usa folga maior).
_MAX_TOKENS = 8000
_MAX_TOKENS_STREAM = 16000


class LLMError(Exception):
    """Erro amigável de provedor (SDK ausente, chave faltando, falha de API)."""


# Mapeia o nome do provedor -> (nome do pacote PyPI, variável de ambiente da chave).
_INSTALL_HINT = {
    "claude": ("anthropic", "ANTHROPIC_API_KEY"),
    "openai": ("openai", "OPENAI_API_KEY"),
    "gemini": ("google-genai", "GEMINI_API_KEY"),
}


def _require_key(provider: str, env_var: str) -> str:
    """Retorna a chave de ambiente ou levanta LLMError com instrução clara."""
    key = os.environ.get(env_var)
    if not key:
        raise LLMError(
            f"Variável de ambiente {env_var} não definida. "
            f"Exporte sua chave do provedor '{provider}' "
            f"(ex.: export {env_var}=...) ou use um arquivo .env."
        )
    return key


def _normalize_messages(messages: Sequence[dict]) -> list[dict]:
    """Garante uma lista de dicts com 'role'/'content' (strings)."""
    out: list[dict] = []
    for m in messages:
        role = str(m.get("role", "user"))
        content = str(m.get("content", ""))
        out.append({"role": role, "content": content})
    return out


class LLMProvider:
    """Interface base. Subclasses implementam ``chat`` e ``stream``."""

    name: str = "base"

    def __init__(self, model: str):
        self.model = model

    def chat(self, messages: Sequence[dict], system: str | None = None, **kw) -> str:
        """Envia ``messages`` e retorna o texto completo da resposta."""
        raise NotImplementedError

    def stream(self, messages: Sequence[dict], system: str | None = None) -> Iterator[str]:
        """Itera trechos de texto da resposta conforme chegam."""
        raise NotImplementedError


class ClaudeProvider(LLMProvider):
    """Provedor Anthropic Claude (SDK ``anthropic``).

    Usa prompt caching no system prompt (quando grande) para reduzir custo em
    chamadas repetidas com o mesmo contexto.
    """

    name = "claude"

    def _client(self):
        try:
            import anthropic  # lazy
        except ImportError as exc:
            raise LLMError(
                "SDK da Anthropic não instalada. Instale com: pip install anthropic"
            ) from exc
        key = _require_key("claude", "ANTHROPIC_API_KEY")
        return anthropic.Anthropic(api_key=key)

    def _system_param(self, system: str | None):
        """Monta o parâmetro ``system`` com cache_control para prompts grandes."""
        if not system:
            return None
        # Cacheia o system prompt (prefixo estável) para abater custo nas próximas
        # chamadas com o mesmo contexto.
        return [
            {
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"},
            }
        ]

    def chat(self, messages: Sequence[dict], system: str | None = None, **kw) -> str:
        client = self._client()
        try:
            resp = client.messages.create(
                model=self.model,
                max_tokens=kw.get("max_tokens", _MAX_TOKENS),
                system=self._system_param(system),
                messages=_normalize_messages(messages),
            )
        except Exception as exc:  # anthropic.* errors
            raise LLMError(self._friendly(exc)) from exc
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")

    def stream(self, messages: Sequence[dict], system: str | None = None) -> Iterator[str]:
        client = self._client()
        try:
            with client.messages.stream(
                model=self.model,
                max_tokens=_MAX_TOKENS_STREAM,
                system=self._system_param(system),
                messages=_normalize_messages(messages),
            ) as stream:
                yield from stream.text_stream
        except Exception as exc:
            raise LLMError(self._friendly(exc)) from exc

    @staticmethod
    def _friendly(exc: Exception) -> str:
        msg = str(getattr(exc, "message", "") or exc)
        cls = exc.__class__.__name__
        if "Authentication" in cls or "401" in msg:
            return "Chave da Anthropic (ANTHROPIC_API_KEY) inválida ou sem permissão."
        if "RateLimit" in cls or "429" in msg:
            return "Limite de requisições da Anthropic atingido. Tente novamente em instantes."
        if "NotFound" in cls or "404" in msg:
            return "Modelo Claude inválido. Ajuste llm.models.claude no config."
        return f"Falha ao falar com a Anthropic: {msg}"


class OpenAIProvider(LLMProvider):
    """Provedor OpenAI (SDK ``openai``)."""

    name = "openai"

    def _client(self):
        try:
            from openai import OpenAI  # lazy
        except ImportError as exc:
            raise LLMError(
                "SDK da OpenAI não instalada. Instale com: pip install openai"
            ) from exc
        key = _require_key("openai", "OPENAI_API_KEY")
        return OpenAI(api_key=key)

    def _payload(self, messages: Sequence[dict], system: str | None) -> list[dict]:
        msgs: list[dict] = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.extend(_normalize_messages(messages))
        return msgs

    def chat(self, messages: Sequence[dict], system: str | None = None, **kw) -> str:
        client = self._client()
        try:
            resp = client.chat.completions.create(
                model=self.model,
                messages=self._payload(messages, system),
            )
        except Exception as exc:
            raise LLMError(self._friendly(exc)) from exc
        return resp.choices[0].message.content or ""

    def stream(self, messages: Sequence[dict], system: str | None = None) -> Iterator[str]:
        client = self._client()
        try:
            stream = client.chat.completions.create(
                model=self.model,
                messages=self._payload(messages, system),
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
        except Exception as exc:
            raise LLMError(self._friendly(exc)) from exc

    @staticmethod
    def _friendly(exc: Exception) -> str:
        msg = str(getattr(exc, "message", "") or exc)
        cls = exc.__class__.__name__
        if "Authentication" in cls or "401" in msg:
            return "Chave da OpenAI (OPENAI_API_KEY) inválida ou sem permissão."
        if "RateLimit" in cls or "429" in msg:
            return "Limite de requisições da OpenAI atingido. Tente novamente em instantes."
        if "NotFound" in cls or "404" in msg:
            return "Modelo OpenAI inválido. Ajuste llm.models.openai no config."
        return f"Falha ao falar com a OpenAI: {msg}"


class GeminiProvider(LLMProvider):
    """Provedor Google Gemini (SDK ``google-genai`` — ``import google.genai``)."""

    name = "gemini"

    def _client(self):
        try:
            from google import genai  # lazy (pacote google-genai)
        except ImportError as exc:
            raise LLMError(
                "SDK do Google Gemini não instalada. Instale com: pip install google-genai"
            ) from exc
        key = _require_key("gemini", "GEMINI_API_KEY")
        return genai.Client(api_key=key)

    def _contents(self, messages: Sequence[dict]) -> list[dict]:
        """Converte mensagens para o formato do Gemini (role 'user'/'model')."""
        contents: list[dict] = []
        for m in _normalize_messages(messages):
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        return contents

    def _gen_config(self, system: str | None):
        from google.genai import types  # lazy

        if system:
            return types.GenerateContentConfig(system_instruction=system)
        return None

    def chat(self, messages: Sequence[dict], system: str | None = None, **kw) -> str:
        client = self._client()
        try:
            resp = client.models.generate_content(
                model=self.model,
                contents=self._contents(messages),
                config=self._gen_config(system),
            )
        except Exception as exc:
            raise LLMError(self._friendly(exc)) from exc
        return resp.text or ""

    def stream(self, messages: Sequence[dict], system: str | None = None) -> Iterator[str]:
        client = self._client()
        try:
            stream = client.models.generate_content_stream(
                model=self.model,
                contents=self._contents(messages),
                config=self._gen_config(system),
            )
            for chunk in stream:
                if getattr(chunk, "text", None):
                    yield chunk.text
        except Exception as exc:
            raise LLMError(self._friendly(exc)) from exc

    @staticmethod
    def _friendly(exc: Exception) -> str:
        msg = str(exc)
        if "API_KEY" in msg or "PERMISSION" in msg or "401" in msg or "403" in msg:
            return "Chave do Gemini (GEMINI_API_KEY) inválida ou sem permissão."
        if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
            return "Limite de requisições do Gemini atingido. Tente novamente em instantes."
        if "404" in msg or "NOT_FOUND" in msg:
            return "Modelo Gemini inválido. Ajuste llm.models.gemini no config."
        return f"Falha ao falar com o Gemini: {msg}"


_PROVIDERS = {
    "claude": ClaudeProvider,
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
}


def get_provider(name: str | None = None) -> LLMProvider:
    """Retorna o provedor configurado (ou ``name``), com o modelo do config.

    ``name`` vem de ``get_config()["llm"]["provider"]`` quando ``None``.
    O modelo correspondente vem de ``get_config()["llm"]["models"][name]``.
    """
    cfg = get_config()
    llm_cfg = cfg.get("llm", {})
    provider_name = (name or llm_cfg.get("provider") or "claude").lower()

    cls = _PROVIDERS.get(provider_name)
    if cls is None:
        opcoes = ", ".join(sorted(_PROVIDERS))
        raise LLMError(
            f"Provedor de LLM desconhecido: '{provider_name}'. Opções: {opcoes}."
        )

    models = llm_cfg.get("models", {})
    model = models.get(provider_name)
    if not model:
        raise LLMError(
            f"Modelo não configurado para '{provider_name}' "
            f"(defina llm.models.{provider_name} no config.json)."
        )
    return cls(model)
