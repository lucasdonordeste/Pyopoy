"""Setup e bootstrap do Pyopoy (multiplataforma, não-destrutivo).

Distingue dois fluxos:

- :func:`ensure_setup` — RÁPIDO, roda a cada início: garante ``config.json`` e a
  pasta de resultados e apenas AVISA (sem instalar) se SecLists/OSINT faltarem.
- :func:`run_setup` — COMPLETO, disparado pela opção *Config* do menu: config +
  SecLists + OSINT + ferramentas + alias. Marca um sentinela para indicar que já
  rodou.

Nenhuma função aqui chama ``exit()``/``sys.exit()``.
"""
from __future__ import annotations

import os
from pathlib import Path

from . import console
from . import system
from .config import (
    PROJECT_ROOT,
    create_config as _create_config,
    get_config,
    save_config,
)
from .shell import run_command, which
from .tools import install_tools

# Sentinela: marca que o setup completo já rodou ao menos uma vez.
SETUP_SENTINEL = PROJECT_ROOT / ".pyopoy_setup_done"

SECLISTS_REPO = "https://github.com/danielmiessler/SecLists"
OSINT_BRAZUCA_REPO = "https://github.com/osintbrazuca/osint-brazuca-regex.git"

# Marcador para detectar SecLists já clonada por completo.
_SECLISTS_PROBE = Path("Discovery") / "Web-Content" / "api"


def _try_gitpython():
    """Retorna o módulo ``git`` (GitPython) ou ``None`` se indisponível."""
    try:
        import git  # type: ignore
        return git
    except ImportError:
        return None


# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
def create_config() -> None:
    """Cria ``config.json`` padrão se ainda não existir (delega a core.config)."""
    _create_config()


# --------------------------------------------------------------------------- #
# SecLists
# --------------------------------------------------------------------------- #
def install_seclists() -> bool:
    """Clona a SecLists (``--depth 1``) no caminho de ``config["seclists_path"]``.

    Idempotente: se já existir e estiver completa, não faz nada. Se estiver
    incompleta, re-clona.
    """
    seclists_path = Path(get_config()["seclists_path"])

    if seclists_path.exists():
        probe = seclists_path / _SECLISTS_PROBE
        if probe.is_dir() and any(probe.iterdir()):
            console.success(f"SecLists já instalada em {seclists_path}")
            return True
        console.warn("SecLists incompleta; baixando novamente...")
        import shutil
        shutil.rmtree(seclists_path, ignore_errors=True)

    console.step("Baixando SecLists (git clone --depth 1)...")
    git = _try_gitpython()
    if git is not None:
        try:
            git.Repo.clone_from(
                SECLISTS_REPO, str(seclists_path),
                multi_options=["--depth", "1"],
            )
            console.success(f"SecLists baixada em {seclists_path}")
            _set_config_path("seclists_path", seclists_path)
            return True
        except Exception as exc:  # noqa: BLE001
            console.warn(f"GitPython falhou ({exc}); tentando 'git' do sistema...")

    if not which("git"):
        console.error("git não encontrado; instale o git para baixar a SecLists.")
        return False

    res = run_command(
        ["git", "clone", "--depth", "1", SECLISTS_REPO, str(seclists_path)]
    )
    if res.ok:
        console.success(f"SecLists baixada em {seclists_path}")
        _set_config_path("seclists_path", seclists_path)
        return True
    console.error("Erro ao baixar a SecLists. Verifique sua conexão.")
    return False


# --------------------------------------------------------------------------- #
# OSINT Brazuca Regex
# --------------------------------------------------------------------------- #
def ensure_osint_brazuca() -> bool:
    """Clona/atualiza o repositório OSINT Brazuca Regex.

    Caminho vem de ``config["osint_brazuca_path"]``. Usado também pelo módulo
    ``pattern_matching``. Retorna ``True`` em sucesso.
    """
    osint_path = Path(get_config()["osint_brazuca_path"])
    git = _try_gitpython()

    # Caminho preferencial: GitPython (clone ou pull).
    if git is not None:
        try:
            if osint_path.exists():
                console.step("Atualizando OSINT Brazuca Regex...")
                repo = git.Repo(str(osint_path))
                repo.remotes.origin.pull()
            else:
                console.step("Clonando OSINT Brazuca Regex...")
                git.Repo.clone_from(OSINT_BRAZUCA_REPO, str(osint_path))
                _set_config_path("osint_brazuca_path", osint_path)
            console.success("OSINT Brazuca Regex pronto.")
            return True
        except Exception as exc:  # noqa: BLE001
            console.warn(f"GitPython falhou ({exc}); tentando 'git' do sistema...")

    # Fallback: git do sistema.
    if not which("git"):
        console.error("git não encontrado; não foi possível configurar o OSINT Brazuca.")
        return False

    if osint_path.exists():
        console.step("Atualizando OSINT Brazuca Regex...")
        res = run_command(["git", "-C", str(osint_path), "pull", "--ff-only"])
    else:
        console.step("Clonando OSINT Brazuca Regex...")
        res = run_command(
            ["git", "clone", "--depth", "1", OSINT_BRAZUCA_REPO, str(osint_path)]
        )
        if res.ok:
            _set_config_path("osint_brazuca_path", osint_path)

    if res.ok:
        console.success("OSINT Brazuca Regex pronto.")
        return True
    console.error("Erro ao configurar o OSINT Brazuca Regex.")
    return False


# --------------------------------------------------------------------------- #
# Alias
# --------------------------------------------------------------------------- #
def setup_alias() -> bool:
    """Adiciona um alias ``pyopoy`` ao rc do shell (idempotente, não-destrutivo).

    - Detecta o shell por ``$SHELL`` (zsh -> ~/.zshrc, bash -> ~/.bashrc).
    - Apenas ANEXA o alias se ainda não existir (nunca reescreve o arquivo).
    - Windows: apenas informa como invocar (não mexe em nenhum rc).
    """
    if system.is_windows():
        console.info("No Windows, execute o Pyopoy com:")
        console.hint(f"  cd {PROJECT_ROOT}")
        console.hint("  python pyopoy.py")
        console.hint(
            "Para um atalho permanente, crie uma função no seu perfil do "
            "PowerShell ($PROFILE)."
        )
        return True

    shell = os.environ.get("SHELL", "")
    if "zsh" in shell:
        rc_path = Path.home() / ".zshrc"
    elif "bash" in shell:
        rc_path = Path.home() / ".bashrc"
    else:
        # Shell desconhecido: orienta sem mexer em arquivos.
        console.info("Shell não reconhecido; adicione o alias manualmente:")
        console.hint(f"  alias pyopoy='cd {PROJECT_ROOT} && python3 pyopoy.py'")
        return True

    marker = "# Pyopoy Alias"
    alias_line = f"alias pyopoy='cd {PROJECT_ROOT} && python3 pyopoy.py'"

    try:
        existing = rc_path.read_text(encoding="utf-8") if rc_path.exists() else ""
    except OSError as exc:
        console.error(f"Não foi possível ler {rc_path}: {exc}")
        return False

    if marker in existing or alias_line in existing:
        console.success(f"Alias 'pyopoy' já configurado em {rc_path.name}.")
        return True

    block = f"\n{marker}\n{alias_line}\n"
    try:
        with rc_path.open("a", encoding="utf-8") as fh:
            fh.write(block)
    except OSError as exc:
        console.error(f"Não foi possível escrever em {rc_path}: {exc}")
        return False

    console.success(f"Alias 'pyopoy' adicionado a {rc_path.name}.")
    console.hint(f"Recarregue o shell: source {rc_path}")
    return True


# --------------------------------------------------------------------------- #
# Fluxos de setup
# --------------------------------------------------------------------------- #
def ensure_setup() -> None:
    """Bootstrap RÁPIDO chamado a cada início do app.

    Garante config.json e a pasta de resultados; apenas AVISA (sem instalar) se
    SecLists/OSINT faltarem, sugerindo a opção *Config*. Nunca instala
    ferramentas aqui.
    """
    create_config()

    cfg = get_config()
    Path(cfg["output_directory"]).mkdir(parents=True, exist_ok=True)

    seclists_path = Path(cfg["seclists_path"])
    probe = seclists_path / _SECLISTS_PROBE
    if not (probe.is_dir() and any(probe.iterdir()) if probe.exists() else False):
        console.warn(
            "SecLists ausente/incompleta. Rode a opção Config para baixá-la."
        )

    osint_path = Path(cfg["osint_brazuca_path"])
    if not osint_path.exists():
        console.warn(
            "OSINT Brazuca Regex ausente. Rode a opção Config para configurá-lo."
        )


def run_setup(force: bool = True) -> bool:
    """Setup COMPLETO (opção *Config* do menu).

    Executa: config + SecLists + OSINT + ferramentas + alias. Marca o sentinela
    ao concluir. Com ``force=False``, pula tudo se o sentinela já existir.
    """
    if not force and SETUP_SENTINEL.exists():
        console.info("Setup completo já realizado anteriormente (use Config para refazer).")
        return True

    console.section("Configurando o Pyopoy")

    create_config()
    Path(get_config()["output_directory"]).mkdir(parents=True, exist_ok=True)

    install_seclists()
    ensure_osint_brazuca()
    install_tools()
    setup_alias()

    try:
        SETUP_SENTINEL.write_text("ok\n", encoding="utf-8")
    except OSError:
        pass

    console.success("Configuração completa!")
    return True


# --------------------------------------------------------------------------- #
# Helpers internos
# --------------------------------------------------------------------------- #
def _set_config_path(key: str, value: Path) -> None:
    """Atualiza uma chave de caminho no config.json (valor como string)."""
    cfg = dict(get_config())
    cfg[key] = str(value)
    save_config(cfg)
