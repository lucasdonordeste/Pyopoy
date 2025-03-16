import json
import os

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

OUTPUT_DIR = config["output_directory"]

def generate_report(target):
    report_path = os.path.join(OUTPUT_DIR, f"{target}_relatorio.txt")
    
    with open(report_path, "w") as report:
        report.write(f"🔍 Relatório de Testes - {target}\n")
        report.write("=" * 50 + "\n\n")

        for file in os.listdir(OUTPUT_DIR):
            if file.startswith(target):
                with open(os.path.join(OUTPUT_DIR, file), "r") as f:
                    report.write(f"📂 {file}\n")
                    report.write("-" * 50 + "\n")
                    report.write(f.read() + "\n\n")

    print(f"\n✅ Relatório final gerado: {report_path}")

def run():
    target = input("\n📌 Digite o alvo para gerar o relatório: ")
    generate_report(target)
