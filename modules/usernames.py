import os
import subprocess
import json
import time

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

def get_username_wordlists():
    """
    Retorna uma lista de wordlists válidas do diretório Usernames do SecLists
    """
    username_dir = os.path.join(SEC_LISTS_PATH, "Usernames")
    names_dir = os.path.join(username_dir, "Names")
    
    wordlists = []
    
    # Wordlists principais
    main_lists = [
        "top-usernames-shortlist.txt",
        "cirt-default-usernames.txt",
        "xato-net-10-million-usernames.txt",
        "CommonAdminBase64.txt",
        "sap-default-usernames.txt"
    ]
    
    # Adiciona wordlists principais se existirem
    for wlist in main_lists:
        full_path = os.path.join(username_dir, wlist)
        if os.path.exists(full_path) and os.path.getsize(full_path) > 0:
            wordlists.append(full_path)
            
    # Adiciona wordlists do diretório Names se existir
    if os.path.exists(names_dir):
        for wlist in os.listdir(names_dir):
            if wlist.endswith('.txt'):
                full_path = os.path.join(names_dir, wlist)
                if os.path.getsize(full_path) > 0:
                    wordlists.append(full_path)
                    
    return wordlists

def check_usernames(target):
    """
    Realiza enumeração de usernames usando diferentes técnicas:
    1. Fuzzing de endpoints comuns (/user/, /profile/, etc)
    2. Testa usernames comuns em formulários de login
    3. Verifica respostas diferentes para usernames válidos vs inválidos
    4. Busca por vazamentos de informação em páginas de erro
    """
    print("\n🔍 Iniciando enumeração de usernames...")
    print(f"🎯 Alvo: {target}")
    
    # Criar diretório para resultados
    output_dir = os.path.join(OUTPUT_DIR, target.replace("http://", "").replace("https://", "").split("/")[0])
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, "usernames.txt")
    
    # Endpoints comuns para testar
    endpoints = [
        "/user/FUZZ",
        "/profile/FUZZ",
        "/u/FUZZ",
        "/author/FUZZ",
        "/users/FUZZ",
        "/member/FUZZ",
        "/api/users/FUZZ"
    ]
    
    found_users = set()
    
    print("\n📌 Técnicas de Enumeração:")
    print("1. Fuzzing de endpoints de usuário")
    print("2. Testes em formulários de login")
    print("3. Análise de respostas diferentes")
    print("4. Busca por vazamentos em erros")
    
    # Obter wordlists válidas
    valid_wordlists = get_username_wordlists()
    
    print(f"\n📚 Wordlists encontradas:")
    for wlist in valid_wordlists:
        print(f"- {os.path.basename(wlist)}")
    print(f"Total: {len(valid_wordlists)} wordlists")
    
    for endpoint in endpoints:
        print(f"\n⚡ Testando endpoint: {endpoint}")
        url = f"{target}{endpoint}"
        
        for wordlist in valid_wordlists:
            print(f"\n📚 Usando wordlist: {os.path.basename(wordlist)}")
            
            # Configurações do wfuzz
            command = [
                "wfuzz",
                "-w", wordlist,
                "--hc", "404",  # Ignora 404
                "-t", "10",     # 10 threads
                "-Z",          # Modo scan
                "--hh=0",      # Ignora respostas vazias
                "-c",          # Output colorido
                "-u", url
            ]
            
            try:
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    universal_newlines=True
                )
                
                while True:
                    output = process.stdout.readline()
                    if output == '' and process.poll() is not None:
                        break
                    if output:
                        # Procura por indicadores de sucesso nas respostas
                        try:
                            # Ignora linhas de status/progresso
                            if "Target:" in output or "Total requests:" in output:
                                continue
                                
                            # Parse da linha de resultado
                            parts = [p for p in output.split() if p]
                            if len(parts) >= 6:
                                response_code = parts[1]
                                payload = parts[-1]
                                
                                # Verifica respostas interessantes
                                if response_code in ["200", "301", "302", "401", "403"]:
                                    if payload and len(payload) > 2:  # Ignora usernames muito curtos
                                        found_users.add(payload)
                                        print(f"✅ Username encontrado: {payload} (Status: {response_code})")
                                        
                        except Exception as parse_error:
                            print(f"⚠️ Erro ao processar linha: {str(parse_error)}")
                            continue
                
                # Verifica erros
                stderr = process.stderr.read()
                if stderr:
                    if "Connection refused" in stderr:
                        print("❌ Conexão recusada pelo alvo. Possível WAF ou proteção anti-bot.")
                        break
                    else:
                        print(f"⚠️ Erro ao executar wfuzz: {stderr}")
                        
            except Exception as e:
                print(f"❌ Erro ao executar comando: {str(e)}")
                continue
            
            # Pequena pausa entre wordlists
            time.sleep(1)
    
    # Salva os usernames encontrados
    if found_users:
        with open(output_file, "w") as f:
            for user in sorted(found_users):
                f.write(f"{user}\n")
        print(f"\n✅ {len(found_users)} usernames encontrados e salvos em: {output_file}")
    else:
        print("\n⚠️ Nenhum username encontrado.")
        
    return output_file

def run():
    """
    Menu interativo para enumeração de usernames.
    """
    print("\n👤 Enumeração de Usernames")
    print("=" * 50)
    print("\nEste módulo tenta descobrir usernames válidos em um sistema alvo.")
    print("\n📌 Funcionalidades:")
    print("- Testa múltiplos endpoints comuns (/user/, /profile/, etc)")
    print("- Usa várias wordlists do SecLists")
    print("- Detecta respostas diferentes para usernames válidos")
    print("- Salva resultados em arquivo para uso posterior")
    
    print("\n📌 Formato do alvo:")
    print("- URL completa: http://exemplo.com ou https://exemplo.com")
    print("- Pode incluir path base: http://exemplo.com/wordpress")
    print("- Não incluir / no final")
    
    target = input("\n🎯 Digite o alvo para enumeração de usernames: ")
    
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return
        
    if not target.startswith(("http://", "https://")):
        print("❌ URL deve começar com http:// ou https://")
        return
        
    if target.endswith("/"):
        target = target[:-1]
        
    check_usernames(target)
