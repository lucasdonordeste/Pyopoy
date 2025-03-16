import os
import subprocess
import json
import time
import sys
import shutil


CONFIG_FILE = "config.json"

with open(CONFIG_FILE, "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]
LOG_FILE = config["log_file"]


os.makedirs(OUTPUT_DIR, exist_ok=True)


API_LISTS_PATH = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/api")


if os.path.exists(API_LISTS_PATH) and os.listdir(API_LISTS_PATH):
    API_LISTS = [os.path.join(API_LISTS_PATH, f) for f in os.listdir(API_LISTS_PATH)]
else:
    API_LISTS = []

USEFUL_HTTP_CODES = {
    "200_OK": "200",
    "201_Created": "201",
    "202_Accepted": "202",
    "204_NoContent": "204",
    "301_MovedPermanently": "301",
    "302_Found": "302",
    "307_TemporaryRedirect": "307",
    "401_Unauthorized": "401",
    "402_PaymentRequired": "402",
    "403_Forbidden": "403",
    "405_MethodNotAllowed": "405",
    "406_NotAcceptable": "406",
    "408_RequestTimeout": "408",
    "409_Conflict": "409",
    "410_Gone": "410",
    "500_InternalServerError": "500",
    "502_BadGateway": "502",
    "503_ServiceUnavailable": "503"
}


def save_log(message):
    with open(LOG_FILE, "a") as log_file:
        log_file.write(message + "\n")


def create_domain_structure(domain):
    domain_path = os.path.join(OUTPUT_DIR, domain)
    os.makedirs(domain_path, exist_ok=True)


    categories = ["enumeração", "fuzzing", "bruteforce"]
    for category in categories:
        os.makedirs(os.path.join(domain_path, category), exist_ok=True)

    return domain_path


def show_progress(task_name):
    animation = ["⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    for i in range(10):
        sys.stdout.write(f"\r{animation[i % len(animation)]} {task_name}... ")
        sys.stdout.flush()
        time.sleep(0.1)
    sys.stdout.write("\r✔️ Concluído!            \n")


def filter_results(input_file, output_dir):
    results = {code: set() for code in USEFUL_HTTP_CODES.keys()}

    with open(input_file, "r") as f:
        for line in f:
            line = line.strip()
            for filename, code in USEFUL_HTTP_CODES.items():
                if f" {code} " in line:  
                    results[filename].add(line.split()[-1]) 
                    break 

  
    for filename, urls in results.items():
        if urls: 
            output_file = os.path.join(output_dir, f"{filename}.txt")
            with open(output_file, "w") as f:
                for url in sorted(urls):
                    f.write(url + "\n")

    return sum(len(urls) for urls in results.values()) 


def enum_subdomains(target):
    domain_path = create_domain_structure(target)
    raw_output = os.path.join(domain_path, "enumeração", "subdomains_raw.txt")

    print(f"\n🔍 Iniciando enumeração de subdomínios para: {target}")
    save_log(f"[+] Iniciando enumeração de subdomínios para: {target}")


    subdomain_tools = {
        "subfinder": f"subfinder -d {target} -o {raw_output}",
        "amass": f"amass enum -d {target} >> {raw_output}",
        "findomain": f"findomain -t {target} -u {raw_output}",
        "chaos": f"chaos -d {target} -o {raw_output}"
    }


    tools_used = []
    for tool, command in subdomain_tools.items():
        if shutil.which(tool):
            tools_used.append(tool)
            print(f"\n🔍 Usando {tool} para enumerar subdomínios...")
            try:

                if not os.path.exists(raw_output):
                    with open(raw_output, "w") as f:
                        pass
                
                subprocess.run(command, shell=True, check=True)
                print(f"✅ {tool} concluído com sucesso!")
            except subprocess.CalledProcessError as e:
                print(f"❌ Erro ao executar {tool}: {str(e)}")
                save_log(f"[!] Erro ao executar {tool}: {str(e)}")
            except Exception as e:
                print(f"❌ Erro inesperado com {tool}: {str(e)}")
                save_log(f"[!] Erro inesperado com {tool}: {str(e)}")

    if not tools_used:
        print("\n❌ Nenhuma ferramenta de enumeração de subdomínios encontrada!")
        print("Execute 'python3 pyopoy.py' e escolha a opção 12 para instalar as ferramentas.")
        save_log("[!] Nenhuma ferramenta de enumeração disponível.")
        return

    print(f"\n📊 Ferramentas utilizadas: {', '.join(tools_used)}")

    if os.path.exists(raw_output) and os.path.getsize(raw_output) > 0:
        show_progress("Filtrando e organizando resultados")
        

        with open(raw_output, "r") as f:
            subdomains = set(line.strip() for line in f if line.strip())
        

        with open(raw_output, "w") as f:
            for subdomain in sorted(subdomains):
                f.write(subdomain + "\n")
        
        found_count = len(subdomains)
        print(f"\n✅ {found_count} subdomínios únicos encontrados em {domain_path}/enumeração/")
        save_log(f"[+] Enumeração concluída! {found_count} subdomínios únicos salvos.")
    else:
        print("\n⚠️ Nenhum subdomínio encontrado.")
        save_log("[!] Nenhum subdomínio encontrado.")


def enum_apis(target):
    domain_path = create_domain_structure(target)
    raw_output = os.path.join(domain_path, "enumeração", "api_raw.txt")

    print(f"\n🔍 Iniciando enumeração de APIs para: {target}")
    save_log(f"[+] Iniciando enumeração de APIs para: {target}")

    if not API_LISTS:
        print("\n⚠️ Nenhuma lista de APIs encontrada na SecLists! Verifique se a SecLists está completa.")
        save_log(f"[!] Erro: Nenhuma lista de APIs encontrada na SecLists.")
        return

    for api_list in API_LISTS:
        command = f"wfuzz -w {api_list} --hc 404,500 -u {target}/FUZZ | grep -E '({'|'.join(USEFUL_HTTP_CODES.values())})' >> {raw_output}"
        subprocess.run(command, shell=True)
        show_progress(f"Testando {api_list.split('/')[-1]}")  # Mostra progresso por lista

    show_progress("Filtrando APIs úteis")

    found_count = filter_results(raw_output, os.path.join(domain_path, "enumeração"))

    print(f"\n✅ {found_count} APIs úteis salvas em {domain_path}/enumeração/")
    save_log(f"[+] Enumeração de APIs concluída! {found_count} APIs úteis salvas.")


def run():
    target = input("\n📌 Digite o domínio alvo: ")
    
    print("\n1. Enumeração de Subdomínios")
    print("2. Enumeração de APIs")

    choice = input("\nDigite o número da opção desejada: ")

    if choice == "1":
        enum_subdomains(target)
    elif choice == "2":
        enum_apis(target)
    else:
        print("\n❌ Opção inválida!")
        run()
