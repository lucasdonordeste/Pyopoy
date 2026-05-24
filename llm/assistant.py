"""Assistente interativo de bug bounty com LLM."""
from __future__ import annotations

from core import console

from .providers import LLMError, get_provider

_SYSTEM = (
    "Você é um assistente especialista em bug bounty e testes de invasão, "
    "integrado a uma CLI chamada Pyopoy. Ajuda o usuário a planejar reconhecimento, "
    "interpretar resultados, sugerir payloads e ferramentas, e explicar "
    "vulnerabilidades. Seja prático e objetivo. Lembre o usuário de só testar "
    "alvos autorizados. Responda em português."
)


def ask(message: str, history: list[dict] | None = None) -> str:
    """Faz uma pergunta ao assistente e retorna a resposta completa.

    ``history`` (opcional): lista de mensagens anteriores no formato
    ``{"role": "user"|"assistant", "content": str}``.
    """
    msg = str(message or "").strip()
    if not msg:
        raise LLMError("Mensagem vazia.")
    messages = list(history or [])
    messages.append({"role": "user", "content": msg})
    return get_provider().chat(messages, system=_SYSTEM)


def chat_loop() -> None:
    """Loop interativo na CLI. Use ``/sair`` (ou ``/exit``) para encerrar.

    Usa streaming quando o provedor suportar; cai para resposta única em erro.
    """
    console.section("Assistente de Bug Bounty (IA)")
    console.info("Converse com a IA. Digite /sair para voltar ao menu.")

    try:
        provider = get_provider()
    except LLMError as exc:
        console.error(str(exc))
        return

    console.hint(f"Provedor: {provider.name} | modelo: {provider.model}")
    history: list[dict] = []

    while True:
        user_msg = console.ask("Você").strip()
        if not user_msg:
            continue
        if user_msg.lower() in ("/sair", "/exit", "/quit"):
            console.info("Encerrando o assistente...")
            return

        history.append({"role": "user", "content": user_msg})
        console.step("IA:")
        answer = ""
        try:
            for piece in provider.stream(history, system=_SYSTEM):
                answer += piece
                console.console.print(piece, end="", markup=False, highlight=False)
            console.console.print()  # quebra de linha final
        except LLMError as exc:
            console.error(str(exc))
            history.pop()  # descarta o turno que falhou
            continue

        # Espelha a resposta inteira aos sinks (dashboard web).
        console.emit_line(answer)
        history.append({"role": "assistant", "content": answer})
