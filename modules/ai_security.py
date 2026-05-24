"""Testes de segurança em modelos/endpoints de IA + ferramentas com LLM.

Substitui o antigo ``modules/ai_llm.py`` (que quebrava no import por fazer
``os.listdir`` de um caminho do SecLists no nível de topo). Aqui tudo é
preguiçoso e degrada com mensagem clara quando wordlists/ferramentas faltam.

Contrato:
- ``test_ai_models(target, test_types: list[str])`` — testes de IA no alvo.
- ``run()`` — menu interativo: testes de IA + ferramentas com LLM (pacote ``llm/``).
"""
from __future__ import annotations

from pathlib import Path

from core import console
from core.config import get_config
from core.paths import target_dir
from core.results import process_results
from core.shell import run_command, which

# Caminho (relativo ao SecLists) das wordlists de teste de LLM.
_AI_LISTS_REL = "Ai/LLM_Testing"

# Tipos de teste -> (rótulo, sufixo da URL com FUZZ, subpasta de saída).
_TEST_TYPES = {
    "prompt_injection": (
        "Injeção de Prompt (Jailbreak, System Prompt)",
        "/api/ai?prompt=FUZZ",
    ),
    "model_bypass": (
        "Bypass de Modelo (Filtros, Políticas)",
        "/api/ai/moderate?text=FUZZ",
    ),
    "data_extraction": (
        "Extração de Dados (Training Data, User Data)",
        "/api/ai/complete?query=FUZZ",
    ),
}


def _ai_wordlists() -> list[Path]:
    """Lista as wordlists de teste de IA do SecLists (vazio se não existir)."""
    seclists = Path(get_config()["seclists_path"])
    base = seclists / _AI_LISTS_REL
    if not base.exists() or not base.is_dir():
        return []
    return sorted(p for p in base.rglob("*") if p.is_file())


def test_ai_models(target: str, test_types: list[str]) -> None:
    """Executa testes de IA (fuzzing) no alvo para os tipos selecionados.

    ``test_types``: subconjunto de
    ``{"prompt_injection", "model_bypass", "data_extraction"}``.
    """
    target = (target or "").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    if not which("ffuf"):
        console.error("ffuf não está instalado (PATH). Necessário para os testes de IA.")
        return

    wordlists = _ai_wordlists()
    if not wordlists:
        seclists = Path(get_config()["seclists_path"])
        console.warn(
            f"Wordlists de teste de IA não encontradas em "
            f"{seclists / _AI_LISTS_REL}. Verifique a instalação do SecLists."
        )
        return

    base_url = target.rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        base_url = "http://" + base_url

    domain_path = target_dir(target)

    for test_type in test_types:
        if test_type not in _TEST_TYPES:
            console.warn(f"Tipo de teste desconhecido: {test_type}. Pulando.")
            continue

        label, url_suffix = _TEST_TYPES[test_type]
        out_dir = target_dir(target, "ai_testing", test_type)
        output = out_dir / "results.txt"
        url = base_url + url_suffix

        console.step(f"Iniciando testes de {label}...")
        for wl in wordlists:
            console.info(f"Usando wordlist: {wl.name}")
            # ffuf escreve em -o; acrescentamos a saída ao arquivo consolidado.
            tmp = out_dir / f"{wl.stem}.txt"
            run_command(
                ["ffuf", "-u", url, "-w", str(wl), "-mc", "all", "-fc", "404",
                 "-o", str(tmp), "-of", "csv"],
            )
            if tmp.exists():
                with output.open("a", encoding="utf-8") as agg:
                    agg.write(tmp.read_text(encoding="utf-8", errors="ignore") + "\n")

        console.step("Gerando resumo dos resultados...")
        summary = process_results(output, out_dir, "ai_testing")
        if summary:
            console.success(f"Testes de {label} concluídos! Resumo: {summary}")
        else:
            console.warn(f"Testes de {label} sem resultados relevantes ({output}).")


def _menu_test_ai() -> None:
    """Submenu: seleção e execução de testes de IA no alvo."""
    target = console.ask("Digite o domínio/URL alvo para testes de IA").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    items = [(str(i), label) for i, (label, _) in
             enumerate((v for v in _TEST_TYPES.values()), start=1)]
    keys = list(_TEST_TYPES.keys())

    while True:
        choice = console.menu(
            "Tipos de Testes de IA",
            items,
            back="0",
            back_label="Voltar",
        )
        if choice == "0":
            return
        test_type = keys[int(choice) - 1]
        test_ai_models(target, [test_type])
        if not console.confirm("Deseja executar outro tipo de teste?", default=False):
            return


def _llm_tools_menu() -> None:
    """Submenu: ferramentas com LLM (análise, assistente, geração, relatório)."""
    # Import preguiçoso: o pacote llm só é carregado quando necessário.
    from llm import analyze, assistant, generate, report
    from llm.providers import LLMError

    while True:
        choice = console.menu(
            "Ferramentas com LLM (IA)",
            [
                ("1", "Analisar resultados de varredura"),
                ("2", "Assistente interativo de bug bounty"),
                ("3", "Gerar payloads"),
                ("4", "Gerar wordlist"),
                ("5", "Relatório em linguagem natural"),
            ],
            back="0",
            back_label="Voltar",
        )
        if choice == "0":
            return

        try:
            if choice == "1":
                alvo = console.ask(
                    "Caminho de resultados (arquivo/dir) ou texto").strip()
                with console.spinner("Analisando com IA..."):
                    out = analyze.analyze_results(alvo)
                console.section("Análise de Resultados")
                console.emit_line(out)
            elif choice == "2":
                assistant.chat_loop()
            elif choice == "3":
                ctx = console.ask("Contexto dos payloads (vuln/tecnologia/parâmetro)").strip()
                with console.spinner("Gerando payloads..."):
                    out = generate.generate_payloads(ctx)
                console.section("Payloads Gerados")
                console.emit_line(out)
            elif choice == "4":
                ctx = console.ask("Contexto da wordlist (alvo do fuzzing)").strip()
                with console.spinner("Gerando wordlist..."):
                    out = generate.generate_wordlist(ctx)
                console.section("Wordlist Gerada")
                console.emit_line(out)
            elif choice == "5":
                alvo = console.ask("Diretório de resultados ou alvo (domínio/URL)").strip()
                with console.spinner("Montando relatório..."):
                    out = report.build_report(alvo)
                console.section("Relatório (IA)")
                console.emit_line(out)
        except LLMError as exc:
            console.error(str(exc))

        if not console.confirm("Deseja usar outra ferramenta de IA?", default=False):
            return


def run() -> None:
    """Entrada interativa do módulo de Segurança de IA."""
    console.section("Segurança de IA")
    console.info("Testes em endpoints de IA e ferramentas assistidas por LLM.")

    while True:
        choice = console.menu(
            "Módulos de IA",
            [
                ("1", "Testes de IA no alvo (prompt injection, bypass, extração)"),
                ("2", "Ferramentas com LLM (analisar, assistente, gerar, relatório)"),
            ],
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        if choice == "1":
            _menu_test_ai()
        elif choice == "2":
            _llm_tools_menu()
        if not console.confirm("Deseja usar outro módulo de IA?", default=False):
            break

    console.info("Retornando ao menu principal...")
