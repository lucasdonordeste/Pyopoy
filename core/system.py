"""Helpers multiplataforma (macOS, Windows, Linux)."""
from __future__ import annotations

import platform
import shutil
import webbrowser


def os_name() -> str:
    """Retorna 'mac', 'windows' ou 'linux'."""
    system = platform.system().lower()
    if system == "darwin":
        return "mac"
    if system == "windows":
        return "windows"
    return "linux"


def is_windows() -> bool:
    return os_name() == "windows"


def is_mac() -> bool:
    return os_name() == "mac"


def is_linux() -> bool:
    return os_name() == "linux"


def has(tool: str) -> bool:
    """True se o executável existe no PATH (multiplataforma)."""
    return shutil.which(tool) is not None


def open_browser(url: str) -> bool:
    """Abre a URL no navegador padrão (funciona nos três SOs)."""
    try:
        return webbrowser.open(url)
    except Exception:
        return False
