import os
import subprocess
import json
import re
from modules.utils import create_domain_structure

with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

def search_patterns(target, domain_path, pattern_type):
    try:
        print(f"\n🔍 Iniciando busca por {pattern_type}...")
        patterns_dir = os.path.join(domain_path, "patterns")
        os.makedirs(patterns_dir, exist_ok=True)
        output = os.path.join(patterns_dir, f"{pattern_type.lower()}_results.txt")
        
      
        patterns = {
            "emails": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
            "ips": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
            "urls": r"https?://(?:[-\w.]|(?:%[\da-fA-F]{2}))+[^\s]*",
            "tokens": r"[a-zA-Z0-9_\-]{32,}",
            "apis": r"api[-_]?key[=\"\']?\s*[:=]\s*[\"\']?[a-zA-Z0-9_\-]{16,}[\"\']?",
            "hashes": r"[a-fA-F0-9]{32}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64}"
        }
        
        if pattern_type.lower() not in patterns:
            print("❌ Tipo de padrão não suportado!")
            return False
        
        pattern = patterns[pattern_type.lower()]
        print(f"⚡ Procurando por {pattern_type} com regex: {pattern}")
        

        command = f"rg -i -o '{pattern}' {target} > {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            with open(output, 'r') as f:
                matches = [line.strip() for line in f if line.strip()]
                matches = list(set(matches)) 
            print(f"\n✅ Encontrados {len(matches)} {pattern_type} únicos!")
            
          
            with open(output, 'w') as f:
                f.write(f"🔍 RESULTADOS DA BUSCA POR {pattern_type.upper()}\n")
                f.write("=" * 50 + "\n\n")
                for match in sorted(matches):
                    f.write(f"{match}\n")
            
            return True
        else:
            print(f"\n⚠️ Nenhum {pattern_type} encontrado.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao procurar por {pattern_type}: {str(e)}")
        return False

def search_secrets(target, domain_path):
    try:
        print("\n🔍 Iniciando busca por segredos...")
        secrets_dir = os.path.join(domain_path, "patterns", "secrets")
        os.makedirs(secrets_dir, exist_ok=True)
        output = os.path.join(secrets_dir, "secrets_results.txt")
        
     
        secret_patterns = {
            "AWS Keys": r"AKIA[0-9A-Z]{16}",
            "Google API": r"AIza[0-9A-Za-z\-_]{35}",
            "Private Keys": r"-----BEGIN [A-Z]+ PRIVATE KEY-----",
            "GitHub Tokens": r"gh[pousr]_[A-Za-z0-9]{36}",
            "Slack Tokens": r"xox[baprs]-[0-9]{12}-[0-9]{12}-[0-9]{12}-[a-zA-Z0-9]{32}",
            "Stripe Keys": r"sk_live_[0-9a-zA-Z]{24}"
        }
        
        total_secrets = 0
        results = []
        
        for secret_type, pattern in secret_patterns.items():
            print(f"\n⚡ Procurando por {secret_type}...")
            command = f"rg -i -o '{pattern}' {target}"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            matches = set()
            while True:
                output_line = process.stdout.readline()
                if output_line == '' and process.poll() is not None:
                    break
                if output_line:
                    match = output_line.strip()
                    matches.add(match)
                    print(f"🔑 Encontrado: {match[:10]}...") 
            
            if matches:
                total_secrets += len(matches)
                results.append((secret_type, matches))
        
        if total_secrets > 0:
            print(f"\n✅ Total de {total_secrets} segredos encontrados!")
            
        
            with open(output, 'w') as f:
                f.write("🔍 RELATÓRIO DE SEGREDOS ENCONTRADOS\n")
                f.write("=" * 50 + "\n\n")
                f.write(f"Data: {subprocess.check_output('date', shell=True).decode().strip()}\n\n")
                
                for secret_type, matches in results:
                    f.write(f"\n=== {secret_type} ===\n")
                    f.write(f"Total encontrado: {len(matches)}\n\n")
                    for match in sorted(matches):
                        f.write(f"{match}\n")
            
            print(f"\n⚠️ ATENÇÃO: Segredos encontrados foram salvos em: {output}")
            print("- Mantenha este arquivo seguro")
            print("- Notifique os responsáveis")
            print("- Considere a revogação dos tokens/chaves")
            
            return True
        else:
            print("\n✅ Nenhum segredo encontrado!")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao procurar por segredos: {str(e)}")
        return False

def run():
    print("\n🔍 Pattern Matching")
    print("=" * 50)
    print("\nEste módulo procura por padrões específicos:")
    print("\n1. Padrões Comuns")
    print("   - Endereços de Email")
    print("   - Endereços IP")
    print("   - URLs")
    print("   - Tokens")
    print("   - Chaves de API")
    print("   - Hashes")
    
    print("\n2. Segredos")
    print("   - Chaves AWS")
    print("   - APIs do Google")
    print("   - Chaves Privadas")
    print("   - Tokens GitHub")
    print("   - Tokens Slack")
    print("   - Chaves Stripe")
    
    target = input("\n📌 Digite o caminho do arquivo ou diretório alvo: ")
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return
    
    if not os.path.exists(target):
        print("❌ Arquivo ou diretório não encontrado!")
        return
    
    domain_path = create_domain_structure(target)
    patterns_found = []
    
    while True:
        print("\n🔍 Tipos de Busca Disponíveis:")
        print("1. Endereços de Email")
        print("2. Endereços IP")
        print("3. URLs")
        print("4. Tokens")
        print("5. Chaves de API")
        print("6. Hashes")
        print("7. Busca por Segredos")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-7): ")
        
        if choice == "0":
            break
            
        pattern_types = {
            "1": "emails",
            "2": "ips",
            "3": "urls",
            "4": "tokens",
            "5": "apis",
            "6": "hashes"
        }
        
        if choice in pattern_types:
            pattern_type = pattern_types[choice]
            print(f"\n📝 Buscando por {pattern_type}:")
            print(f"- Usando expressões regulares")
            print(f"- Ignorando maiúsculas/minúsculas")
            print(f"- Removendo duplicatas")
            
            if search_patterns(target, domain_path, pattern_type):
                patterns_found.append(pattern_type)
                
        elif choice == "7":
            print("\n📝 Busca por segredos inclui:")
            print("- Múltiplos tipos de tokens")
            print("- Chaves de serviços populares")
            print("- Credenciais expostas")
            
            if search_secrets(target, domain_path):
                patterns_found.append("secrets")
                
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja procurar outro padrão? (s/n): ").lower()
        if next_choice != 's':
            break
    

    if patterns_found:
        print("\n📊 Resumo da Busca")
        print("=" * 50)
        patterns_dir = os.path.join(domain_path, "patterns")
        
        print(f"\n📁 Diretório com resultados: {patterns_dir}")
        print("🔍 Padrões encontrados:")
        
        for pattern_type in patterns_found:
            if pattern_type == "secrets":
                result_file = os.path.join(patterns_dir, "secrets", "secrets_results.txt")
            else:
                result_file = os.path.join(patterns_dir, f"{pattern_type}_results.txt")
            
            if os.path.exists(result_file):
                with open(result_file, 'r') as f:
                    matches = [line.strip() for line in f if line.strip() and not line.startswith("=")]
                print(f"\n{pattern_type.upper()}:")
                print(f"  • Total: {len(matches)} resultados")
        
        print("\n⚠️ ATENÇÃO:")
        print("- Revise os resultados manualmente")
        print("- Verifique falsos positivos")
        print("- Proteja informações sensíveis")
    else:
        print("\n⚠️ Nenhum padrão foi encontrado.")
    
    print("\n🔄 Retornando ao menu principal...")
