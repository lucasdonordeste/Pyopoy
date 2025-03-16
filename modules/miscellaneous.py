import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

MISC_LISTS = [os.path.join(SEC_LISTS_PATH, "Miscellaneous", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Miscellaneous"))]

def run_misc(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_miscellaneous.txt")
    for misc_list in MISC_LISTS:
        command = f"wfuzz -w {misc_list} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Testes Miscellaneous concluídos. Resultados salvos em: {output}")

def run():
    target = input("\n📌 Digite a URL ou sistema a ser testado: ")
    run_misc(target)
