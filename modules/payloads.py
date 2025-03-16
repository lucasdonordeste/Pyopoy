import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

PAYLOAD_LISTS = [os.path.join(SEC_LISTS_PATH, "Payloads", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Payloads"))]

def test_payloads(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_payloads.txt")
    for payload in PAYLOAD_LISTS:
        command = f"wfuzz -w {payload} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Teste de payloads concluído. Resultados salvos em: {output}")

def run():
    target = input("\n📌 Digite a URL alvo para testes de payloads: ")
    test_payloads(target)
