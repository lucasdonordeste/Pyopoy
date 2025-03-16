import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

PATTERN_LISTS = [os.path.join(SEC_LISTS_PATH, "Pattern-Matching", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Pattern-Matching"))]

def grep_patterns(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_patterns.txt")
    for wordlist in PATTERN_LISTS:
        command = f"cat {wordlist} | grep -E 'password|api|token|key' >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Padrões identificados e salvos em: {output}")

def run():
    target = input("\n📌 Digite o caminho do arquivo para análise de padrões: ")
    grep_patterns(target)
