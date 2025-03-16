import os
import subprocess
import json
import re
import requests
from urllib.parse import urlparse
from pathlib import Path
from modules.utils import create_domain_structure, install_tools, update_config
from datetime import datetime

# Tenta importar as dependências
try:
    import git
    from tqdm import tqdm
except ImportError:
    print("\n⚙️ Instalando dependências necessárias...")
    install_tools()
    import git
    from tqdm import tqdm

with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]
OSINT_BRAZUCA_PATH = config.get("osint_brazuca_path", os.path.join(os.getcwd(), "osint-brazuca-regex"))
REGEX_FILE = os.path.join(OSINT_BRAZUCA_PATH, "osint-brazuca-regex.json")

# Dicionário que armazena os padrões carregados
PATTERNS = {}

def setup_osint_brazuca():
    """
    Configura o repositório OSINT Brazuca Regex
    """
    try:
        # Se o diretório não existe, clona o repositório
        if not os.path.exists(OSINT_BRAZUCA_PATH):
            print("\n📥 Clonando repositório OSINT Brazuca Regex...")
            git.Repo.clone_from(
                "https://github.com/osintbrazuca/osint-brazuca-regex.git",
                OSINT_BRAZUCA_PATH
            )
            print("✅ Repositório clonado com sucesso!")
            
            # Atualiza o config.json com o novo caminho
            update_config("osint_brazuca_path", OSINT_BRAZUCA_PATH)
        else:
            # Se existe, atualiza o repositório
            print("\n🔄 Atualizando repositório OSINT Brazuca Regex...")
            repo = git.Repo(OSINT_BRAZUCA_PATH)
            repo.remotes.origin.pull()
            print("✅ Repositório atualizado!")
            
        return True
    except Exception as e:
        print(f"❌ Erro ao configurar OSINT Brazuca Regex: {str(e)}")
        return False

def load_regex_patterns():
    """
    Carrega os padrões regex do arquivo JSON do OSINT Brazuca
    """
    # Garante que o repositório está configurado
    if not setup_osint_brazuca():
        print("⚠️ Não foi possível carregar os padrões do OSINT Brazuca.")
        return
        
    try:
        with open(REGEX_FILE, "r", encoding="utf-8") as f:
            patterns_dict = json.load(f)
            
        # Adiciona os padrões ao dicionário PATTERNS
        for category, pattern_list in patterns_dict.items():
            if isinstance(pattern_list, list) and len(pattern_list) > 0:
                # Corrige o padrão de IP para evitar warnings
                if category == "ip":
                    PATTERNS[category] = {
                        "pattern": r"(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)",
                        "description": pattern_list[0]["description"]
                    }
                # Adiciona padrão temporário para URLs até ser incorporado no OSINT Brazuca
                elif category == "url":
                    PATTERNS[category] = {
                        "pattern": r"(?:https?:\/\/)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}(?:\/[^\s]*)?|(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+(?:com|org|net|edu|gov|mil|biz|info|mobi|name|aero|asia|jobs|museum|br)(?:\/[^\s]*)?",
                        "description": "URLs e Subdomínios"
                    }
                else:
                    # Pega o primeiro padrão da lista (a maioria das categorias tem apenas um)
                    pattern_info = pattern_list[0]
                    PATTERNS[category] = {
                        "pattern": pattern_info["regex"],
                        "description": pattern_info["description"]
                    }
            elif isinstance(pattern_list, list) and len(pattern_list) > 1:
                # Para categorias com múltiplos padrões (como IE), combina todos em um único padrão
                patterns = [p["regex"] for p in pattern_list]
                description = " | ".join(p["description"] for p in pattern_list)
                PATTERNS[category] = {
                    "pattern": "|".join(f"({p})" for p in patterns),
                    "description": description
                }
                
        # Adiciona padrão de URL se não existir no OSINT Brazuca
        if "url" not in PATTERNS:
            PATTERNS["url"] = {
                "pattern": r"(?:https?:\/\/)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}(?:\/[^\s]*)?|(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+(?:com|org|net|edu|gov|mil|biz|info|mobi|name|aero|asia|jobs|museum|br)(?:\/[^\s]*)?",
                "description": "URLs e Subdomínios"
            }
    except Exception as e:
        print(f"❌ Erro ao carregar padrões: {str(e)}")

# Carrega os padrões regex
load_regex_patterns()

# Padrões adicionais que não estão no OSINT Brazuca
ADDITIONAL_PATTERNS = {
    "cameras": {
        "name": "Câmeras Online",
        "patterns": [
            r"rtsp://[a-zA-Z0-9:@.-]+",
            r"(?:https?://)?(?:[a-zA-Z0-9-]+\.)*(?:camerasdaer|daer)\.(?:com\.br|perkons\.com)[:/][^\s<>\"']{5,500}"
        ]
    },
    "secrets": {
        "name": "Segredos e Tokens",
        "patterns": [
            r"AKIA[0-9A-Z]{16}",  # AWS Keys
            r"AIza[0-9A-Za-z\-_]{35}",  # Google API
            r"-----BEGIN [A-Z]+ PRIVATE KEY-----",  # Private Keys
            r"gh[pousr]_[A-Za-z0-9]{36}",  # GitHub Tokens
            r"xox[baprs]-[0-9]{12}-[0-9]{12}-[0-9]{12}-[a-zA-Z0-9]{32}",  # Slack Tokens
            r"sk_live_[0-9a-zA-Z]{24}"  # Stripe Keys
        ]
    }
}

# Adiciona os padrões adicionais
for pattern_name, pattern_info in ADDITIONAL_PATTERNS.items():
    PATTERNS[pattern_name] = pattern_info

def normalize_path(target):
    """
    Normaliza o caminho do arquivo para funcionar em qualquer sistema
    """
    if target.startswith(('http://', 'https://')):
        return target
        
    # Remove aspas se existirem
    target = target.strip('"\'')
    
    # Converte caminho Windows para formato Unix
    if ':' in target:  # Detecta caminho Windows (ex: C:\...)
        # Pega a letra do drive
        drive = target[0].lower()
        # Remove a letra do drive e converte separadores
        path = target[2:].replace('\\', '/')
        # Monta o caminho no formato /mnt/letra/...
        target = f"/mnt/{drive}/{path}"
    
    # Substitui espaços e caracteres especiais
    target = Path(target).resolve().as_posix()
    
    return target

def download_url_content(url):
    """
    Baixa conteúdo de uma URL e salva em arquivo temporário
    """
    try:
        print(f"\n📥 Baixando conteúdo de {url}...")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Cria diretório temporário se não existir
        temp_dir = os.path.join(OUTPUT_DIR, "temp")
        os.makedirs(temp_dir, exist_ok=True)
        
        # Salva conteúdo em arquivo temporário
        filename = urlparse(url).path.split('/')[-1] or 'downloaded_content.txt'
        temp_file = os.path.join(temp_dir, filename)
        
        with open(temp_file, 'w', encoding='utf-8') as f:
            f.write(response.text)
            
        print(f"✅ Conteúdo baixado e salvo em: {temp_file}")
        return temp_file
        
    except Exception as e:
        print(f"❌ Erro ao baixar URL: {str(e)}")
        return None

def validate_target(target):
    """
    Valida e prepara o alvo para análise
    """
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return None
        
    try:
        # Se for URL
        if target.startswith(('http://', 'https://')):
            return download_url_content(target)
            
        # Remove aspas se existirem
        target = target.strip('"\'')
        
        # Converte caminhos Windows para formato Unix
        if '\\' in target or ':' in target:
            # Se começa com letra de drive (ex: C:\)
            if ':' in target:
                drive = target[0].lower()
                path = target[2:].replace('\\', '/')
                target = f"/mnt/{drive}/{path}"
            else:
                # Apenas converte separadores
                target = target.replace('\\', '/')
                
        # Remove barras duplicadas
        target = re.sub(r'/+', '/', target)
        
        # Se o caminho não começa com /, adiciona o caminho atual
        if not target.startswith('/'):
            target = os.path.join(os.getcwd(), target)
            
        # Verifica se o arquivo existe
        if not os.path.exists(target):
            print(f"❌ Arquivo não encontrado: {target}")
            print("💡 Dicas:")
            print("- Para arquivos Windows, use: C:\\caminho\\arquivo.txt")
            print("- Para arquivos Linux/WSL, use: /mnt/c/caminho/arquivo.txt")
            print("- Para URLs, use: http://exemplo.com/arquivo.txt")
            print(f"- Caminho tentado: {target}")
            return None
            
        return target
        
    except Exception as e:
        print(f"❌ Erro ao validar caminho: {str(e)}")
        return None

def search_patterns(target, output_dir=None, selected_patterns=None):
    """
    Procura por padrões no alvo especificado
    Args:
        target: URL ou caminho do arquivo local
        output_dir: Diretório para salvar os resultados
        selected_patterns: Lista de padrões específicos para buscar (opcional)
    """
    # Garante que os padrões estão carregados
    load_regex_patterns()
    
    # Se o target é uma URL, baixa o conteúdo
    if target.startswith(("http://", "https://")):
        try:
            response = requests.get(target)
            content = response.text
        except Exception as e:
            print(f"Erro ao baixar conteúdo da URL {target}: {str(e)}")
            return
    else:
        # Se é um arquivo local, lê o conteúdo
        try:
            with open(target, "r", encoding="utf-8") as f:
                content = f.read()
        except UnicodeDecodeError:
            try:
                with open(target, "r", encoding="latin-1") as f:
                    content = f.read()
            except Exception as e:
                print(f"Erro ao ler arquivo {target}: {str(e)}")
                return
        except Exception as e:
            print(f"Erro ao ler arquivo {target}: {str(e)}")
            return

    # Cria diretório para os resultados se necessário
    if output_dir:
        patterns_dir = os.path.join(output_dir, "patterns")
        os.makedirs(patterns_dir, exist_ok=True)
    
    # Dicionário para armazenar os resultados
    results = {}
    
    # Define quais padrões buscar
    patterns_to_search = selected_patterns if selected_patterns else PATTERNS.keys()
    
    # Procura por cada padrão
    for category in patterns_to_search:
        if category not in PATTERNS:
            continue
            
        pattern_info = PATTERNS[category]
        matches = set()  # Usa set para evitar duplicatas
        
        # Procura por matches usando regex
        try:
            pattern = re.compile(pattern_info["pattern"], re.IGNORECASE)
            found = pattern.findall(content)
            
            # Processa os matches encontrados
            if found:
                for match in found:
                    if isinstance(match, tuple):
                        # Se o match é uma tupla (grupos de captura), pega o primeiro grupo
                        match = match[0]
                    matches.add(match.strip())
                
                if matches:
                    results[category] = {
                        "description": pattern_info["description"],
                        "matches": list(matches)
                    }
                    
                    # Salva apenas os resultados do padrão solicitado
                    if output_dir:
                        output_file = os.path.join(patterns_dir, f"{category}.json")
                        try:
                            with open(output_file, "w", encoding="utf-8") as f:
                                json.dump(results[category], f, indent=4, ensure_ascii=False)
                            print(f"Resultados para {category} salvos em {output_file}")
                        except Exception as e:
                            print(f"Erro ao salvar resultados para {category}: {str(e)}")
                            
        except Exception as e:
            print(f"Erro ao procurar padrão {category}: {str(e)}")
            continue
    
    # Se não encontrou nenhum padrão
    if not results:
        print("Nenhum padrão encontrado.")
        return
    
    # Retorna os resultados
    return results

def search_secrets(target, output_dir):
    """
    Procura por segredos e padrões sensíveis no alvo especificado
    Args:
        target: URL ou caminho do arquivo local
        output_dir: Diretório para salvar os resultados
    """
    print("\n🔍 Iniciando busca por segredos e padrões sensíveis...")
    
    # Lista expandida de categorias sensíveis
    sensitive_patterns = [
        # Dados Pessoais
        "cpf", "cnpj", "rg", "cnh", "passaporte", "email", "telefone",
        
        # Dados Financeiros
        "bitcoin", "pixChave", "pixChaveRandom", "boleto", "cartaoCredito",
        
        # Documentos
        "renavam", "placaDetran", "cadastur", "crm", "ie",
        
        # Senhas e Tokens
        "verificacaoDeSenha", "secrets",
        
        # Outros Dados Sensíveis
        "ip", "ipv6", "macAddress"
    ]
    
    # Procura por todos os padrões
    results = search_patterns(target, output_dir)
    
    if not results:
        print("❌ Nenhum segredo ou padrão sensível encontrado.")
        return
        
    # Filtra apenas os padrões sensíveis
    sensitive_results = {
        category: data
        for category, data in results.items()
        if category in sensitive_patterns
    }
    
    if not sensitive_results:
        print("❌ Nenhum segredo ou padrão sensível encontrado.")
        return
        
    # Imprime um resumo dos resultados
    print("\n✅ Resumo dos padrões sensíveis encontrados:")
    print("=" * 50)
    for category, data in sensitive_results.items():
        print(f"\n📌 {data['description']}:")
        print(f"   Encontrados {len(data['matches'])} matches únicos")
        # Mostra alguns exemplos dos matches encontrados (limitado a 3)
        if len(data['matches']) > 0:
            print("   Exemplos:")
            for match in data['matches'][:3]:
                print(f"   - {match}")
    
    return sensitive_results

def search_all_patterns(target, output_dir):
    """
    Procura por todos os padrões disponíveis no alvo especificado
    Args:
        target: URL ou caminho do arquivo local
        output_dir: Diretório para salvar os resultados
    """
    print("\n🔍 Iniciando busca por todos os padrões...")
    
    # Procura por todos os padrões
    results = search_patterns(target, output_dir)
    
    if not results:
        print("❌ Nenhum padrão encontrado.")
        return
        
    # Imprime um resumo dos resultados
    print("\n✅ Resumo dos padrões encontrados:")
    print("=" * 50)
    for category, data in results.items():
        print(f"\n📌 {data['description']}:")
        print(f"   Encontrados {len(data['matches'])} matches únicos")
    
    return results

def run():
    """
    Função principal que executa o módulo de pattern matching
    """
    print("\n🔍 Pattern Matching")
    print("=" * 50)
    print("\nEscolha uma opção:")
    print("1. Procurar por segredos e padrões sensíveis")
    print("2. Procurar por todos os padrões")
    print("3. Voltar ao menu principal")
    
    try:
        option = input("\nOpção: ").strip()
        
        if option not in ["1", "2", "3"]:
            print("❌ Opção inválida!")
            return
            
        if option == "3":
            return
            
        if option == "1":
            # Lista todos os padrões disponíveis individualmente
            print("\nEscolha o padrão específico para buscar:")
            patterns_menu = {
                # Dados Pessoais
                "1": ("CPF", ["cpf"]),
                "2": ("CNPJ", ["cnpj"]),
                "3": ("RG", ["rg"]),
                "4": ("CNH", ["cnh"]),
                "5": ("Passaporte", ["passaporte"]),
                "6": ("Email", ["email"]),
                "7": ("Telefone", ["telefone"]),
                "8": ("RNE", ["rne"]),
                "9": ("CPF ou CNPJ", ["cnpjOuCpf"]),
                
                # Dados Financeiros
                "10": ("Bitcoin", ["bitcoin"]),
                "11": ("Chave PIX", ["pixChave"]),
                "12": ("Chave PIX Aleatória", ["pixChaveRandom"]),
                "13": ("Boleto", ["boleto"]),
                
                # Documentos
                "14": ("Renavam", ["renavam"]),
                "15": ("Placa DETRAN", ["placaDetran"]),
                "16": ("CADASTUR", ["cadastur"]),
                "17": ("CRM", ["crm"]),
                "18": ("Inscrição Estadual", ["ie"]),
                "19": ("Processo CNJ", ["processoCnj"]),
                
                # Senhas e Tokens
                "20": ("Tokens e Chaves de API", ["secrets"]),
                "21": ("Validação de Senha", ["verificacaoDeSenha"]),
                "22": ("UUID", ["UUID"]),
                
                # Endereços e Localização
                "23": ("CEP", ["cep"]),
                "24": ("Número de Endereço", ["numeroDeEndereco"]),
                "25": ("Sigla UF", ["siglaUF"]),
                "26": ("Endereço IP", ["ip"]),
                "27": ("IPv6", ["ipv6"]),
                "28": ("MAC Address", ["macAddress"]),
                "29": ("URL", ["url"]),
                
                # Data e Hora
                "30": ("Data", ["data"]),
                "31": ("Hora (12h)", ["hora12"]),
                "32": ("Hora (24h)", ["hora24"]),
                
                # Rastreamento
                "33": ("Código Correios", ["correios"]),
                
                # Todos
                "34": ("TODOS os padrões sensíveis", None)
            }
            
            # Mostra as opções organizadas por categoria
            print("\n📋 Dados Pessoais:")
            for i in range(1, 10):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n💰 Dados Financeiros:")
            for i in range(10, 14):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n📄 Documentos:")
            for i in range(14, 20):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n🔑 Senhas e Tokens:")
            for i in range(20, 23):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n📍 Endereços e Localização:")
            for i in range(23, 30):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n🕒 Data e Hora:")
            for i in range(30, 33):
                print(f"{i}. {patterns_menu[str(i)][0]}")
                
            print("\n📦 Rastreamento:")
            print(f"33. {patterns_menu['33'][0]}")
                
            print("\n📌 Opção Especial:")
            print(f"34. {patterns_menu['34'][0]}")
            
            sub_option = input("\nOpção: ").strip()
            if sub_option not in patterns_menu:
                print("❌ Opção inválida!")
                return
                
            selected_patterns = patterns_menu[sub_option][1]
            pattern_name = patterns_menu[sub_option][0]
            
        # Solicita o alvo
        print("\nInforme o alvo (URL ou caminho do arquivo):")
        target = input().strip()
        
        if not target:
            print("❌ Alvo não informado!")
            return
            
        # Valida e normaliza o caminho
        target = validate_target(target)
        if not target:
            return
            
        # Solicita o nome da pasta para salvar os resultados
        print("\nInforme o nome da pasta para salvar os resultados (será criada dentro de results):")
        folder_name = input().strip()
        
        if not folder_name:
            print("❌ Nome da pasta não informado!")
            return
            
        # Cria estrutura de diretórios
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if option == "1":
            scan_type = pattern_name.lower().replace(" ", "_")
        else:
            scan_type = "todos_padroes"
            
        # Cria o caminho dentro de results com a pasta informada
        output_dir = os.path.join("results", folder_name, f"{scan_type}_{timestamp}")
        os.makedirs(output_dir, exist_ok=True)
        print(f"\n📁 Resultados serão salvos em: {output_dir}")
        
        # Executa a opção escolhida
        if option == "1":
            if selected_patterns is None:
                search_secrets(target, output_dir)  # Busca todos os padrões sensíveis
            else:
                # Busca apenas os padrões selecionados
                results = search_patterns(target, output_dir, selected_patterns)
                if results:
                    filtered_results = {
                        category: data
                        for category, data in results.items()
                        if category in selected_patterns
                    }
                    if filtered_results:
                        print(f"\n✅ Resultados da busca por {pattern_name}:")
                        print("=" * 50)
                        for category, data in filtered_results.items():
                            print(f"\n📌 {data['description']}:")
                            print(f"   Encontrados {len(data['matches'])} matches únicos")
                            if len(data['matches']) > 0:
                                print("   Exemplos:")
                                for match in data['matches'][:3]:
                                    print(f"   - {match}")
                    else:
                        print(f"❌ Nenhum {pattern_name} encontrado.")
        else:
            search_all_patterns(target, output_dir)
            
    except KeyboardInterrupt:
        print("\n\n⚠️ Operação cancelada pelo usuário.")
    except Exception as e:
        print(f"\n❌ Erro: {str(e)}")
