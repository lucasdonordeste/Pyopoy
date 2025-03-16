import os
import subprocess
import json
from modules.utils import create_domain_structure

with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

def gobuster_attack(target, domain_path):
    try:
        print("\n🔍 Iniciando fuzzing de diretórios com Gobuster...")
        fuzzing_dir = os.path.join(domain_path, "fuzzing")
        
   
        dirs_output = os.path.join(fuzzing_dir, "directories")
        files_output = os.path.join(fuzzing_dir, "files")
        os.makedirs(dirs_output, exist_ok=True)
        os.makedirs(files_output, exist_ok=True)
        
    
        dir_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/directory-list-2.3-medium.txt")
        files_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/common-files.txt")
        
        results = []
        
 
        if os.path.exists(dir_wordlist):
            print("\n⚡ Iniciando fuzzing de diretórios...")
            output_file = os.path.join(dirs_output, "gobuster_results.txt")
            
            with open(dir_wordlist, 'r') as f:
                total_words = sum(1 for _ in f)
            print(f"📊 Testando {total_words} diretórios...")
            
            command = f"gobuster dir -u {target} -w {dir_wordlist} -o {output_file} -q"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    print(output_line.strip())
                    results.append(output_line.strip())
        else:
            print("❌ Wordlist de diretórios não encontrada!")
        
  
        if os.path.exists(files_wordlist):
            print("\n⚡ Iniciando fuzzing de arquivos...")
            output_file = os.path.join(files_output, "gobuster_results.txt")
            
            with open(files_wordlist, 'r') as f:
                total_words = sum(1 for _ in f)
            print(f"📊 Testando {total_words} arquivos...")
            
            command = f"gobuster dir -u {target} -w {files_wordlist} -o {output_file} -q"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    print(output_line.strip())
                    results.append(output_line.strip())
        else:
            print("❌ Wordlist de arquivos não encontrada!")
        
        return len(results) > 0
            
    except Exception as e:
        print(f"❌ Erro ao executar Gobuster: {str(e)}")
        return False

def ffuf_attack(target, domain_path):
    try:
        print("\n🔍 Iniciando fuzzing com FFUF...")
        fuzzing_dir = os.path.join(domain_path, "fuzzing")
        

        dirs_output = os.path.join(fuzzing_dir, "directories")
        params_output = os.path.join(fuzzing_dir, "parameters")
        endpoints_output = os.path.join(fuzzing_dir, "endpoints")
        
        os.makedirs(dirs_output, exist_ok=True)
        os.makedirs(params_output, exist_ok=True)
        os.makedirs(endpoints_output, exist_ok=True)
        
    
        dir_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/directory-list-2.3-medium.txt")
        params_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/burp-parameter-names.txt")
        endpoints_wordlist = os.path.join(SEC_LISTS_PATH, "Discovery/Web-Content/api-endpoints.txt")
        
        results = []
        
       
        if os.path.exists(dir_wordlist):
            print("\n⚡ Iniciando fuzzing de diretórios...")
            output_file = os.path.join(dirs_output, "ffuf_results.txt")
            
            with open(dir_wordlist, 'r') as f:
                total_words = sum(1 for _ in f)
            print(f"📊 Testando {total_words} diretórios...")
            
            command = f"ffuf -u {target}/FUZZ -w {dir_wordlist} -o {output_file} -of json"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    print(output_line.strip())
                    results.append(output_line.strip())
        else:
            print("❌ Wordlist de diretórios não encontrada!")
        
      
        if os.path.exists(params_wordlist):
            print("\n⚡ Iniciando fuzzing de parâmetros...")
            output_file = os.path.join(params_output, "ffuf_results.txt")
            
            with open(params_wordlist, 'r') as f:
                total_words = sum(1 for _ in f)
            print(f"📊 Testando {total_words} parâmetros...")
            
            command = f"ffuf -u '{target}?FUZZ=test' -w {params_wordlist} -o {output_file} -of json"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    print(output_line.strip())
                    results.append(output_line.strip())
        else:
            print("❌ Wordlist de parâmetros não encontrada!")
        
        # Fuzzing de endpoints
        if os.path.exists(endpoints_wordlist):
            print("\n⚡ Iniciando fuzzing de endpoints...")
            output_file = os.path.join(endpoints_output, "ffuf_results.txt")
            
            with open(endpoints_wordlist, 'r') as f:
                total_words = sum(1 for _ in f)
            print(f"📊 Testando {total_words} endpoints...")
            
            command = f"ffuf -u {target}/api/FUZZ -w {endpoints_wordlist} -o {output_file} -of json"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    print(output_line.strip())
                    results.append(output_line.strip())
        else:
            print("❌ Wordlist de endpoints não encontrada!")
        
        return len(results) > 0
            
    except Exception as e:
        print(f"❌ Erro ao executar FFUF: {str(e)}")
        return False

def run():
    print("\n🔍 Fuzzing Web")
    print("=" * 50)
    print("\nEste módulo realiza fuzzing em aplicações web para descobrir:")
    print("\n1. Diretórios ocultos")
    print("   - Testa diretórios comuns")
    print("   - Identifica pastas administrativas")
    print("   - Encontra backups e arquivos temporários")
    
    print("\n2. Parâmetros")
    print("   - Descobre parâmetros GET/POST")
    print("   - Identifica parâmetros vulneráveis")
    print("   - Testa diferentes tipos de inputs")
    
    print("\n3. Endpoints de API")
    print("   - Mapeia rotas da API")
    print("   - Descobre endpoints não documentados")
    print("   - Testa diferentes métodos HTTP")
    
    target = input("\n📌 Digite o alvo para fuzzing (ex: http://exemplo.com): ")
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return
        
    if not target.startswith(("http://", "https://")):
        print("❌ URL deve começar com http:// ou https://")
        return
        
    domain_path = create_domain_structure(target)
    tools_used = []
    
    while True:
        print("\n🔍 Ferramentas de Fuzzing Disponíveis:")
        print("1. Gobuster (Diretórios e Arquivos)")
        print("2. FFUF (Diretórios, Parâmetros e Endpoints)")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-2): ")
        
        if choice == "0":
            break
            
        if choice == "1":
            print("\n📝 Gobuster irá:")
            print("- Procurar por diretórios ocultos")
            print("- Identificar arquivos comuns")
            print("- Testar extensões conhecidas")
            
            if gobuster_attack(target, domain_path):
                tools_used.append("gobuster")
                
        elif choice == "2":
            print("\n📝 FFUF irá:")
            print("- Realizar fuzzing de diretórios")
            print("- Testar parâmetros GET/POST")
            print("- Descobrir endpoints de API")
            
            if ffuf_attack(target, domain_path):
                tools_used.append("ffuf")
                
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja tentar outra ferramenta? (s/n): ").lower()
        if next_choice != 's':
            break
    

    if tools_used:
        print("\n📊 Resumo dos Resultados")
        print("=" * 50)
        fuzzing_dir = os.path.join(domain_path, "fuzzing")
        
 
        all_results = os.path.join(fuzzing_dir, "all_results.txt")
        with open(all_results, "w") as f:
            f.write("🔍 RELATÓRIO DE FUZZING\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Alvo: {target}\n")
            f.write(f"Data: {subprocess.check_output('date', shell=True).decode().strip()}\n\n")
            
         
            f.write("\n=== DIRETÓRIOS ===\n")
            for tool in ["gobuster", "ffuf"]:
                result_file = os.path.join(fuzzing_dir, "directories", f"{tool}_results.txt")
                if os.path.exists(result_file):
                    with open(result_file, "r") as rf:
                        f.write(f"\n--- {tool.upper()} ---\n")
                        f.write(rf.read())
            
  
            params_file = os.path.join(fuzzing_dir, "parameters", "ffuf_results.txt")
            if os.path.exists(params_file):
                f.write("\n=== PARÂMETROS ===\n")
                with open(params_file, "r") as rf:
                    f.write(rf.read())
            
       
            endpoints_file = os.path.join(fuzzing_dir, "endpoints", "ffuf_results.txt")
            if os.path.exists(endpoints_file):
                f.write("\n=== ENDPOINTS ===\n")
                with open(endpoints_file, "r") as rf:
                    f.write(rf.read())
        
        print(f"\n📁 Diretório com resultados: {fuzzing_dir}")
        print(f"📄 Relatório completo: {all_results}")
        print(f"🛠️ Ferramentas utilizadas: {', '.join(set(tools_used))}")
    else:
        print("\n⚠️ Nenhuma ferramenta foi executada com sucesso.")
    
    print("\n🔄 Retornando ao menu principal...")
