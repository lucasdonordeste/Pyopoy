import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

WEB_SHELL_LISTS = [os.path.join(SEC_LISTS_PATH, "Web-Shells", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Web-Shells"))]

def find_web_shells(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_webshells.txt")
    for shell_list in WEB_SHELL_LISTS:
        command = f"wfuzz -w {shell_list} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Web Shells identificadas. Resultados salvos em: {output}")

def run():
    target = input("\n📌 Digite a URL alvo para identificação de Web Shells: ")
    find_web_shells(target)
