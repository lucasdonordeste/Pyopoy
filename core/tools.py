"""Verificação e instalação de ferramentas externas (multiplataforma).

Porte de ``modules/utils.py`` usando o núcleo novo (``core.console``,
``core.shell``, ``core.system``). Toda instalação é preguiçosa: importar este
módulo nunca dispara I/O de rede ou execução de comandos.

Estratégia por SO:
- Linux: gestor de pacotes detectado (apt/dnf/pacman) com ``sudo``.
- macOS: ``brew`` (sem ``sudo``).
- Windows: tenta ``winget``/``scoop``/``choco``; o que faltar vira instrução
  manual. NUNCA usa ``sudo`` no Windows.
- Ferramentas Go: ``go install`` (igual em todos os SOs).
- Pacotes pip: ``sys.executable -m pip`` (o Python atual).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

from . import console
from . import system
from .shell import run_command, which

# Versão mínima de Go para compilar/instalar as ferramentas Go.
MIN_GO_VERSION = (1, 21)

# Dicionário de ferramentas necessárias (mesmo conjunto da versão antiga).
# Campos:
#   - go_install: comando ``go install`` (lista de args) p/ ferramentas em Go.
#   - package:    nome do pacote no gestor de pacotes do SO.
#   - min_go_version: versão mínima do Go quando aplicável.
#   - custom_install: nome de função neste módulo para instalação especial.
#   - pip_package: True se for um pacote Python (instalado via pip).
TOOLS_REQUIRED: dict[str, dict] = {
    "subfinder": {
        "go_install": "github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        "package": None,
        "min_go_version": (1, 19),
    },
    "chaos": {
        "go_install": "github.com/projectdiscovery/chaos-client/cmd/chaos@latest",
        "package": None,
        "min_go_version": (1, 19),
    },
    "amass": {
        "go_install": "github.com/owasp-amass/amass/v4/...@master",
        "package": None,
        "min_go_version": (1, 19),
    },
    "findomain": {
        "go_install": None,
        "package": None,
        "min_go_version": None,
        "custom_install": "install_findomain",
    },
    "wfuzz": {
        "go_install": None,
        "package": "wfuzz",
        "min_go_version": None,
    },
    "gobuster": {
        "go_install": "github.com/OJ/gobuster/v3@latest",
        "package": None,
        "min_go_version": (1, 19),
    },
    "ffuf": {
        "go_install": "github.com/ffuf/ffuf@latest",
        "package": None,
        "min_go_version": (1, 19),
    },
    "hydra": {
        "go_install": None,
        "package": "hydra",
        "min_go_version": None,
    },
    "john": {
        "go_install": None,
        "package": "john",
        "min_go_version": None,
    },
    "nmap": {
        "go_install": None,
        "package": "nmap",
        "min_go_version": None,
    },
    "sqlmap": {
        "go_install": None,
        "package": "sqlmap",
        "min_go_version": None,
    },
    "nikto": {
        "go_install": None,
        "package": "nikto",
        "min_go_version": None,
    },
    "metabigor": {
        "go_install": "github.com/j3ssie/metabigor@latest",
        "package": None,
        "min_go_version": (1, 19),
    },
    "git": {
        "go_install": None,
        "package": "git",
        "min_go_version": None,
    },
    "go": {
        "go_install": None,
        "package": "golang",
        "min_go_version": None,
    },
    "gitpython": {
        "go_install": None,
        "package": "gitpython",
        "min_go_version": None,
        "pip_package": True,
        "import_name": "git",
    },
    "tqdm": {
        "go_install": None,
        "package": "tqdm",
        "min_go_version": None,
        "pip_package": True,
        "import_name": "tqdm",
    },
}


# --------------------------------------------------------------------------- #
# Verificação
# --------------------------------------------------------------------------- #
def is_tool_installed(tool: str) -> bool:
    """True se a ferramenta/pacote ``tool`` está disponível."""
    info = TOOLS_REQUIRED.get(tool, {})

    # Pacote Python: verifica via importlib.metadata.
    if info.get("pip_package"):
        try:
            metadata.version(info.get("package", tool))
            return True
        except metadata.PackageNotFoundError:
            return False

    # Binário no PATH.
    if not which(tool):
        return False

    # Findomain: confirma que executa de fato.
    if tool == "findomain":
        try:
            res = subprocess.run(
                ["findomain", "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            return res.returncode == 0
        except OSError:
            return False

    return True


def check_installed_tools() -> tuple[list[str], list[str]]:
    """Lista quais ferramentas estão instaladas e quais faltam.

    Retorna ``(installed, missing)``.
    """
    installed: list[str] = []
    missing: list[str] = []

    console.section("Verificando ferramentas instaladas")

    for tool in TOOLS_REQUIRED:
        if is_tool_installed(tool):
            installed.append(tool)
        else:
            missing.append(tool)

    if installed:
        console.success("Ferramentas instaladas:")
        for tool in installed:
            console.hint(f"  ├─ {tool}")

    if missing:
        console.warn("Ferramentas faltando:")
        for tool in missing:
            console.hint(f"  ├─ {tool}")

    return installed, missing


def get_go_version() -> tuple[int, int] | None:
    """Versão do Go instalada como ``(major, minor)`` ou ``None``."""
    if not which("go"):
        return None
    try:
        output = subprocess.check_output(["go", "version"], text=True)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"go(\d+)\.(\d+)", output)
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)))


def _go_version_ok(tool: str) -> bool:
    """True se a versão do Go atende ao mínimo exigido pela ferramenta."""
    required = TOOLS_REQUIRED[tool].get("min_go_version")
    if not required:
        return True
    current = get_go_version()
    if not current:
        return False
    return current >= required


# --------------------------------------------------------------------------- #
# Detecção do gestor de pacotes
# --------------------------------------------------------------------------- #
def _linux_package_manager() -> tuple[str, list[str], list[str]] | None:
    """Detecta o gestor de pacotes do Linux.

    Retorna ``(nome, update_cmd, install_prefix)`` ou ``None`` se nenhum achado.
    """
    if which("apt-get"):
        return ("apt", ["sudo", "apt-get", "update"],
                ["sudo", "apt-get", "install", "-y"])
    if which("apt"):
        return ("apt", ["sudo", "apt", "update"],
                ["sudo", "apt", "install", "-y"])
    if which("dnf"):
        return ("dnf", [], ["sudo", "dnf", "install", "-y"])
    if which("pacman"):
        return ("pacman", [], ["sudo", "pacman", "-S", "--noconfirm"])
    return None


def _windows_package_manager() -> tuple[str, list[str]] | None:
    """Detecta winget/scoop/choco no Windows. Retorna ``(nome, install_prefix)``."""
    if which("winget"):
        return ("winget", ["winget", "install", "-e", "--id"])
    if which("scoop"):
        return ("scoop", ["scoop", "install"])
    if which("choco"):
        return ("choco", ["choco", "install", "-y"])
    return None


# --------------------------------------------------------------------------- #
# Instaladores específicos
# --------------------------------------------------------------------------- #
def _install_system_package(tool: str, package: str) -> bool:
    """Instala um pacote de sistema usando o gestor adequado ao SO."""
    if system.is_mac():
        if not which("brew"):
            console.error(
                f"Homebrew não encontrado. Instale {tool} manualmente "
                "(https://brew.sh) ou via outro gestor."
            )
            return False
        # brew nunca usa sudo.
        return run_command(["brew", "install", package]).ok

    if system.is_linux():
        pm = _linux_package_manager()
        if not pm:
            console.error(
                f"Nenhum gestor de pacotes suportado encontrado. "
                f"Instale {tool} ({package}) manualmente."
            )
            return False
        _name, update_cmd, install_prefix = pm
        if update_cmd:
            run_command(update_cmd)
        return run_command(install_prefix + [package]).ok

    if system.is_windows():
        pm = _windows_package_manager()
        if not pm:
            console.warn(
                f"Instale {tool} manualmente no Windows (winget/scoop/choco "
                f"não encontrados). Procure por '{tool}'."
            )
            return False
        _name, install_prefix = pm
        return run_command(install_prefix + [package]).ok

    console.warn(f"SO não suportado para instalação automática de {tool}.")
    return False


def _install_go_tool(tool: str, module_path: str) -> bool:
    """Instala uma ferramenta Go via ``go install`` (igual em todos os SOs)."""
    if not which("go"):
        console.error(
            f"Go não encontrado no PATH; necessário para instalar {tool}. "
            "Instale o Go em https://go.dev/dl/."
        )
        return False
    if not _go_version_ok(tool):
        required = TOOLS_REQUIRED[tool]["min_go_version"]
        console.error(
            f"{tool} requer Go {required[0]}.{required[1]}+ "
            f"(atual: {get_go_version()})."
        )
        return False
    env = {**os.environ, "GO111MODULE": "on"}
    return run_command(["go", "install", "-v", module_path], env=env).ok


def _install_pip_package(tool: str, package: str) -> bool:
    """Instala um pacote Python usando o interpretador atual."""
    return run_command(
        [sys.executable, "-m", "pip", "install", package]
    ).ok


def _ensure_rust() -> bool:
    """Garante que ``cargo`` está disponível (instala via rustup se faltar)."""
    if which("cargo"):
        return True

    if system.is_windows():
        console.warn(
            "Rust/Cargo não encontrado. Instale via "
            "https://rustup.rs/ (rustup-init.exe) e reabra o terminal."
        )
        return False

    console.step("Rust não encontrado; instalando via rustup...")
    # rustup usa um script de shell oficial; sem input do usuário interpolado.
    ok = run_command(
        ["sh", "-c",
         "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y"]
    ).ok
    if ok:
        cargo_bin = Path.home() / ".cargo" / "bin"
        os.environ["PATH"] = f"{cargo_bin}{os.pathsep}{os.environ.get('PATH', '')}"
    return ok and which("cargo")


def install_findomain() -> bool:
    """Instala o Findomain compilando do código-fonte via Cargo (Rust).

    Multiplataforma: clona o repositório, compila com ``cargo build --release``
    e copia o binário para um diretório no PATH apropriado ao SO.
    """
    console.section("Instalando Findomain (código-fonte, via Cargo)")

    if not _ensure_rust():
        console.error("Cargo indisponível; não é possível compilar o Findomain.")
        _findomain_manual_hint()
        return False

    tmp_root = Path(tempfile.mkdtemp(prefix="findomain_"))
    repo_dir = tmp_root / "findomain"
    try:
        console.step("Clonando repositório do Findomain...")
        clone = run_command(
            ["git", "clone", "--depth", "1",
             "https://github.com/findomain/findomain.git", str(repo_dir)]
        )
        if not clone.ok:
            console.error("Falha ao clonar o repositório do Findomain.")
            _findomain_manual_hint()
            return False

        console.step("Compilando Findomain (cargo build --release)...")
        build = run_command(["cargo", "build", "--release"], cwd=repo_dir)
        if not build.ok:
            console.error("Falha ao compilar o Findomain.")
            _findomain_manual_hint()
            return False

        binary_name = "findomain.exe" if system.is_windows() else "findomain"
        binary = repo_dir / "target" / "release" / binary_name
        if not binary.exists():
            console.error("Binário compilado do Findomain não encontrado.")
            return False

        if _install_binary(binary, "findomain"):
            console.success("Findomain instalado com sucesso!")
            return True
        _findomain_manual_hint()
        return False
    except Exception as exc:  # noqa: BLE001 - degrade com mensagem clara
        console.error(f"Erro ao instalar o Findomain: {exc}")
        _findomain_manual_hint()
        return False
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def _install_binary(binary: Path, name: str) -> bool:
    """Copia ``binary`` para um diretório do PATH apropriado ao SO."""
    if system.is_windows():
        # Sem sudo no Windows: instala em %LOCALAPPDATA%\Programs\pyopoy\bin.
        dest_dir = (
            Path(os.environ.get("LOCALAPPDATA", Path.home()))
            / "Programs" / "pyopoy" / "bin"
        )
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / binary.name
        shutil.copy2(binary, dest)
        console.info(f"{name} instalado em {dest}")
        console.hint(f"Adicione '{dest_dir}' ao PATH se ainda não estiver.")
        return True

    # Linux/macOS: prefere ~/.local/bin (sem sudo); cai para /usr/local/bin.
    user_bin = Path.home() / ".local" / "bin"
    user_bin.mkdir(parents=True, exist_ok=True)
    dest = user_bin / binary.name
    try:
        shutil.copy2(binary, dest)
        os.chmod(dest, 0o755)
        console.info(f"{name} instalado em {dest}")
        if str(user_bin) not in os.environ.get("PATH", ""):
            console.hint(f"Adicione '{user_bin}' ao PATH se ainda não estiver.")
        return True
    except OSError:
        # Fallback com sudo para /usr/local/bin (apenas Unix).
        return run_command(
            ["sudo", "cp", str(binary), "/usr/local/bin/"]
        ).ok


def _findomain_manual_hint() -> None:
    console.hint("Instalação manual do Findomain:")
    console.hint("  1. Instale o Rust: https://rustup.rs/")
    console.hint("  2. git clone https://github.com/findomain/findomain.git")
    console.hint("  3. cd findomain && cargo build --release")
    console.hint("  4. Copie target/release/findomain para um diretório do PATH")


# --------------------------------------------------------------------------- #
# Orquestrador
# --------------------------------------------------------------------------- #
def _ensure_pip() -> bool:
    """Garante que o pip do interpretador atual está disponível."""
    res = subprocess.run(
        [sys.executable, "-m", "pip", "--version"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    if res.returncode == 0:
        return True
    console.warn(
        "pip não disponível no interpretador atual. "
        "Instale o pip e tente novamente."
    )
    return False


def install_tools() -> bool:
    """Instala (ou confirma) todas as ferramentas necessárias.

    Multiplataforma. Não usa ``sudo`` no Windows; degrada com instruções
    manuais quando não há gestor de pacotes adequado.
    """
    console.section("Instalando ferramentas necessárias")

    have_pip = _ensure_pip()

    for tool, info in TOOLS_REQUIRED.items():
        # Pacotes pip.
        if info.get("pip_package"):
            if is_tool_installed(tool):
                console.success(f"{tool} já instalado")
            elif have_pip:
                console.step(f"Instalando {tool} (pip)...")
                if not _install_pip_package(tool, info["package"]):
                    console.error(f"Falha ao instalar {tool} via pip.")
            else:
                console.warn(f"Pule {tool}: pip indisponível.")
            continue

        # Instalação personalizada (ex.: findomain).
        custom = info.get("custom_install")
        if custom:
            if is_tool_installed(tool):
                console.success(f"{tool} já instalado")
            else:
                func = globals().get(custom)
                if callable(func):
                    func()
                else:
                    console.error(f"Instalador '{custom}' não encontrado.")
            continue

        # Ferramentas Go.
        if info.get("go_install"):
            if is_tool_installed(tool):
                console.success(f"{tool} já instalado")
            else:
                console.step(f"Instalando {tool} (go install)...")
                _install_go_tool(tool, info["go_install"])
            continue

        # Pacotes de sistema.
        if info.get("package"):
            if is_tool_installed(tool):
                console.success(f"{tool} já instalado")
            else:
                console.step(f"Instalando {tool} ({info['package']})...")
                _install_system_package(tool, info["package"])
            continue

    return True
