"""Estrutura de diretórios de resultados (multiplataforma)."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from .config import get_config


def results_root() -> Path:
    root = Path(get_config()["output_directory"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def target_slug(target: str) -> str:
    """Deriva um nome de pasta seguro a partir de uma URL ou domínio."""
    t = (target or "").strip().strip("\"'")
    if t.startswith(("http://", "https://")):
        netloc = urlparse(t).netloc
        host = netloc.split("@")[-1].split(":")[0]
        return host or "target"
    # domínio/host simples ou caminho
    host = t.split("/")[0].split(":")[0]
    # remove caracteres problemáticos em qualquer SO
    for ch in '<>:"/\\|?*':
        host = host.replace(ch, "_")
    return host or "target"


def target_dir(target: str, *parts: str) -> Path:
    """Retorna (criando) results/<slug>/<parts...>."""
    d = results_root() / target_slug(target)
    for part in parts:
        d = d / part
    d.mkdir(parents=True, exist_ok=True)
    return d


# Compatibilidade com a API antiga.
def create_domain_structure(target: str) -> str:
    return str(target_dir(target))
