"""Geração de relatório consolidado por alvo.

Os resultados ficam em ``results/<slug>/...`` (pastas por domínio). Este módulo
percorre essa árvore recursivamente, concatena os ``.txt`` / ``summary`` numa
saída legível e devolve o caminho do relatório.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from core import console
from core.paths import target_dir, target_slug

# Extensões consideradas relevantes para o relatório.
_REPORT_EXTENSIONS = {".txt", ".json", ".csv", ".log"}
# Nome do arquivo de relatório (excluído da varredura para não se auto-incluir).
_REPORT_NAME = "relatorio.txt"


def _collect_files(root: Path) -> list[Path]:
    """Devolve os arquivos relevantes sob ``root``, ordenados (summaries primeiro)."""
    if not root.exists():
        return []

    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.name == _REPORT_NAME:
            continue
        if path.suffix.lower() in _REPORT_EXTENSIONS:
            files.append(path)

    # Summaries ganham prioridade; depois ordem alfabética estável pelo caminho.
    files.sort(key=lambda p: (0 if "summary" in p.name.lower() else 1, str(p).lower()))
    return files


def generate_report(target: str) -> Path:
    """Gera um relatório consolidado para ``target`` e devolve seu caminho.

    Percorre recursivamente ``results/<slug>/``, concatena os arquivos de texto
    encontrados e grava ``relatorio.txt`` na raiz da pasta do alvo.
    """
    domain_path = target_dir(target)
    slug = target_slug(target)
    report_path = domain_path / _REPORT_NAME
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    files = _collect_files(domain_path)

    with report_path.open("w", encoding="utf-8") as report:
        report.write(f"🔍 Relatório de Testes - {slug}\n")
        report.write("=" * 60 + "\n")
        report.write(f"Alvo: {target}\n")
        report.write(f"Gerado em: {timestamp}\n")
        report.write(f"Arquivos consolidados: {len(files)}\n")
        report.write("=" * 60 + "\n\n")

        if not files:
            report.write(
                "Nenhum resultado encontrado para este alvo.\n"
                "Execute os módulos de scan antes de gerar o relatório.\n"
            )
        else:
            for path in files:
                rel = path.relative_to(domain_path)
                report.write(f"📂 {rel}\n")
                report.write("-" * 60 + "\n")
                try:
                    content = path.read_text(encoding="utf-8", errors="ignore")
                except OSError as exc:
                    content = f"[erro ao ler arquivo: {exc}]"
                report.write(content.rstrip() + "\n\n")

    console.success(f"Relatório final gerado: {report_path}")
    if files:
        console.info(f"{len(files)} arquivo(s) de resultado consolidado(s).")
    else:
        console.warn("Nenhum resultado encontrado para o alvo.")

    return report_path


def run() -> None:
    """Entrada interativa do gerador de relatórios."""
    console.section("Gerador de Relatórios")
    console.info("Consolida os resultados de um alvo num relatório legível.")

    target = console.ask("Digite o alvo para gerar o relatório").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    generate_report(target)
