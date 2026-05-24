"""Modo Automático: orquestra os módulos de scan num pipeline robusto.

Cada passo roda em ``try/except`` independente (um passo quebrado não derruba os
demais) e usa as assinaturas não-interativas estáveis do contrato. Os imports são
preguiçosos, dentro de ``run()``, para que um módulo com problema de import não
inviabilize o fluxo inteiro.
"""
from __future__ import annotations

from typing import Callable

from core import console
from core.paths import target_dir


def _step(label: str, func: Callable[[], object]) -> None:
    """Executa ``func`` isolando erros e reportando o resultado via console."""
    console.step(label)
    try:
        func()
    except Exception as exc:  # noqa: BLE001
        console.error(f"Falha em '{label}': {exc}")


def run() -> None:
    """Entrada interativa do Modo Automático."""
    console.section("Modo Automático")
    console.info("Executa um pipeline completo de reconhecimento e scan.")

    target = console.ask("Digite o domínio ou URL alvo").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    domain_path = target_dir(target)
    console.info(f"Resultados serão salvos em: {domain_path}")

    # Imports preguiçosos: isolam falhas de import por módulo.
    try:
        from . import discovery
    except Exception as exc:  # noqa: BLE001
        discovery = None
        console.error(f"Módulo 'discovery' indisponível: {exc}")
    try:
        from . import fuzzing
    except Exception as exc:  # noqa: BLE001
        fuzzing = None
        console.error(f"Módulo 'fuzzing' indisponível: {exc}")
    try:
        from . import miscellaneous
    except Exception as exc:  # noqa: BLE001
        miscellaneous = None
        console.error(f"Módulo 'miscellaneous' indisponível: {exc}")
    try:
        from . import passwords
    except Exception as exc:  # noqa: BLE001
        passwords = None
        console.error(f"Módulo 'passwords' indisponível: {exc}")
    try:
        from . import report
    except Exception as exc:  # noqa: BLE001
        report = None
        console.error(f"Módulo 'report' indisponível: {exc}")

    console.rule("Iniciando verificações completas")

    # 1) Descoberta e enumeração
    if discovery is not None:
        _step("Enumeração de subdomínios",
              lambda: discovery.enumerate_subdomains(target, domain_path))
        _step("Enumeração de APIs",
              lambda: discovery.enum_apis(target, domain_path))

    # 2) Fuzzing de diretórios/arquivos
    if fuzzing is not None:
        _step("Fuzzing com Gobuster",
              lambda: fuzzing.gobuster_attack(target, domain_path))
        _step("Fuzzing com FFUF",
              lambda: fuzzing.ffuf_attack(target, domain_path))

    # 3) Verificações de segurança diversas
    if miscellaneous is not None:
        _step("Verificação de SSL",
              lambda: miscellaneous.check_ssl_security(target, domain_path))
        _step("Verificação de headers de segurança",
              lambda: miscellaneous.check_headers_security(target, domain_path))
        _step("Verificação de DNS",
              lambda: miscellaneous.check_dns_security(target, domain_path))
        _step("Consulta WHOIS",
              lambda: miscellaneous.check_whois_info(target, domain_path))

    # 4) Brute-force de credenciais (opcional)
    if passwords is not None and console.confirm(
        "Executar brute-force SSH com Hydra? (pode ser demorado)", default=False
    ):
        _step("Brute-force SSH (Hydra)",
              lambda: passwords.hydra_attack(target, "ssh", domain_path))

    # 5) Relatório final
    if report is not None:
        _step("Geração do relatório final",
              lambda: report.generate_report(target))

    console.success("Modo Automático finalizado!")
