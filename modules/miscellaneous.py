"""Verificações diversas: SSL/TLS, cabeçalhos HTTP, DNS e WHOIS.

Reescrito para o contrato 2.0:
- Multiplataforma: usa bibliotecas Python em vez de binários Unix-only
  (``requests`` em vez de ``curl``, ``dnspython`` em vez de ``dig``,
  ``python-whois`` em vez de ``whois``, ``ssl``/``socket`` para checar o
  certificado quando ``testssl.sh`` não estiver disponível).
- Sem ``shell=True``; ``datetime`` no lugar de chamar ``date``.
- Saída via ``core.console`` (espelhada para o dashboard web).
- Imports leves; nada de I/O no import.
"""
from __future__ import annotations

import socket
import ssl
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from core import console
from core.shell import run_command, which


def _host_of(target: str) -> str:
    """Extrai o host puro (sem esquema/porta) de uma URL ou domínio."""
    t = (target or "").strip().strip("\"'")
    if t.startswith(("http://", "https://")):
        netloc = urlparse(t).netloc
        return netloc.split("@")[-1].split(":")[0] or t
    return t.split("/")[0].split(":")[0]


def _url_of(target: str) -> str:
    """Garante uma URL https:// a partir do alvo informado."""
    t = (target or "").strip().strip("\"'")
    if t.startswith(("http://", "https://")):
        return t
    return f"https://{_host_of(t)}"


# --------------------------------------------------------------------------- #
# SSL / TLS
# --------------------------------------------------------------------------- #
def _basic_ssl_check(host: str, output: Path) -> bool:
    """Checagem básica de certificado via ``ssl``+``socket`` (multiplataforma)."""
    context = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                tls_version = ssock.version()
                cipher = ssock.cipher()
    except (socket.gaierror, socket.timeout, ssl.SSLError, OSError) as exc:
        console.error(f"Falha ao conectar via TLS em {host}:443 -> {exc}")
        return False

    def _join(parts) -> str:
        return ", ".join(f"{k}={v}" for rdn in parts for (k, v) in rdn)

    subject = _join(cert.get("subject", ()))
    issuer = _join(cert.get("issuer", ()))
    not_before = cert.get("notBefore", "?")
    not_after = cert.get("notAfter", "?")

    days_left = "?"
    try:
        expiry = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
        days_left = (expiry - datetime.utcnow()).days
    except (ValueError, TypeError):
        pass

    lines = [
        "🔍 ANÁLISE BÁSICA DE SSL/TLS",
        "=" * 50,
        "",
        f"Host: {host}",
        f"Data da análise: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
        f"Versão TLS negociada: {tls_version}",
        f"Cifra: {cipher[0] if cipher else '?'}",
        f"Emissor: {issuer}",
        f"Sujeito: {subject}",
        f"Válido a partir de: {not_before}",
        f"Válido até: {not_after}",
        f"Dias restantes: {days_left}",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    console.info(f"Versão TLS: {tls_version}")
    console.info(f"Emissor: {issuer}")
    if isinstance(days_left, int):
        if days_left < 0:
            console.error("Certificado EXPIRADO!")
        elif days_left < 30:
            console.warn(f"Certificado expira em {days_left} dias.")
        else:
            console.success(f"Certificado válido por mais {days_left} dias.")
    return True


def check_ssl_security(target: str, domain_path) -> bool:
    """Verifica SSL/TLS via testssl.sh (se houver) ou checagem básica em Python."""
    console.section("Segurança SSL/TLS")
    ssl_dir = Path(domain_path) / "ssl"
    ssl_dir.mkdir(parents=True, exist_ok=True)
    output = ssl_dir / "ssl_results.txt"
    host = _host_of(target)

    if which("testssl.sh"):
        console.step("Executando testssl.sh...")
        res = run_command(
            ["testssl.sh", "--quiet", "--color", "0", host], output_file=output
        )
        if output.exists() and output.stat().st_size > 0:
            console.success("Análise SSL/TLS concluída!")
            return True
        if res.ok:
            return True
        console.warn("testssl.sh não gerou resultados; caindo na checagem básica.")

    console.step("Verificando certificado (ssl/socket)...")
    ok = _basic_ssl_check(host, output)
    if ok:
        console.success("Análise SSL/TLS concluída!")
    return ok


# --------------------------------------------------------------------------- #
# Cabeçalhos HTTP
# --------------------------------------------------------------------------- #
_SECURITY_HEADERS = {
    "Strict-Transport-Security": "HSTS",
    "Content-Security-Policy": "CSP",
    "X-Frame-Options": "Clickjacking Protection",
    "X-Content-Type-Options": "MIME Sniffing Protection",
    "X-XSS-Protection": "XSS Protection",
    "Referrer-Policy": "Referrer Policy",
    "Feature-Policy": "Feature Policy",
    "Access-Control-Allow-Origin": "CORS",
}


def check_headers_security(target: str, domain_path) -> bool:
    """Analisa os cabeçalhos HTTP de segurança usando ``requests``."""
    import requests

    console.section("Cabeçalhos de Segurança")
    headers_dir = Path(domain_path) / "headers"
    headers_dir.mkdir(parents=True, exist_ok=True)
    output = headers_dir / "headers_results.txt"
    url = _url_of(target)

    console.step(f"Analisando cabeçalhos HTTP de {url}...")
    try:
        resp = requests.head(url, timeout=15, allow_redirects=True)
        # Alguns servidores não respondem a HEAD; tenta GET como fallback.
        if resp.status_code >= 400:
            resp = requests.get(url, timeout=15, allow_redirects=True)
    except requests.RequestException as exc:
        console.error(f"Erro ao obter cabeçalhos: {exc}")
        return False

    headers = {k.lower(): v for k, v in resp.headers.items()}
    found, missing = [], []
    for header, description in _SECURITY_HEADERS.items():
        if header.lower() in headers:
            found.append(f"✅ {header} ({description})")
        else:
            missing.append(f"❌ {header} ({description})")

    lines = [
        f"Status: {resp.status_code}",
        f"URL final: {resp.url}",
        "",
        "=== CABEÇALHOS BRUTOS ===",
    ]
    lines += [f"{k}: {v}" for k, v in resp.headers.items()]
    lines += ["", "=== ANÁLISE DE CABEÇALHOS DE SEGURANÇA ===", "", "Presentes:"]
    lines += found or ["(nenhum)"]
    lines += ["", "Ausentes:"]
    lines += missing or ["(nenhum)"]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    console.success(f"Cabeçalhos de segurança encontrados: {len(found)}")
    console.warn(f"Cabeçalhos de segurança ausentes: {len(missing)}")
    return True


# --------------------------------------------------------------------------- #
# DNS
# --------------------------------------------------------------------------- #
def check_dns_security(target: str, domain_path) -> bool:
    """Consulta registros DNS (e DNSSEC) usando ``dnspython``."""
    import dns.resolver

    console.section("Segurança DNS")
    dns_dir = Path(domain_path) / "dns"
    dns_dir.mkdir(parents=True, exist_ok=True)
    output = dns_dir / "dns_results.txt"
    host = _host_of(target)

    resolver = dns.resolver.Resolver()
    resolver.timeout = 5
    resolver.lifetime = 10

    record_types = ["A", "AAAA", "MX", "NS", "TXT", "SOA", "DNSKEY", "DS"]
    sections: list[str] = []

    for rtype in record_types:
        console.step(f"Consultando registro {rtype}...")
        try:
            answers = resolver.resolve(host, rtype)
            values = [a.to_text() for a in answers]
            if values:
                sections.append(f"=== Registro {rtype} ===\n" + "\n".join(values))
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN,
                dns.resolver.NoNameservers):
            continue
        except dns.exception.DNSException as exc:
            console.warn(f"Falha ao consultar {rtype}: {exc}")
            continue

    has_dnssec = any(s.startswith("=== Registro DNSKEY") or
                     s.startswith("=== Registro DS") for s in sections)

    lines = [
        "🔍 ANÁLISE DE SEGURANÇA DNS",
        "=" * 50,
        "",
        f"Domínio: {host}",
        f"Data: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
    ]
    lines += sections if sections else ["(nenhum registro encontrado)"]
    lines += [
        "",
        "=== DNSSEC ===",
        "Habilitado (DNSKEY/DS presentes)." if has_dnssec
        else "Não detectado (sem registros DNSKEY/DS).",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if not sections:
        console.warn("Nenhum registro DNS encontrado.")
        return False
    console.success("Análise DNS concluída!")
    if has_dnssec:
        console.success("DNSSEC habilitado.")
    else:
        console.warn("DNSSEC não detectado.")
    return True


# --------------------------------------------------------------------------- #
# WHOIS
# --------------------------------------------------------------------------- #
def check_whois_info(target: str, domain_path) -> bool:
    """Coleta informações WHOIS usando ``python-whois``."""
    import whois

    console.section("Informações WHOIS")
    whois_dir = Path(domain_path) / "whois"
    whois_dir.mkdir(parents=True, exist_ok=True)
    output = whois_dir / "whois_results.txt"
    host = _host_of(target)

    console.step(f"Consultando WHOIS de {host}...")
    try:
        data = whois.whois(host)
    except Exception as exc:
        console.error(f"Erro ao obter informações WHOIS: {exc}")
        return False

    if not data or (not getattr(data, "text", None) and not dict(data)):
        console.warn("Nenhuma informação WHOIS encontrada.")
        return False

    lines = [
        "🔍 INFORMAÇÕES WHOIS",
        "=" * 50,
        "",
        f"Domínio: {host}",
        f"Data: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
    ]
    for key, value in dict(data).items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value)
        lines.append(f"{key}: {value}")

    # Anexa o texto bruto quando disponível (mais completo).
    raw = getattr(data, "text", None)
    if raw:
        lines += ["", "=== WHOIS BRUTO ===", raw.strip()]

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    console.success("Informações WHOIS coletadas!")
    return True


# --------------------------------------------------------------------------- #
# Entrada interativa
# --------------------------------------------------------------------------- #
_CHECKS = [
    ("1", "Segurança SSL/TLS", "ssl", check_ssl_security),
    ("2", "Cabeçalhos de Segurança", "headers", check_headers_security),
    ("3", "Segurança DNS", "dns", check_dns_security),
    ("4", "Informações WHOIS", "whois", check_whois_info),
]


def run() -> None:
    """Entrada interativa do módulo de Verificações Diversas."""
    from core.paths import target_dir

    console.section("Verificações Diversas")
    console.info("SSL/TLS, cabeçalhos HTTP de segurança, DNS/DNSSEC e WHOIS.")

    target = console.ask("Digite o domínio alvo").strip()
    if not target:
        console.error("Alvo não pode estar vazio!")
        return

    domain_path = target_dir(target)
    performed: list[str] = []

    while True:
        choice = console.menu(
            "Verificações Disponíveis",
            [(k, label) for k, label, _, _ in _CHECKS],
            back="0",
            back_label="Voltar ao menu principal",
        )
        if choice == "0":
            break
        _, _, slug, fn = next(c for c in _CHECKS if c[0] == choice)
        if fn(target, domain_path):
            performed.append(slug)
        if not console.confirm("Deseja realizar outra verificação?", default=False):
            break

    if performed:
        console.section("Resumo das Verificações")
        console.info(f"Diretório base: {domain_path}")
        for slug in performed:
            result_file = Path(domain_path) / slug / f"{slug}_results.txt"
            if result_file.exists():
                console.info(f"{slug.upper()}: {result_file}")
        console.hint("Revise os resultados manualmente e aplique as recomendações.")
    else:
        console.warn("Nenhuma verificação foi realizada.")

    console.info("Retornando ao menu principal...")
