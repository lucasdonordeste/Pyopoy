import os
import subprocess
import json

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

FUZZING_LISTS = [os.path.join(SEC_LISTS_PATH, "Fuzzing", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Fuzzing"))]

def wfuzz_attack(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_wfuzz.txt")
    for wordlist in FUZZING_LISTS:
        command = f"wfuzz -w {wordlist} --hc 404 -u {target}/FUZZ >> {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Fuzzing concluído. Resultados salvos em: {output}")

def gobuster_attack(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_gobuster.txt")
    for wordlist in FUZZING_LISTS:
        command = f"gobuster dir -u {target} -w {wordlist} -o {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Fuzzing concluído. Resultados salvos em: {output}")

def ffuf_attack(target):
    output = os.path.join(OUTPUT_DIR, f"{target}_ffuf.txt")
    for wordlist in FUZZING_LISTS:
        command = f"ffuf -u {target}/FUZZ -w {wordlist} -o {output}"
        subprocess.run(command, shell=True)
    print(f"\n✅ Fuzzing concluído. Resultados salvos em: {output}")

def run():
    target = input("\n📌 Digite a URL alvo para fuzzing: ")
    print("\n1. Wfuzz")
    print("2. Gobuster")
    print("3. FFUF")

    choice = input("\nDigite o número da ferramenta: ")

    if choice == "1":
        wfuzz_attack(target)
    elif choice == "2":
        gobuster_attack(target)
    elif choice == "3":
        ffuf_attack(target)
    else:
        print("\n❌ Opção inválida!")
        run()
