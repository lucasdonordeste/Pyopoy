"""Sumarização de resultados de scans em um summary.txt legível."""
from __future__ import annotations

from pathlib import Path

MODULE_CONFIGS = {
    "fuzzing": {
        "interesting_patterns": ["admin", "config", "api", "dev", "test", "backup", "secret"],
        "success_indicators": ["200", "301", "302", "401", "403"],
        "section_title": "ENDPOINTS",
    },
    "bruteforce": {
        "interesting_patterns": ["success", "valid", "found", "match", "cracked"],
        "success_indicators": ["success", "valid", "found"],
        "section_title": "CREDENCIAIS",
    },
    "patterns": {
        "interesting_patterns": ["api_key", "secret", "password", "token", "credential"],
        "success_indicators": ["found", "match"],
        "section_title": "PADRÕES",
    },
    "web_shells": {
        "interesting_patterns": [".php", ".asp", ".jsp", ".cgi", ".pl"],
        "success_indicators": ["200", "403"],
        "section_title": "WEB SHELLS",
    },
    "ai_testing": {
        "interesting_patterns": ["injection", "bypass", "extract", "leak"],
        "success_indicators": ["200", "success"],
        "section_title": "VULNERABILIDADES IA",
    },
    "misc": {
        "interesting_patterns": [".bak", ".old", ".conf", ".log", ".env"],
        "success_indicators": ["200", "403"],
        "section_title": "ARQUIVOS",
    },
}

STATUS_TEXT = {
    "200": "✅ OK", "301": "➡️ Moved Permanently", "302": "➡️ Found",
    "401": "🔒 Unauthorized", "403": "⛔ Forbidden", "404": "❌ Not Found",
    "500": "💥 Server Error",
}


def process_results(results_file, output_dir, module_type: str = "generic") -> Path | None:
    """Lê ``results_file`` e grava um summary.txt em ``output_dir``."""
    results_file = Path(results_file)
    if not results_file.exists() or results_file.stat().st_size == 0:
        return None

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_file = output_dir / "summary.txt"

    config = MODULE_CONFIGS.get(module_type, {
        "interesting_patterns": ["admin", "config", "api", "secret"],
        "success_indicators": ["200", "success", "found"],
        "section_title": "RESULTADOS",
    })

    findings = {"total": 0, "success": 0, "interesting": [], "status_codes": {}}

    lines = results_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    findings["total"] = len(lines)

    for raw in lines:
        line = raw.strip().lower()
        for indicator in config["success_indicators"]:
            if indicator in line:
                findings["success"] += 1
                if indicator.isdigit():
                    findings["status_codes"][indicator] = (
                        findings["status_codes"].get(indicator, 0) + 1
                    )
                break
        if any(p in line for p in config["interesting_patterns"]):
            findings["interesting"].append(line)

    with summary_file.open("w", encoding="utf-8") as f:
        f.write(f"🔍 RESUMO DOS {config['section_title']}\n")
        f.write("=" * 50 + "\n\n")

        if findings["status_codes"]:
            f.write("📊 DISTRIBUIÇÃO DE STATUS CODES\n" + "-" * 30 + "\n")
            for code, count in findings["status_codes"].items():
                f.write(f"  {code} {STATUS_TEXT.get(code, '')}: {count} encontrados\n")
            f.write("\n")

        if findings["interesting"]:
            f.write(f"🎯 {config['section_title']} INTERESSANTES\n" + "-" * 30 + "\n")
            for finding in findings["interesting"]:
                f.write(f"  • {finding}\n")
            f.write("\n")

        f.write("📈 ESTATÍSTICAS GERAIS\n" + "-" * 30 + "\n")
        f.write(f"  • Total de testes realizados: {findings['total']}\n")
        f.write(f"  • Resultados positivos: {findings['success']}\n")
        if findings["total"]:
            rate = findings["success"] / findings["total"] * 100
            f.write(f"  • Taxa de sucesso: {rate:.2f}%\n")

    return summary_file
