import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

USERNAME_LISTS = [os.path.join(SEC_LISTS_PATH, "Usernames", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Usernames"))]

def check_usernames(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_usernames.txt")
    for wordlist in USERNAME_LISTS:
        command = f"wfuzz -w {wordlist} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Usernames salvos em: {output}")

def run():
    target = input("\n📌 Digite o domínio ou sistema alvo para enumeração de usernames: ")
    check_usernames(target)
