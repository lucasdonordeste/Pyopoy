"""Quebra de senhas: bruteforce de serviços (Hydra) e quebra de hashes.

Refatorado para o núcleo do Pyopoy (``core.*``):
- Sem ``shell=True``; comandos externos via :func:`core.shell.run_command`.
- Caminhos via :mod:`core.paths` e wordlists do SecLists via :mod:`core.config`
  (carga preguiçosa — nada de I/O em tempo de import).
- Checagem de porta com ``socket`` puro (multiplataforma, sem ``nc``).
- A quebra de hash por força bruta foi reescrita: o caminho principal é a
  quebra por WORDLIST; o brute force incremental é opcional, limitado e avisado.
"""
from __future__ import annotations

import hashlib
import re
import socket
from pathlib import Path

from core import console
from core.config import get_config
from core.paths import target_dir
from core.shell import run_command, which


# --------------------------------------------------------------------------- #
# Helpers de configuração (preguiçosos)
# --------------------------------------------------------------------------- #
def _seclists() -> Path:
    """Raiz do SecLists conforme a config."""
    return Path(get_config()["seclists_path"])


def _existing(*candidates: Path) -> list[Path]:
    """Filtra apenas os caminhos que existem e não estão vazios."""
    out: list[Path] = []
    for c in candidates:
        try:
            if c.exists() and c.stat().st_size > 0:
                out.append(c)
        except OSError:
            continue
    return out


# --------------------------------------------------------------------------- #
# Bruteforce de serviços via Hydra
# --------------------------------------------------------------------------- #
SERVICE_PORTS = {"ssh": 22, "ftp": 21, "mysql": 3306}

DEFAULT_USERS = {
    "mysql": [
        "root", "admin", "mysql", "test", "user", "web", "dev", "administrator",
        "dba", "sys", "system", "db", "database", "master", "backup", "oracle",
        "postgres", "mariadb", "sa", "sqladmin",
    ],
    "ssh": ["root", "admin", "user", "ubuntu", "vagrant", "test"],
    "ftp": ["anonymous", "admin", "ftp", "user", "test", "www-data"],
}


def _service_wordlists(service: str) -> list[Path]:
    """Wordlists de senhas (existentes) para o serviço, na ordem de uso."""
    sl = _seclists()
    candidates = {
        "mysql": [
            sl / "Passwords" / "Default-Credentials" / "mysql-betterdefaultpasslist.txt",
            sl / "Passwords" / "Default-Credentials" / "default-passwords.txt",
            sl / "Passwords" / "Common-Credentials" / "best-1000-passwords.txt",
        ],
        "ssh": [
            sl / "Passwords" / "Common-Credentials" / "top-passwords-shortlist.txt",
            sl / "Passwords" / "Common-Credentials" / "best-1000-passwords.txt",
        ],
        "ftp": [
            sl / "Passwords" / "Default-Credentials" / "ftp-betterdefaultpasslist.txt",
            sl / "Passwords" / "Common-Credentials" / "best-1000-passwords.txt",
        ],
    }
    return _existing(*candidates.get(service, []))


def _port_open(host: str, port: int, timeout: float = 5.0) -> bool:
    """Verifica se a porta TCP aceita conexão (socket puro, multiplataforma)."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def _build_users_file(service: str, out_dir: Path) -> Path:
    """Monta a lista de usuários (defaults + SecLists quando MySQL)."""
    users: list[str] = []
    if service == "mysql":
        sql_list = _seclists() / "Usernames" / "mssql-usernames-nansh0u-guardicore.txt"
        if sql_list.exists():
            console.step("Adicionando usuários da lista nansh0u-guardicore...")
            for line in sql_list.read_text(encoding="utf-8", errors="ignore").splitlines():
                u = line.strip()
                if u:
                    users.append(u)
    users.extend(DEFAULT_USERS.get(service, ["admin"]))

    users_file = out_dir / "users.txt"
    # Remove duplicatas preservando ordem.
    seen: set[str] = set()
    unique = [u for u in users if not (u in seen or seen.add(u))]
    users_file.write_text("\n".join(unique) + "\n", encoding="utf-8")
    return users_file


def _hydra_credentials_found(result_lines: list[str]) -> list[str]:
    """Extrai linhas com credenciais válidas da saída do Hydra."""
    found = []
    for line in result_lines:
        low = line.lower()
        if "login:" in low and "password:" in low and "valid password" not in low:
            found.append(line.strip())
    return found


def hydra_attack(target: str, service: str, domain_path) -> bool:
    """Bruteforce de credenciais via Hydra (service: ssh|ftp|mysql).

    Usa wordlists do SecLists e o binário ``hydra`` através de ``run_command``.
    Retorna True se ao menos uma credencial válida for encontrada.
    """
    service = (service or "").lower().strip()
    if service not in SERVICE_PORTS:
        console.error(f"Serviço '{service}' não suportado (use ssh|ftp|mysql).")
        return False

    if not which("hydra"):
        console.error("Hydra não encontrado no PATH. Instale o 'hydra' para o bruteforce de serviços.")
        return False

    out_dir = Path(domain_path) / "bruteforce" / "passwords"
    out_dir.mkdir(parents=True, exist_ok=True)
    output_file = out_dir / f"hydra_{service}_results.txt"

    host = target.split("//")[-1].split("/")[0].split(":")[0]
    port = SERVICE_PORTS[service]

    console.step(f"Verificando se {service.upper()} está acessível em {host}:{port}...")
    if not _port_open(host, port):
        console.error(f"Serviço {service.upper()} inacessível na porta {port}.")
        return False
    console.success(f"Porta {port} aberta.")

    wordlists = _service_wordlists(service)
    if not wordlists:
        console.error(
            f"Nenhuma wordlist de senhas encontrada para {service} em {_seclists()}."
        )
        return False

    users_file = _build_users_file(service, out_dir)
    console.info(f"Lista de usuários preparada: {users_file.name}")

    found_any = False
    all_credentials: list[str] = []

    for i, wordlist in enumerate(wordlists, 1):
        console.step(f"Testando wordlist ({i}/{len(wordlists)}): {wordlist.name}")
        result = run_command(
            [
                "hydra",
                "-L", str(users_file),
                "-P", str(wordlist),
                "-t", "4",
                "-f",  # para na primeira credencial válida por alvo
                host,
                service,
            ],
            timeout=1800,
        )
        creds = _hydra_credentials_found(result.lines)
        if creds:
            found_any = True
            all_credentials.extend(creds)
            console.success("Credenciais encontradas com esta wordlist!")
        else:
            console.warn("Nenhuma credencial válida com esta wordlist.")

    if found_any:
        output_file.write_text("\n".join(all_credentials) + "\n", encoding="utf-8")
        console.success(f"Credenciais salvas em: {output_file}")
    else:
        console.warn("Nenhuma credencial encontrada após todas as tentativas.")

    return found_any


# --------------------------------------------------------------------------- #
# Detecção e quebra de hashes
# --------------------------------------------------------------------------- #
HASH_PATTERNS = {
    "bcrypt": re.compile(r"^\$2[ayb]\$.{56}$"),
    "PHPass": re.compile(r"^\$P\$[./A-Za-z0-9]{31}$"),
    "MD5": re.compile(r"^[a-fA-F0-9]{32}$"),
    "SHA1": re.compile(r"^[a-fA-F0-9]{40}$"),
    "SHA256": re.compile(r"^[a-fA-F0-9]{64}$"),
    "SHA512": re.compile(r"^[a-fA-F0-9]{128}$"),
    "MySQL": re.compile(r"^[a-fA-F0-9]{16}$"),
}

# Tipos que sabemos calcular em Python puro (para quebra por wordlist/bruteforce).
_PURE_HASHERS = {
    "MD5": lambda p: hashlib.md5(p).hexdigest(),
    "SHA1": lambda p: hashlib.sha1(p).hexdigest(),
    "SHA256": lambda p: hashlib.sha256(p).hexdigest(),
    "SHA512": lambda p: hashlib.sha512(p).hexdigest(),
    "MySQL": lambda p: hashlib.sha1(hashlib.sha1(p).digest()).hexdigest(),
}


def detect_hash_type(hash_string: str) -> str:
    """Detecta o tipo do hash pelo formato. Retorna 'raw' se desconhecido."""
    h = (hash_string or "").strip()
    # bcrypt/PHPass primeiro (têm prefixo distintivo); depois os hex por tamanho.
    for name, pattern in HASH_PATTERNS.items():
        if pattern.match(h):
            return name
    return "raw"


def _calc_hash(password: str, hash_type: str) -> str | None:
    """Calcula o hash de ``password`` para um tipo suportado em Python."""
    hasher = _PURE_HASHERS.get(hash_type)
    if hasher is None:
        return None
    return hasher(password.encode("utf-8", errors="ignore"))


def _common_wordlists() -> list[Path]:
    """Wordlists de senhas comuns do SecLists (existentes), por prioridade."""
    sl = _seclists()
    return _existing(
        sl / "Passwords" / "Common-Credentials" / "10-million-password-list-top-1000.txt",
        sl / "Passwords" / "Common-Credentials" / "top-passwords-shortlist.txt",
        sl / "Passwords" / "Common-Credentials" / "best-1000-passwords.txt",
        sl / "Passwords" / "Common-Credentials" / "10k-most-common.txt",
        sl / "Passwords" / "Common-Credentials" / "common-passwords-win.txt",
        sl / "Passwords" / "Common-Credentials" / "100k-most-used-passwords-NCSC.txt",
    )


def try_common_passwords(hash_input: str, hash_type: str) -> tuple[bool, str | None]:
    """Tenta quebrar o hash testando senhas de wordlists comuns do SecLists."""
    if hash_type not in _PURE_HASHERS:
        console.warn(f"Tipo de hash '{hash_type}' não suporta quebra por wordlist em Python.")
        return False, None

    wordlists = _common_wordlists()
    if not wordlists:
        console.error(f"Nenhuma wordlist de senhas comuns encontrada em {_seclists()}.")
        return False, None

    target = hash_input.strip().lower()
    console.step(f"Tentando quebrar hash {hash_type} por wordlist...")

    tested = 0
    for wordlist in wordlists:
        console.info(f"Wordlist: {wordlist.name}")
        try:
            with wordlist.open("r", encoding="utf-8", errors="ignore") as f:
                for raw in f:
                    candidate = raw.strip()
                    if not candidate:
                        continue
                    tested += 1
                    if tested % 50000 == 0:
                        console.hint(f"  ... {tested} senhas testadas")
                    if _calc_hash(candidate, hash_type) == target:
                        console.success(f"Hash quebrado! Senha: {candidate}")
                        return True, candidate
        except OSError as exc:
            console.warn(f"Erro ao ler {wordlist.name}: {exc}")
            continue

    console.warn(f"Senha não encontrada após {tested} tentativas por wordlist.")
    return False, None


def _john_attack(hash_input: str, hash_type: str) -> tuple[bool, str | None]:
    """Fallback opcional ao John the Ripper se instalado."""
    if not which("john"):
        return False, None

    console.step("Tentando com John the Ripper...")
    tmp_dir = Path(get_config()["output_directory"]) / "temp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hash_file = tmp_dir / "hash_to_crack.txt"
    hash_file.write_text(hash_input.strip() + "\n", encoding="utf-8")

    fmt = {"MD5": "raw-md5", "SHA1": "raw-sha1", "SHA256": "raw-sha256",
           "SHA512": "raw-sha512"}.get(hash_type)

    crack_args = ["john", str(hash_file)]
    if fmt:
        crack_args.insert(1, f"--format={fmt}")
    run_command(crack_args, timeout=600)

    result = run_command(["john", "--show", str(hash_file)], echo=False)
    for line in result.lines:
        # Formato típico: "?:senha" ou "hash:senha"
        if ":" in line and "password hash" not in line.lower():
            password = line.split(":", 1)[1].strip()
            if password:
                console.success(f"John quebrou o hash! Senha: {password}")
                return True, password
    return False, None


def brute_force_hash(
    hash_input: str, hash_type: str, *, max_len: int = 4, timeout: int = 60
) -> tuple[bool, str | None]:
    """Força bruta incremental — APENAS para hashes muito curtos.

    Brute force puro é inviável além de poucos caracteres, então isto é limitado
    a ``max_len`` (teto rígido de 4) com aviso claro e ``timeout`` em segundos.
    Single-thread, sem vazamento de threads. Caminho principal é a wordlist.
    """
    import string
    import time
    from itertools import product

    if hash_type not in _PURE_HASHERS:
        return False, None

    max_len = min(max(1, max_len), 4)  # teto rígido: brute force só é viável até ~4 chars
    chars = string.ascii_lowercase + string.digits
    target = hash_input.strip().lower()

    console.warn(
        f"Força bruta incremental até {max_len} caracteres "
        f"({len(chars)} símbolos, timeout {timeout}s). "
        "Acima disso é inviável — prefira a quebra por wordlist."
    )

    start = time.time()
    for length in range(1, max_len + 1):
        console.step(f"Testando combinações de {length} caractere(s)...")
        for combo in product(chars, repeat=length):
            if time.time() - start > timeout:
                console.warn(f"Timeout de {timeout}s atingido — interrompendo brute force.")
                return False, None
            candidate = "".join(combo)
            if _calc_hash(candidate, hash_type) == target:
                console.success(f"Hash quebrado por brute force! Senha: {candidate}")
                return True, candidate

    console.warn("Brute force esgotado sem sucesso.")
    return False, None


def crack_hash(hash_input: str) -> tuple[bool, str | None]:
    """Quebra um hash por wordlist (consumida por web/MCP).

    Detecta o tipo, tenta wordlists comuns do SecLists e, se disponível, faz
    fallback ao John the Ripper. Retorna ``(sucesso, senha_ou_None)``.
    """
    hash_input = (hash_input or "").strip()
    if not hash_input:
        console.error("Hash vazio.")
        return False, None

    hash_type = detect_hash_type(hash_input)
    console.info(f"Tipo de hash detectado: {hash_type}")

    if hash_type in _PURE_HASHERS:
        found, password = try_common_passwords(hash_input, hash_type)
        if found:
            return True, password

    # Fallback: John the Ripper (cobre tipos não suportados em Python puro também).
    found, password = _john_attack(hash_input, hash_type)
    if found:
        return True, password

    if hash_type == "raw":
        console.warn("Formato de hash não reconhecido e nenhum cracker conseguiu quebrá-lo.")
    else:
        console.warn("Não foi possível quebrar o hash com as wordlists disponíveis.")
    return False, None


# --------------------------------------------------------------------------- #
# Entrada interativa
# --------------------------------------------------------------------------- #
def _run_hash_cracking() -> None:
    """Fluxo interativo de quebra de hash."""
    console.section("Quebra de Hashes")
    console.hint(
        "Detecta o tipo automaticamente (MD5, SHA1/256/512, MySQL, bcrypt, PHPass).\n"
        "Exemplo de MD5: 5f4dcc3b5aa765d61d8327deb882cf99"
    )

    source = console.menu(
        "Como fornecer o hash?",
        [("1", "Digitar o hash"), ("2", "Ler de um arquivo (1º hash)")],
    )
    if source == "0":
        return

    if source == "1":
        hash_input = console.ask("Digite o hash").strip()
    else:
        path = console.ask("Caminho do arquivo com hashes").strip()
        p = Path(path)
        if not p.exists():
            console.error("Arquivo não encontrado.")
            return
        first = next(
            (ln.strip() for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines()
             if ln.strip()),
            "",
        )
        hash_input = first

    if not hash_input:
        console.error("Hash não pode estar vazio.")
        return

    found, password = crack_hash(hash_input)

    hash_type = detect_hash_type(hash_input)
    if not found and hash_type in _PURE_HASHERS and console.confirm(
        "Tentar força bruta incremental (curta e limitada)?", default=False
    ):
        found, password = brute_force_hash(hash_input, hash_type)

    if found:
        console.success(f"Senha recuperada: {password}")
    else:
        console.warn("Não foi possível quebrar o hash.")


def _run_service_bruteforce(service: str) -> None:
    """Fluxo interativo de bruteforce de serviço."""
    console.hint(
        f"Informe o host ou IP do alvo {service.upper()} "
        f"(porta padrão {SERVICE_PORTS[service]})."
    )
    target = console.ask("Alvo").strip()
    if not target:
        console.error("Alvo não pode estar vazio.")
        return
    domain_path = target_dir(target)
    hydra_attack(target, service, domain_path)


def run() -> None:
    """Menu interativo do módulo de senhas."""
    console.section("Bruteforce de Senhas")
    console.hint(
        "Ataques de força bruta em serviços (Hydra) e quebra de hashes por wordlist."
    )

    choice = console.menu(
        "Serviços Disponíveis",
        [
            ("1", "SSH (porta 22)"),
            ("2", "FTP (porta 21)"),
            ("3", "MySQL (porta 3306)"),
            ("4", "Quebra de Hashes (wordlist / John)"),
        ],
    )

    if choice == "0":
        return
    if choice == "4":
        _run_hash_cracking()
        return

    service = {"1": "ssh", "2": "ftp", "3": "mysql"}[choice]
    _run_service_bruteforce(service)
