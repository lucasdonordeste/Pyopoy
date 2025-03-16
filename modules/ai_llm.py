import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

AI_TEST_LISTS = [os.path.join(SEC_LISTS_PATH, "Ai/LLM_Testing", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Ai/LLM_Testing"))]

def test_ai_models(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_ai_vulns.txt")
    for ai_list in AI_TEST_LISTS:
        command = f"wfuzz -w {ai_list} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Testes de IA concluídos. Resultados salvos em: {output}")

def run():
    target = input("\n📌 Digite a URL do modelo de IA a ser testado: ")
    test_ai_models(target)
