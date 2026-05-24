"""Configuração centralizada do Pyopoy.

- Caminhos absolutos baseados na raiz do projeto (funciona de qualquer CWD).
- Carregamento preguiçoso com cache; cria um config padrão se não existir.
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.json"

DEFAULT_CONFIG = {
    "seclists_path": str(PROJECT_ROOT / "SecLists"),
    "output_directory": str(PROJECT_ROOT / "results"),
    "log_file": str(PROJECT_ROOT / "pyopoy.log"),
    "osint_brazuca_path": str(PROJECT_ROOT / "osint-brazuca-regex"),
    "llm": {
        # provedor padrão: "claude" | "openai" | "gemini"
        "provider": "claude",
        "models": {
            "claude": "claude-opus-4-7",
            "openai": "gpt-5.1",
            "gemini": "gemini-2.5-pro",
        },
    },
}

_cache: dict | None = None


def _merge(base: dict, override: dict) -> dict:
    """Merge raso com tratamento especial para o bloco aninhado ``llm``."""
    merged = {**base, **override}
    llm = {**base.get("llm", {}), **(override.get("llm") or {})}
    llm["models"] = {
        **base.get("llm", {}).get("models", {}),
        **((override.get("llm") or {}).get("models") or {}),
    }
    merged["llm"] = llm
    return merged


def get_config(reload: bool = False) -> dict:
    """Retorna a configuração efetiva (defaults + config.json)."""
    global _cache
    if _cache is not None and not reload:
        return _cache

    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}

    _cache = _merge(DEFAULT_CONFIG, data)
    return _cache


def save_config(config: dict | None = None) -> None:
    """Persiste a configuração em disco e atualiza o cache."""
    global _cache
    cfg = config if config is not None else get_config()
    CONFIG_FILE.write_text(
        json.dumps(cfg, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    _cache = cfg


def update_config(key: str, value) -> None:
    """Atualiza uma chave de topo e persiste."""
    cfg = dict(get_config())
    cfg[key] = value
    save_config(cfg)


def create_config() -> None:
    """Cria config.json com os valores padrão caso ainda não exista."""
    if not CONFIG_FILE.exists():
        save_config(dict(DEFAULT_CONFIG))
