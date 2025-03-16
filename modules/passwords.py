import os
import subprocess
import json
import time
from modules.utils import create_domain_structure


CONFIG_FILE = "config.json"

with open(CONFIG_FILE, "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

def run_hydra(target, service, users_file, wordlist, output_file):
    """
    Executa o Hydra e captura a saída, garantindo que apenas credenciais válidas sejam registradas.
    """
    command = f"hydra -L {users_file} -P {wordlist} -t 4 {target} {service} -o {output_file}"
    print(f"\n⚡ Executando: {command}")

    process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    
    found_credentials = False
    output_lines = []

    while True:
        output_line = process.stdout.readline()
        if output_line == '' and process.poll() is not None:
            break
        if output_line:
            line = output_line.strip()
            print(line) 
            output_lines.append(line)


    stderr_output = process.stderr.read()
    if stderr_output:
        print(f"⚠️ Erros encontrados:\n{stderr_output}")


    for line in output_lines:
        if "password:" in line and "0 valid password found" not in line and "no valid passwords found" not in line:
            found_credentials = True
            with open(output_file, "a") as f:
                f.write(line + "\n")

    return found_credentials

def hydra_attack(target, service, domain_path):
    """
    Realiza ataques de força bruta utilizando Hydra para os serviços suportados (SSH, FTP, MySQL).
    """
    bruteforce_dir = os.path.join(domain_path, "bruteforce", "passwords")
    os.makedirs(bruteforce_dir, exist_ok=True)
    
    output_file = os.path.join(bruteforce_dir, f"hydra_{service}_results.txt")

    service_ports = {
        "ssh": "22",
        "ftp": "21",
        "mysql": "3306"
    }

    if service not in service_ports:
        print(f"❌ Serviço {service} não suportado!")
        return False

    port = service_ports[service]

    print(f"\n🔍 Verificando se {service.upper()} está acessível na porta {port}...")


    test_command = f"nc -zv {target} {port}"
    result = subprocess.run(test_command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    if result.returncode != 0:
        print(f"❌ Serviço {service.upper()} não está acessível na porta {port}!")
        return False

    print(f"\n🔍 Iniciando bruteforce no serviço {service}...")


    default_users = {
        "mysql": [
            "root", "admin", "mysql", "test", "user", "web", "dev", "administrator",
            "dba", "dbauser", "dbadmin", "sys", "system", "mysql_admin", "mysqladmin",
            "db_admin", "db", "database", "master", "backup", "report", "reports",
            "replication", "replica", "slave", "wordpress", "wp", "drupal", "joomla",
            "magento", "oracle", "postgres", "mariadb", "admin_db", "db_user",
            "superuser", "supervisor", "sa", "sqladmin", "root_admin", "admin_root"
        ],
        "ssh": ["root", "admin", "user", "ubuntu", "vagrant", "test"],
        "ftp": ["anonymous", "admin", "ftp", "user", "test", "www-data"]
    }


    users_file = os.path.join(bruteforce_dir, "users.txt")
    with open(users_file, "w") as f:

        if service == "mysql":
            sql_users_file = os.path.join(SEC_LISTS_PATH, "Usernames", "mssql-usernames-nansh0u-guardicore.txt")
            if os.path.exists(sql_users_file):
                print("👤 Adicionando usuários da lista nansh0u-guardicore...")
                with open(sql_users_file, "r") as sf:
                    for line in sf:
                        username = line.strip()
                        if username:
                            f.write(f"{username}\n")
        

        for user in default_users.get(service, ["admin"]):
            f.write(f"{user}\n")

    print(f"👤 Lista de usuários preparada para {service}")


    wordlists = {
        "mysql": [
            os.path.join(SEC_LISTS_PATH, "Passwords", "Default-Credentials", "mysql-betterdefaultpasslist.txt"),
            os.path.join(SEC_LISTS_PATH, "Passwords", "mssql-passwords-nansh0u-guardicore.txt"),
            os.path.join(SEC_LISTS_PATH, "Passwords", "Software", "mysql.txt"),
            os.path.join(SEC_LISTS_PATH, "Passwords", "Default-Credentials", "default-passwords.txt")
        ],
        "ssh": [
            os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "top-passwords-shortlist.txt"),
            os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "best-1000-passwords.txt")
        ],
        "ftp": [
            os.path.join(SEC_LISTS_PATH, "Passwords", "Default-Credentials", "ftp-betterdefaultpasslist.txt"),
            os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "best-1000-passwords.txt")
        ]
    }

    found_any = False

    for i, wordlist in enumerate(wordlists[service], 1):
        if os.path.exists(wordlist):
            print(f"\n⚡ Testando wordlist ({i}/{len(wordlists[service])}): {os.path.basename(wordlist)}")
            
            if run_hydra(target, service, users_file, wordlist, output_file):
                found_any = True
                print("\n✅ Credenciais encontradas! Verifique o arquivo de resultados.")
            else:
                print("\n❌ Nenhuma credencial válida encontrada com esta wordlist.")

    if not found_any:
        print("\n⚠️ Nenhuma credencial encontrada após todas as tentativas.")
        if os.path.exists(output_file):
            os.remove(output_file) 

    return found_any

def detect_hash_type(hash_string):
    """
    Detecta o tipo do hash baseado no seu formato
    """
    hash_string = hash_string.strip()
    
    # Padrões comuns de hash
    hash_patterns = {
        "MD5": (32, r"^[a-fA-F0-9]{32}$"),
        "SHA1": (40, r"^[a-fA-F0-9]{40}$"),
        "SHA256": (64, r"^[a-fA-F0-9]{64}$"),
        "SHA512": (128, r"^[a-fA-F0-9]{128}$"),
        "NTLM": (32, r"^[a-fA-F0-9]{32}$"),
        "MySQL": (16, r"^[a-fA-F0-9]{16}$"),
        "bcrypt": (60, r"^\$2[ayb]\$.{56}$"),
        "PHPass": (32, r"^\$P\$[a-fA-F0-9]{32}$")
    }
    
    import re
    for hash_type, (length, pattern) in hash_patterns.items():
        if len(hash_string) == length and re.match(pattern, hash_string):
            return hash_type
            
    return "raw" 

def try_common_passwords(hash_input, hash_type):
    """
    Tenta quebrar o hash usando uma lista de senhas comuns
    """
    import hashlib
    import binascii
    
    def calculate_hash(password, hash_type):
        if hash_type == "MD5":
            return hashlib.md5(password.encode()).hexdigest()
        elif hash_type == "SHA1":
            return hashlib.sha1(password.encode()).hexdigest()
        elif hash_type == "SHA256":
            return hashlib.sha256(password.encode()).hexdigest()
        elif hash_type == "SHA512":
            return hashlib.sha512(password.encode()).hexdigest()
        elif hash_type == "MySQL":

            sha1 = hashlib.sha1(password.encode()).digest()
            return hashlib.sha1(sha1).hexdigest()
        return None

    def test_password(password, target_hash, hash_type):

        encodings = ['utf-8', 'ascii', 'iso-8859-1', 'cp1252']
        
        for encoding in encodings:
            try:
  
                if calculate_hash(password, hash_type) == target_hash.lower():
                    return True, password
                    
  
                variations = [
                    password.lower(),
                    password.upper(),
                    password.capitalize(),
                    password.strip(),
                    password + "\n",
                    password + "\r\n"
                ]
                
                for var in variations:
                    if calculate_hash(var, hash_type) == target_hash.lower():
                        return True, var
                        
            except Exception:
                continue
                
        return False, None


    wordlists = [
        os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "10k-most-common.txt"),
        os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "100k-most-used-passwords-NCSC.txt"),
        os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "top-passwords-shortlist.txt"),
        os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "best-1000-passwords.txt"),
        os.path.join(SEC_LISTS_PATH, "Passwords", "Common-Credentials", "common-passwords-win.txt")
    ]
    
    print(f"\n🔍 Tentando quebrar hash {hash_type}...")
    
    total_tested = 0
    for wordlist in wordlists:
        if not os.path.exists(wordlist):
            continue
            
        print(f"\n📚 Testando wordlist: {os.path.basename(wordlist)}")
        try:
            with open(wordlist, 'r', encoding='utf-8', errors='ignore') as f:
                for password in f:
                    password = password.strip()
                    total_tested += 1
                    
                    if total_tested % 1000 == 0:
                        print(f"⚡ Testadas {total_tested} senhas...")
                    
                    found, cracked = test_password(password, hash_input, hash_type)
                    if found:
                        print(f"\n✅ Hash quebrado!")
                        print(f"🔑 Hash: {hash_input}")
                        print(f"📝 Senha: {cracked}")
                        return True, cracked
                        
        except Exception as e:
            print(f"\n⚠️ Erro ao ler wordlist {wordlist}: {str(e)}")
            continue
            
    return False, None

def calculate_hash_variations(password, hash_type, salt=None):
    """
    Calcula diferentes variações de hash para uma senha
    """
    import hashlib
    results = []
    
    def basic_hash(text, type):
        if type == "MD5":
            return hashlib.md5(text.encode()).hexdigest()
        elif type == "SHA1":
            return hashlib.sha1(text.encode()).hexdigest()
        elif type == "SHA256":
            return hashlib.sha256(text.encode()).hexdigest()
        elif type == "SHA512":
            return hashlib.sha512(text.encode()).hexdigest()
        return None
        

    results.append(basic_hash(password, hash_type))
    

    double = basic_hash(basic_hash(password, hash_type), hash_type)
    results.append(double)
    

    triple = basic_hash(basic_hash(basic_hash(password, hash_type), hash_type), hash_type)
    results.append(triple)
    

    quad = basic_hash(basic_hash(basic_hash(basic_hash(password, hash_type), hash_type), hash_type), hash_type)
    results.append(quad)
    

    quint = basic_hash(basic_hash(basic_hash(basic_hash(basic_hash(password, hash_type), hash_type), hash_type), hash_type), hash_type)
    results.append(quint)
    
    if salt:
   
        results.extend([
            basic_hash(salt + password, hash_type),             
            basic_hash(password + salt, hash_type),             
            basic_hash(salt + password + salt, hash_type),       
            basic_hash(password + salt + password, hash_type),   
            basic_hash(salt + basic_hash(password, hash_type), hash_type), 
            basic_hash(salt + basic_hash(password, hash_type) + salt, hash_type),  
            basic_hash(salt + basic_hash(salt + password, hash_type), hash_type), 
            basic_hash(salt + basic_hash(password + salt, hash_type), hash_type), 
            basic_hash(salt + basic_hash(basic_hash(password, hash_type) + salt, hash_type), hash_type) 
        ])
    
    return results

def brute_force_hash(hash_input, hash_type, min_len=1, max_len=8):
    """
    Tenta quebrar o hash usando força bruta paralela com múltiplas técnicas
    """
    import hashlib
    from string import ascii_letters, digits, punctuation
    from itertools import product
    import threading
    import multiprocessing
    import queue
    import time


    chars = ascii_letters + digits + ".,;*@#$%&!@"
    

    result_queue = queue.Queue()
    hash_queue = queue.Queue()
    
    def worker(start_len, end_len, target_hash, salt=None):
        """Thread worker que testa combinações"""
        for length in range(start_len, end_len + 1):
            print(f"\n🔍 Testando senhas de tamanho {length}...")
            
    
            for guess in product(chars, repeat=length):
                password = ''.join(guess)
                
           
                variations = calculate_hash_variations(password, hash_type, salt)
                for hash_value in variations:
                    if hash_value and hash_value.lower() == target_hash.lower():
                        result_queue.put((password, hash_value))
                        return
                    

    num_threads = multiprocessing.cpu_count() * 2
    chunk_size = (max_len - min_len + 1) // num_threads
    
    print(f"\n⚡ Iniciando força bruta com {num_threads} threads...")
    print(f"🔍 Testando senhas de {min_len} a {max_len} caracteres")
    print(f"📝 Caracteres possíveis: {len(chars)}")
    
    threads = []
    start_time = time.time()
    

    salts_to_try = ["", "admin", "salt", "123", "password"]
    

    for salt in salts_to_try:
        for i in range(num_threads):
            start = min_len + (i * chunk_size)
            end = start + chunk_size - 1 if i < num_threads - 1 else max_len
            
            t = threading.Thread(
                target=worker,
                args=(start, end, hash_input, salt)
            )
            threads.append(t)
            t.start()
    

    try:
        password, found_hash = result_queue.get(timeout=300) 
        print(f"\n✅ Senha encontrada em {time.time() - start_time:.2f} segundos!")
        print(f"🔑 Hash: {hash_input}")
        print(f"📝 Senha: {password}")
        print(f"🔍 Método: {found_hash}")
        return True, password
    except queue.Empty:
        print("\n⚠️ Timeout: Nenhuma senha encontrada em 5 minutos")
        return False, None
    finally:

        for t in threads:
            t.join(0.1)
    
    return False, None

def john_attack(hash_file):
    """
    Tenta quebrar hashes usando várias técnicas
    """

    with open(hash_file, "r") as f:
        hash_input = f.readline().strip()
    

    hash_type = detect_hash_type(hash_input)
    print(f"\n🔍 Tipo de hash detectado: {hash_type}")
    
    if hash_type in ["MD5", "SHA1", "SHA256", "SHA512"]:

        print("\n1️⃣ Tentando com wordlists comuns...")
        found, password = try_common_passwords(hash_input, hash_type)
        if found:
            return True
            

        print("\n2️⃣ Tentando força bruta avançada...")
        found, password = brute_force_hash(hash_input, hash_type, min_len=1, max_len=8)
        if found:
            return True
            

        print("\n3️⃣ Tentando John the Ripper...")
        try:
            command = ["john", "--format=raw-" + hash_type.lower(), hash_file]
            subprocess.run(command, capture_output=True, text=True)
            
            show_command = ["john", "--show", hash_file]
            result = subprocess.run(show_command, capture_output=True, text=True)
            if "password hashes cracked" in result.stdout:
                print("\n🔑 Senhas encontradas pelo John:")
                print(result.stdout)
                return True
                    
        except Exception as e:
            print(f"\n⚠️ Erro ao executar John: {str(e)}")
    
    else:
        print(f"\n⚠️ Tipo de hash {hash_type} não suportado para quebra direta.")
        print("Tentando com John the Ripper...")
        
        try:
            command = ["john", hash_file]
            subprocess.run(command)
            show_command = ["john", "--show", hash_file]
            subprocess.run(show_command)
        except Exception as e:
            print(f"\n❌ Erro ao executar John: {str(e)}")
    
    print("\n⚠️ Não foi possível quebrar o hash.")

def run():
    """
    Menu interativo para seleção do serviço de bruteforce.
    """
    print("\n🔐 Bruteforce de Senhas")
    print("=" * 50)
    print("\nEste módulo permite realizar ataques de força bruta em diferentes serviços.")
    
    print("\n🔐 Serviços Disponíveis:")
    print("\n1. SSH (Secure Shell)")
    print("   - Tenta acessar servidores SSH remotos")
    print("   - O SSH é um protocolo seguro usado para administração remota")
    print("   - Requer que o alvo tenha a porta 22 aberta")
    
    print("\n2. FTP (File Transfer Protocol)")
    print("   - Tenta acessar servidores FTP para upload e download de arquivos")
    print("   - Requer que o alvo tenha a porta 21 aberta")
    
    print("\n3. MySQL (Banco de Dados)")
    print("   - Testa senhas fracas para acessar bancos de dados MySQL")
    print("   - Requer que o alvo tenha a porta 3306 aberta")
    
    print("\n4. John the Ripper (Quebra de Hashes)")
    print("   - Quebra hashes de senhas criptografadas")
    print("   - Suporta MD5, SHA1, NTLM, entre outros")
    print("   - Aceita arquivo com hashes ou hash direto")
    
    print("\n0. Voltar ao menu principal")

    choice = input("\nEscolha uma opção (0-4): ")

    if choice == "0":
        return
        
    if choice not in ["1", "2", "3", "4"]:
        print("\n❌ Opção inválida! Tente novamente.")
        return
        

    if choice == "4":
        print("\n📌 John the Ripper - Quebra de Hashes")
        print("   - Detecta automaticamente o tipo do hash")
        print("   - Suporta MD5, SHA1, SHA256, SHA512, NTLM, MySQL, bcrypt")
        print("   - Você pode fornecer um arquivo com hashes (um por linha)")
        print("   - Ou digitar o hash diretamente")
        print("   - Exemplo de hash MD5: 5f4dcc3b5aa765d61d8327deb882cf99")
        
        print("\nComo deseja fornecer o hash?")
        print("1. Digitar o hash")
        print("2. Fornecer arquivo")
        
        hash_choice = input("\nEscolha uma opção (1-2): ")
        
        if hash_choice == "1":
            hash_input = input("\n🔑 Digite o hash: ").strip()
            if not hash_input:
                print("❌ Hash não pode estar vazio!")
                return
                
     
            temp_dir = os.path.join(OUTPUT_DIR, "temp")
            os.makedirs(temp_dir, exist_ok=True)
            hash_file = os.path.join(temp_dir, "hash_to_crack.txt")
            
            with open(hash_file, "w") as f:
                f.write(hash_input + "\n")
                
        elif hash_choice == "2":
            hash_file = input("\n📄 Caminho do arquivo com hashes: ").strip()
            if not os.path.exists(hash_file):
                print("❌ Arquivo não encontrado!")
                return
        else:
            print("❌ Opção inválida!")
            return
            
    
        john_attack(hash_file)
        return
        
   
    service_map = {
        "1": "ssh",
        "2": "ftp",
        "3": "mysql"
    }
    service = service_map[choice]
    

    print(f"\n📌 Digite o alvo para {service.upper()}:")
    if service == "ssh":
        print("   - Formato: hostname ou IP (ex: exemplo.com ou 192.168.1.1)")
        print("   - Porta padrão: 22")
    elif service == "ftp":
        print("   - Formato: hostname ou IP")
        print("   - Porta padrão: 21")
    elif service == "mysql":
        print("   - Formato: hostname ou IP")
        print("   - Porta padrão: 3306")
        
    target = input("\n🎯 Alvo: ")
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return

    domain_path = create_domain_structure(target)
    hydra_attack(target, service, domain_path)
