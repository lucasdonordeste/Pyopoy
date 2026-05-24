"""Pattern matching (OSINT Brazuca Regex) + segredos/câmeras.

Reescrito para o contrato 2.0:
- Sem I/O de rede nem ``git pull`` no import: tudo é preguiçoso, dentro das funções.
- Multiplataforma (``pathlib`` + ``core.paths.target_dir``).
- Saída via ``core.console`` (espelhada para o dashboard web).
- Carregamento preguiçoso da config e dos padrões (cacheados após o 1º uso).
- O repositório ``osint-brazuca-regex`` é garantido só na hora da busca, com
  fallback (gitpython ou ``git clone``) caso ``core.setup`` ainda não exista.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

from core import console
from core.config import get_config
from core.paths import results_root, target_dir

OSINT_BRAZUCA_URL = "https://github.com/osintbrazuca/osint-brazuca-regex.git"
REGEX_FILENAME = "osint-brazuca-regex.json"

# Padrões adicionais que não fazem parte do OSINT Brazuca (segredos/câmeras).
ADDITIONAL_PATTERNS: dict[str, dict] = {
    "cameras": {
        "description": "Câmeras Online",
        "pattern": "|".join(
            f"({p})"
            for p in (
                r"rtsp://[a-zA-Z0-9:@.-]+",
                r"(?:https?://)?(?:[a-zA-Z0-9-]+\.)*(?:camerasdaer|daer)"
                r"\.(?:com\.br|perkons\.com)[:/][^\s<>\"']{5,500}",
            )
        ),
    },
    "secrets": {
        "description": "Segredos e Tokens",
        "pattern": "|".join(
            f"({p})"
            for p in (
                r"AKIA[0-9A-Z]{16}",                                  # AWS Keys
                r"AIza[0-9A-Za-z\-_]{35}",                            # Google API
                r"-----BEGIN [A-Z]+ PRIVATE KEY-----",               # Private Keys
                r"gh[pousr]_[A-Za-z0-9]{36}",                        # GitHub Tokens
                r"xox[baprs]-[0-9]{12}-[0-9]{12}-[0-9]{12}-[a-zA-Z0-9]{32}",  # Slack
                r"sk_live_[0-9a-zA-Z]{24}",                          # Stripe Keys
            )
        ),
    },
}

# Regex próprios (substituem/complementam o que vem do OSINT Brazuca).
_IP_PATTERN = (
    r"(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}"
    r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)"
)
_URL_PATTERN = (
    r"(?:https?:\/\/)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,}(?:\/[^\s]*)?|(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"(?:com|org|net|edu|gov|mil|biz|info|mobi|name|aero|asia|jobs|museum|br)"
    r"(?:\/[^\s]*)?"
)

# Cache dos padrões já compilados em {categoria: {"pattern", "description"}}.
_patterns_cache: dict[str, dict] | None = None


# --------------------------------------------------------------------------- #
# Repositório OSINT Brazuca (garantia preguiçosa, com fallback)
# --------------------------------------------------------------------------- #
def _osint_path() -> Path:
    """Caminho local do repositório osint-brazuca-regex."""
    return Path(get_config()["osint_brazuca_path"])

def _regex_file() -> Path:
    return _osint_path() / REGEX_FILENAME

def _clone_fallback(dest: Path) -> bool:
    """Clona o repositório sem depender de ``core.setup`` (gitpython → git)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        import git  # gitpython

        git.Repo.clone_from(OSINT_BRAZUCA_URL, str(dest), depth=1)
        return True
    except Exception:
        # Fallback final: binário git via run_command (sem shell=True).
        from core.shell import run_command, which

        if not which("git"):
            console.error("git não encontrado no PATH para clonar o OSINT Brazuca.")
            return False
        res = run_command(
            ["git", "clone", "--depth", "1", OSINT_BRAZUCA_URL, str(dest)]
        )
        return res.ok


def _ensure_osint_brazuca() -> bool:
    """Garante o repositório de regex. Tenta ``core.setup`` e cai no fallback."""
    if _regex_file().exists():
        return True

    # Caminho preferido: helper do core/setup (pode ainda não existir).
    try:
        from core.setup import ensure_osint_brazuca  # type: ignore

        ensure_osint_brazuca()
        if _regex_file().exists():
            return True
    except Exception:
        pass

    # Fallback: clona diretamente.
    console.step("Baixando regex do OSINT Brazuca...")
    if _clone_fallback(_osint_path()) and _regex_file().exists():
        console.success("Repositório OSINT Brazuca pronto!")
        return True

    console.error("Não foi possível obter os padrões do OSINT Brazuca.")
    return False


# --------------------------------------------------------------------------- #
# Carga dos padrões
# --------------------------------------------------------------------------- #
# Flags globais inline puras (ex.: "(?i)", "(?im)") — NÃO grupos "(?:...)",
# "(?P<...>", lookarounds etc. Em Python só são válidas na posição 0; quando
# aparecem no meio (ou após combinar com "|") quebram a compilação. Como a
# busca já usa IGNORECASE|MULTILINE no compile final, podemos removê-las.
_GLOBAL_FLAGS_RE = re.compile(r"\(\?[aiLmsux]+\)")


def _strip_global_flags(pattern: str) -> str:
    """Remove flags globais inline de qualquer posição do regex."""
    return _GLOBAL_FLAGS_RE.sub("", pattern)


def _build_patterns(raw: dict) -> dict[str, dict]:
    """Converte o JSON do OSINT Brazuca no formato interno de padrões."""
    patterns: dict[str, dict] = {}
    for category, entries in raw.items():
        if not isinstance(entries, list) or not entries:
            continue

        # Categorias com regex próprios (mais robustos).
        if category == "ip":
            patterns[category] = {
                "pattern": _IP_PATTERN,
                "description": entries[0].get("description", "Endereço IP"),
            }
            continue
        if category == "url":
            patterns[category] = {
                "pattern": _URL_PATTERN,
                "description": "URLs e Subdomínios",
            }
            continue

        # Categorias com 1 regex e com vários: tratamento unificado.
        regexes = [e["regex"] for e in entries if isinstance(e, dict) and e.get("regex")]
        descriptions = [
            e.get("description", "") for e in entries if isinstance(e, dict)
        ]
        if not regexes:
            continue

        if len(regexes) == 1:
            patterns[category] = {
                "pattern": _strip_global_flags(regexes[0]),
                "description": descriptions[0] or category,
            }
        else:
            # Combina TODOS os regex da categoria (corrige o branch inalcançável
            # da versão antiga, onde categorias multi-regex usavam só o 1º).
            # Usa grupos non-capturing e remove flags inline para não quebrar.
            combined = "|".join(f"(?:{_strip_global_flags(r)})" for r in regexes)
            patterns[category] = {
                "pattern": combined,
                "description": " | ".join(d for d in descriptions if d) or category,
            }

    # Garante padrão de URL mesmo que o OSINT Brazuca não traga.
    patterns.setdefault(
        "url", {"pattern": _URL_PATTERN, "description": "URLs e Subdomínios"}
    )
    return patterns


def load_patterns(reload: bool = False) -> dict[str, dict]:
    """Carrega (e cacheia) os padrões: OSINT Brazuca + adicionais.

    Faz rede só se o repositório ainda não existir localmente.
    """
    global _patterns_cache
    if _patterns_cache is not None and not reload:
        return _patterns_cache

    patterns: dict[str, dict] = {}
    if _ensure_osint_brazuca():
        try:
            raw = json.loads(_regex_file().read_text(encoding="utf-8"))
            patterns = _build_patterns(raw)
        except (json.JSONDecodeError, OSError) as exc:
            console.error(f"Erro ao ler os padrões do OSINT Brazuca: {exc}")

    # Padrões adicionais (sempre disponíveis, sem rede).
    for name, info in ADDITIONAL_PATTERNS.items():
        patterns[name] = dict(info)

    _patterns_cache = patterns
    return patterns


# --------------------------------------------------------------------------- #
# Helpers de alvo
# --------------------------------------------------------------------------- #
def _load_content(target: str) -> str | None:
    """Lê o conteúdo do alvo (URL baixada ou arquivo local)."""
    if target.startswith(("http://", "https://")):
        try:
            resp = requests.get(target, timeout=30)
            resp.raise_for_status()
            return resp.text
        except Exception as exc:
            console.error(f"Erro ao baixar conteúdo de {target}: {exc}")
            return None

    path = Path(target.strip("\"'"))
    if not path.exists():
        console.error(f"Arquivo não encontrado: {path}")
        return None
    for encoding in ("utf-8", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
        except OSError as exc:
            console.error(f"Erro ao ler arquivo {path}: {exc}")
            return None
    console.error(f"Não foi possível decodificar o arquivo {path}.")
    return None


def validate_target(target: str) -> str | None:
    """Valida o alvo (URL ou arquivo local existente)."""
    if not target:
        console.error("Alvo não pode estar vazio!")
        return None
    target = target.strip("\"'")
    if target.startswith(("http://", "https://")):
        return target
    path = Path(target)
    if not path.exists():
        console.error(f"Arquivo não encontrado: {path}")
        console.hint("Use uma URL (http://...) ou um caminho de arquivo válido.")
        return None
    return str(path)


# --------------------------------------------------------------------------- #
# Busca de padrões
# --------------------------------------------------------------------------- #
def search_patterns(target: str, output_dir=None, selected=None) -> dict:
    """Procura padrões no alvo (URL ou arquivo) e retorna os resultados.

    ``selected``: lista de categorias a buscar (None = todas).
    ``output_dir``: se definido, salva um JSON por categoria em ``patterns/``.
    """
    patterns = load_patterns()
    content = _load_content(target)
    if content is None:
        return {}

    patterns_dir: Path | None = None
    if output_dir:
        patterns_dir = Path(output_dir) / "patterns"
        patterns_dir.mkdir(parents=True, exist_ok=True)

    categories = selected if selected else list(patterns.keys())
    results: dict[str, dict] = {}

    for category in categories:
        info = patterns.get(category)
        if not info:
            continue
        try:
            regex = re.compile(info["pattern"], re.IGNORECASE | re.MULTILINE)
        except re.error as exc:
            console.warn(f"Padrão inválido em '{category}': {exc}")
            continue

        matches: set[str] = set()
        # Usa o match completo (group 0) para evitar capturar só um subgrupo.
        for m in regex.finditer(content):
            found = (m.group(0) or "").strip()
            if found:
                matches.add(found)

        if not matches:
            continue

        results[category] = {
            "description": info["description"],
            "matches": sorted(matches),
        }
        if patterns_dir is not None:
            out_file = patterns_dir / f"{category}.json"
            try:
                out_file.write_text(
                    json.dumps(results[category], indent=4, ensure_ascii=False),
                    encoding="utf-8",
                )
                console.info(f"Resultados de '{category}' salvos em {out_file}")
            except OSError as exc:
                console.error(f"Erro ao salvar '{category}': {exc}")

    if not results:
        console.warn("Nenhum padrão encontrado.")
    return results


def search_all_patterns(target: str, output_dir) -> dict:
    """Procura por todos os padrões disponíveis no alvo."""
    console.section("Busca por Todos os Padrões")
    results = search_patterns(target, output_dir)
    if results:
        console.success("Resumo dos padrões encontrados:")
        for category, data in results.items():
            console.info(f"{data['description']}: {len(data['matches'])} matches únicos")
    return results


# Categorias consideradas "sensíveis" para a busca de segredos.
_SENSITIVE_CATEGORIES = [
    "cpf", "cnpj", "rg", "cnh", "passaporte", "email", "telefone",
    "bitcoin", "pixChave", "pixChaveRandom", "boleto", "cartaoCredito",
    "renavam", "placaDetran", "cadastur", "crm", "ie",
    "verificacaoDeSenha", "secrets",
    "ip", "ipv6", "macAddress",
]


def search_secrets(target: str, output_dir) -> dict:
    """Procura por segredos e padrões sensíveis no alvo."""
    console.section("Busca por Segredos e Padrões Sensíveis")
    results = search_patterns(target, output_dir)
    if not results:
        return {}

    sensitive = {c: d for c, d in results.items() if c in _SENSITIVE_CATEGORIES}
    if not sensitive:
        console.warn("Nenhum segredo ou padrão sensível encontrado.")
        return {}

    console.success("Resumo dos padrões sensíveis encontrados:")
    for category, data in sensitive.items():
        console.info(f"{data['description']}: {len(data['matches'])} matches únicos")
        for match in data["matches"][:3]:
            console.hint(f"  - {match}")
    return sensitive


# --------------------------------------------------------------------------- #
# Entrada interativa
# --------------------------------------------------------------------------- #
# Submenu de padrões individuais: (key, label, [categorias] | None = todos).
_PATTERN_MENU = [
    ("1", "CPF", ["cpf"]),
    ("2", "CNPJ", ["cnpj"]),
    ("3", "RG", ["rg"]),
    ("4", "CNH", ["cnh"]),
    ("5", "Passaporte", ["passaporte"]),
    ("6", "Email", ["email"]),
    ("7", "Telefone", ["telefone"]),
    ("8", "Bitcoin", ["bitcoin"]),
    ("9", "Chave PIX", ["pixChave"]),
    ("10", "Boleto", ["boleto"]),
    ("11", "Renavam", ["renavam"]),
    ("12", "Placa DETRAN", ["placaDetran"]),
    ("13", "CRM", ["crm"]),
    ("14", "Inscrição Estadual", ["ie"]),
    ("15", "Tokens e Chaves de API", ["secrets"]),
    ("16", "Endereço IP", ["ip"]),
    ("17", "IPv6", ["ipv6"]),
    ("18", "MAC Address", ["macAddress"]),
    ("19", "URL", ["url"]),
    ("20", "TODOS os padrões sensíveis", None),
]


def run() -> None:
    """Entrada interativa do módulo de Pattern Matching."""
    console.section("Pattern Matching")
    console.info("Busca regex (OSINT Brazuca) por dados sensíveis, segredos e câmeras.")

    while True:
        choice = console.menu(
            "Pattern Matching",
            [
                ("1", "Procurar por segredos e padrões sensíveis"),
                ("2", "Procurar por todos os padrões"),
            ],
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break

        selected = None
        scan_type = "todos_padroes"
        if choice == "1":
            sub = console.menu(
                "Padrão Específico",
                [(k, label) for k, label, _ in _PATTERN_MENU],
                back="0",
                back_label="Cancelar",
            )
            if sub == "0":
                continue
            entry = next(e for e in _PATTERN_MENU if e[0] == sub)
            selected = entry[2]
            scan_type = entry[1].lower().replace(" ", "_")

        target = console.ask("Informe o alvo (URL ou caminho do arquivo)").strip()
        target = validate_target(target)
        if not target:
            continue

        folder = console.ask("Nome da pasta para salvar (dentro de results)").strip()
        if not folder:
            console.error("Nome da pasta não informado!")
            continue

        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = results_root() / folder / f"{scan_type}_{timestamp}"
        output_dir.mkdir(parents=True, exist_ok=True)
        console.info(f"Resultados serão salvos em: {output_dir}")

        if choice == "2":
            search_all_patterns(target, output_dir)
        elif selected is None:
            search_secrets(target, output_dir)
        else:
            results = search_patterns(target, output_dir, selected)
            filtered = {c: d for c, d in results.items() if c in selected}
            if filtered:
                console.success("Resultados da busca:")
                for category, data in filtered.items():
                    console.info(
                        f"{data['description']}: {len(data['matches'])} matches únicos"
                    )
                    for match in data["matches"][:3]:
                        console.hint(f"  - {match}")
            else:
                console.warn("Nenhum resultado encontrado.")

        if not console.confirm("Deseja fazer outra busca?", default=False):
            break

    console.info("Retornando ao menu principal...")
