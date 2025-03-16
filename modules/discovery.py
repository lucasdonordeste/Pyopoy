import os
import subprocess
import json
import time
import sys
import shutil
from modules.utils import create_domain_structure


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


def create_service_directory(domain, service_path):
    """
    Cria apenas o diretório específico necessário para um serviço.
    """
    full_path = os.path.join(OUTPUT_DIR, domain, service_path)
    os.makedirs(full_path, exist_ok=True)
    return full_path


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


def run_subfinder(target, domain_path):
    try:
        print("\n🔍 Iniciando enumeração com Subfinder...")
        enum_dir = os.path.join(domain_path, "enumeração", "subdomínios")
        os.makedirs(enum_dir, exist_ok=True)
        output = os.path.join(enum_dir, "subfinder_results.txt")
        
        print("⚡ Coletando subdomínios...")
        command = f"subfinder -d {target} -o {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            with open(output, 'r') as f:
                subdomains = [line.strip() for line in f if line.strip()]
            print(f"\n✅ Subfinder encontrou {len(subdomains)} subdomínios!")
            return True
        else:
            print("\n⚠️ Nenhum subdomínio encontrado com Subfinder.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao executar Subfinder: {str(e)}")
        return False

def run_amass(target, domain_path):
    try:
        print("\n🔍 Iniciando enumeração com Amass...")
        enum_dir = os.path.join(domain_path, "enumeração", "subdomínios")
        os.makedirs(enum_dir, exist_ok=True)
        output = os.path.join(enum_dir, "amass_results.txt")
        
        print("⚡ Coletando subdomínios (isso pode demorar alguns minutos)...")
        command = f"amass enum -d {target} -o {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            with open(output, 'r') as f:
                subdomains = [line.strip() for line in f if line.strip()]
            print(f"\n✅ Amass encontrou {len(subdomains)} subdomínios!")
            return True
        else:
            print("\n⚠️ Nenhum subdomínio encontrado com Amass.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao executar Amass: {str(e)}")
        return False

def run_findomain(target, domain_path):
    try:
        print("\n🔍 Iniciando enumeração com Findomain...")
        enum_dir = os.path.join(domain_path, "enumeração", "subdomínios")
        os.makedirs(enum_dir, exist_ok=True)
        output = os.path.join(enum_dir, "findomain_results.txt")
        
        print("⚡ Coletando subdomínios...")
        command = f"findomain -t {target} -o {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            with open(output, 'r') as f:
                subdomains = [line.strip() for line in f if line.strip()]
            print(f"\n✅ Findomain encontrou {len(subdomains)} subdomínios!")
            return True
        else:
            print("\n⚠️ Nenhum subdomínio encontrado com Findomain.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao executar Findomain: {str(e)}")
        return False

def run_chaos(target, domain_path):
    try:
        print("\n🔍 Iniciando enumeração com Chaos...")
        enum_dir = os.path.join(domain_path, "enumeração", "subdomínios")
        os.makedirs(enum_dir, exist_ok=True)
        output = os.path.join(enum_dir, "chaos_results.txt")
        
        print("⚡ Coletando subdomínios...")
        command = f"chaos -d {target} -o {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            with open(output, 'r') as f:
                subdomains = [line.strip() for line in f if line.strip()]
            print(f"\n✅ Chaos encontrou {len(subdomains)} subdomínios!")
            return True
        else:
            print("\n⚠️ Nenhum subdomínio encontrado com Chaos.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao executar Chaos: {str(e)}")
        return False

def enumerate_subdomains(target, domain_path):
    print("\n🔍 Enumeração de Subdomínios")
    print("=" * 50)
    print("\nEste módulo utiliza várias ferramentas para descobrir subdomínios:")
    
    tools_used = []
    total_subdomains = set()
    
    while True:
        print("\n🔍 Ferramentas de Enumeração Disponíveis:")
        print("1. Subfinder (Rápido e Eficiente)")
        print("2. Amass (Mais Completo, Mais Lento)")
        print("3. Findomain (Fontes Alternativas)")
        print("4. Chaos (Base de Dados Project Discovery)")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-4): ")
        
        if choice == "0":
            break
            
        if choice == "1":
            print("\n📝 Subfinder irá:")
            print("- Buscar em múltiplas fontes passivas")
            print("- Encontrar subdomínios rapidamente")
            print("- Usar APIs públicas e privadas")
            
            if run_subfinder(target, domain_path):
                tools_used.append("subfinder")
                
        elif choice == "2":
            print("\n📝 Amass irá:")
            print("- Realizar enumeração profunda")
            print("- Usar técnicas ativas e passivas")
            print("- Pode demorar mais tempo")
            
            if run_amass(target, domain_path):
                tools_used.append("amass")
                
        elif choice == "3":
            print("\n📝 Findomain irá:")
            print("- Buscar em fontes alternativas")
            print("- Usar certificados SSL/TLS")
            print("- Encontrar subdomínios únicos")
            
            if run_findomain(target, domain_path):
                tools_used.append("findomain")
                
        elif choice == "4":
            print("\n📝 Chaos irá:")
            print("- Usar base de dados do Project Discovery")
            print("- Encontrar subdomínios históricos")
            print("- Complementar outras ferramentas")
            
            if run_chaos(target, domain_path):
                tools_used.append("chaos")
                
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja tentar outra ferramenta? (s/n): ").lower()
        if next_choice != 's':
            break
    
    # Processar resultados
    if tools_used:
        print("\n📊 Resumo dos Resultados")
        print("=" * 50)
        enum_dir = os.path.join(domain_path, "enumeração", "subdomínios")
        
        # Consolidar resultados
        all_results = os.path.join(enum_dir, "all_subdomains.txt")
        with open(all_results, "w") as f:
            f.write("🔍 RELATÓRIO DE ENUMERAÇÃO DE SUBDOMÍNIOS\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Domínio Alvo: {target}\n")
            f.write(f"Data: {subprocess.check_output('date', shell=True).decode().strip()}\n\n")
            
            for tool in tools_used:
                result_file = os.path.join(enum_dir, f"{tool}_results.txt")
                if os.path.exists(result_file):
                    with open(result_file, "r") as rf:
                        subdomains = set(line.strip() for line in rf if line.strip())
                        total_subdomains.update(subdomains)
                        f.write(f"\n=== {tool.upper()} ===\n")
                        f.write(f"Total encontrado: {len(subdomains)}\n\n")
                        for subdomain in sorted(subdomains):
                            f.write(f"{subdomain}\n")
            
            f.write("\n=== RESUMO FINAL ===\n")
            f.write(f"Total de subdomínios únicos: {len(total_subdomains)}\n")
            f.write(f"Ferramentas utilizadas: {', '.join(tools_used)}\n")
        
        print(f"\n📁 Diretório com resultados: {enum_dir}")
        print(f"📄 Relatório completo: {all_results}")
        print(f"🛠️ Ferramentas utilizadas: {', '.join(tools_used)}")
        print(f"🎯 Total de subdomínios únicos: {len(total_subdomains)}")
    else:
        print("\n⚠️ Nenhuma ferramenta foi executada com sucesso.")

def enum_apis(target, domain_path):
    print("\n🔍 Fuzzing de APIs")
    print("=" * 50)
    print("\nEste módulo realiza fuzzing específico para APIs:")
    print("\n1. Endpoints REST")
    print("   - Testa rotas comuns de API")
    print("   - Identifica endpoints ativos")
    print("   - Descobre métodos HTTP suportados")
    
    print("\n2. GraphQL")
    print("   - Procura endpoints GraphQL")
    print("   - Testa queries intrínsecas")
    print("   - Identifica schemas expostos")
    
    print("\n3. Swagger/OpenAPI")
    print("   - Localiza documentação de API")
    print("   - Testa endpoints documentados")
    print("   - Verifica versões antigas")
    
    if not target.startswith(("http://", "https://")):
        print("\n❌ URL deve começar com http:// ou https://")
        return
    
    fuzzing_dir = os.path.join(domain_path, "fuzzing")
    endpoints_dir = os.path.join(fuzzing_dir, "endpoints")
    os.makedirs(endpoints_dir, exist_ok=True)
    
    tools_used = []
    total_endpoints = set()
    
    # Wordlists específicas para APIs
    api_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/api-endpoints.txt")
    graphql_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/graphql.txt")
    swagger_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/swagger.txt")
    
    while True:
        print("\n🔍 Tipos de Fuzzing de API Disponíveis:")
        print("1. REST API Endpoints")
        print("2. GraphQL Endpoints")
        print("3. Swagger/OpenAPI Docs")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-3): ")
        
        if choice == "0":
            break
            
        if choice == "1":
            if os.path.exists(api_wordlist):
                print("\n⚡ Iniciando fuzzing de endpoints REST...")
                output_file = os.path.join(endpoints_dir, "rest_api_endpoints.txt")
                
                with open(api_wordlist, 'r') as f:
                    total_words = sum(1 for _ in f)
                print(f"📊 Testando {total_words} endpoints...")
                
                command = f"ffuf -u {target}/api/FUZZ -w {api_wordlist} -o {output_file} -of json"
                process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                
                while True:
                    output_line = process.stdout.readline()
                    if output_line == '' and process.poll() is not None:
                        break
                    if output_line:
                        print(output_line.strip())
                        total_endpoints.add(output_line.strip())
                
                tools_used.append("rest_api")
            else:
                print("❌ Wordlist de APIs REST não encontrada!")
                
        elif choice == "2":
            if os.path.exists(graphql_wordlist):
                print("\n⚡ Iniciando fuzzing de endpoints GraphQL...")
                output_file = os.path.join(endpoints_dir, "graphql_endpoints.txt")
                
                with open(graphql_wordlist, 'r') as f:
                    total_words = sum(1 for _ in f)
                print(f"📊 Testando {total_words} endpoints...")
                
                command = f"ffuf -u {target}/FUZZ -w {graphql_wordlist} -o {output_file} -of json"
                process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                
                while True:
                    output_line = process.stdout.readline()
                    if output_line == '' and process.poll() is not None:
                        break
                    if output_line:
                        print(output_line.strip())
                        total_endpoints.add(output_line.strip())
                
                tools_used.append("graphql")
            else:
                print("❌ Wordlist de GraphQL não encontrada!")
                
        elif choice == "3":
            if os.path.exists(swagger_wordlist):
                print("\n⚡ Iniciando busca por documentação Swagger/OpenAPI...")
                output_file = os.path.join(endpoints_dir, "swagger_endpoints.txt")
                
                with open(swagger_wordlist, 'r') as f:
                    total_words = sum(1 for _ in f)
                print(f"📊 Testando {total_words} endpoints...")
                
                command = f"ffuf -u {target}/FUZZ -w {swagger_wordlist} -o {output_file} -of json"
                process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                
                while True:
                    output_line = process.stdout.readline()
                    if output_line == '' and process.poll() is not None:
                        break
                    if output_line:
                        print(output_line.strip())
                        total_endpoints.add(output_line.strip())
                
                tools_used.append("swagger")
            else:
                print("❌ Wordlist de Swagger não encontrada!")
                
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja tentar outro tipo de fuzzing? (s/n): ").lower()
        if next_choice != 's':
            break
    
    # Processar resultados
    if tools_used:
        print("\n📊 Resumo dos Resultados")
        print("=" * 50)
        
        # Consolidar resultados
        all_results = os.path.join(endpoints_dir, "all_endpoints.txt")
        with open(all_results, "w") as f:
            f.write("🔍 RELATÓRIO DE FUZZING DE API\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"API Alvo: {target}\n")
            f.write(f"Data: {subprocess.check_output('date', shell=True).decode().strip()}\n\n")
            
            for tool in tools_used:
                result_file = os.path.join(endpoints_dir, f"{tool}_endpoints.txt")
                if os.path.exists(result_file):
                    with open(result_file, "r") as rf:
                        f.write(f"\n=== {tool.upper()} ===\n")
                        f.write(rf.read())
            
            f.write("\n=== RESUMO FINAL ===\n")
            f.write(f"Total de endpoints únicos: {len(total_endpoints)}\n")
            f.write(f"Tipos de API testados: {', '.join(tools_used)}\n")
        
        print(f"\n📁 Diretório com resultados: {endpoints_dir}")
        print(f"📄 Relatório completo: {all_results}")
        print(f"🛠️ Tipos de API testados: {', '.join(tools_used)}")
        print(f"🎯 Total de endpoints únicos: {len(total_endpoints)}")
    else:
        print("\n⚠️ Nenhum tipo de fuzzing foi executado com sucesso.")

def run():
    print("\n🔍 Descoberta e Enumeração")
    print("=" * 50)
    print("\nEste módulo oferece diferentes tipos de descoberta:")
    print("\n1. Enumeração de Subdomínios")
    print("   - Descobre subdomínios ativos")
    print("   - Usa múltiplas ferramentas")
    print("   - Combina resultados automaticamente")
    
    print("\n2. Fuzzing de APIs")
    print("   - Descobre endpoints de API")
    print("   - Testa diferentes padrões")
    print("   - Identifica serviços expostos")
    
    target = input("\n📌 Digite o domínio alvo: ")
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return
    
    domain_path = create_domain_structure(target)
    
    while True:
        print("\n🔍 Módulos de Descoberta Disponíveis:")
        print("1. Enumeração de Subdomínios")
        print("2. Fuzzing de APIs")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-2): ")
        
        if choice == "0":
            break
            
        if choice == "1":
            enumerate_subdomains(target, domain_path)
        elif choice == "2":
            enum_apis(target, domain_path)
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja tentar outro módulo? (s/n): ").lower()
        if next_choice != 's':
            break
    
    print("\n🔄 Retornando ao menu principal...")
