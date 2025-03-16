import os
import json
import subprocess
import platform
import shutil
import re

CONFIG_FILE = "config.json"
SECLISTS_PATH = os.path.join(os.getcwd(), "SecLists")  # Sempre dentro da pasta do Pyopoy
OUTPUT_DIR = os.path.join(os.getcwd(), "results")
LOG_FILE = os.path.join(os.getcwd(), "pyopoy.log")

# Versão mínima do Go necessária
MIN_GO_VERSION = (1, 21)

# Lista de ferramentas necessárias
TOOLS_REQUIRED = {
    "subfinder": {
        "install_cmd": "GO111MODULE=on go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        "package": None,
        "min_go_version": (1, 19)
    },
    "chaos": {
        "install_cmd": "GO111MODULE=on go install -v github.com/projectdiscovery/chaos-client/cmd/chaos@latest",
        "package": None,
        "min_go_version": (1, 19)
    },
    "amass": {
        "install_cmd": "GO111MODULE=on go install -v github.com/owasp-amass/amass/v4/...@master",
        "package": None,
        "min_go_version": (1, 19)
    },
    "findomain": {
        "install_cmd": "curl -LO https://github.com/findomain/findomain/releases/latest/download/findomain-linux && chmod +x findomain-linux && sudo mv findomain-linux /usr/bin/findomain",
        "package": None,
        "min_go_version": None
    },
    "wfuzz": {
        "install_cmd": None,
        "package": "wfuzz",
        "min_go_version": None
    },
    "gobuster": {
        "install_cmd": "GO111MODULE=on go install github.com/OJ/gobuster/v3@latest",
        "package": None,
        "min_go_version": (1, 19)
    },
    "ffuf": {
        "install_cmd": "GO111MODULE=on go install github.com/ffuf/ffuf@latest",
        "package": None,
        "min_go_version": (1, 19)
    },
    "hydra": {
        "install_cmd": None,
        "package": "hydra",
        "min_go_version": None
    },
    "john": {
        "install_cmd": None,
        "package": "john",
        "min_go_version": None
    },
    "nmap": {
        "install_cmd": None,
        "package": "nmap",
        "min_go_version": None
    },
    "sqlmap": {
        "install_cmd": None,
        "package": "sqlmap",
        "min_go_version": None
    },
    "nikto": {
        "install_cmd": None,
        "package": "nikto",
        "min_go_version": None
    },
    "metabigor": {
        "install_cmd": "GO111MODULE=on go install github.com/j3ssie/metabigor@latest",
        "package": None,
        "min_go_version": (1, 19)
    },
    "git": {
        "install_cmd": None,
        "package": "git",
        "min_go_version": None
    },
    "go": {
        "install_cmd": None,
        "package": "golang",
        "min_go_version": None
    }
}

# Criar configuração padrão se não existir
def create_config():
    if not os.path.exists(CONFIG_FILE):
        print("⚙️ Criando arquivo de configuração padrão...")
        default_config = {
            "seclists_path": SECLISTS_PATH,
            "output_directory": OUTPUT_DIR,
            "log_file": LOG_FILE
        }
        with open(CONFIG_FILE, "w") as f:
            json.dump(default_config, f, indent=4)

# Detecta o sistema operacional
def get_os():
    return platform.system().lower()

# Verifica quais ferramentas estão instaladas
def check_installed_tools():
    installed = []
    missing = []
    
    print("\n🔍 Verificando ferramentas instaladas...")
    
    for tool in TOOLS_REQUIRED.keys():
        if shutil.which(tool):
            installed.append(tool)
        else:
            missing.append(tool)
    
    print("\n✅ Ferramentas instaladas:")
    for tool in installed:
        print(f"  ├─ {tool}")
    
    if missing:
        print("\n❌ Ferramentas faltando:")
        for tool in missing:
            print(f"  ├─ {tool}")
    
    return installed, missing

# Instala pacotes via gerenciador de pacotes
def install_packages(packages):
    os_name = get_os()
    if os_name == "linux":
        cmd = f"sudo apt update && sudo apt install -y {' '.join(packages)}"
    elif os_name == "darwin":
        cmd = f"brew install {' '.join(packages)}"
    else:
        return False
    
    try:
        subprocess.run(cmd, shell=True, check=True)
        return True
    except:
        return False

# Função para verificar a versão do Go
def get_go_version():
    try:
        output = subprocess.check_output(["go", "version"], text=True)
        version_match = re.search(r"go(\d+\.\d+)", output)
        if version_match:
            version_str = version_match.group(1)
            major, minor = map(int, version_str.split("."))
            return (major, minor)
    except:
        return None
    return None

# Função para atualizar o Go para a versão mais recente
def update_go():
    os_name = get_os()
    print("\n📦 Atualizando Go para a versão mais recente...")
    
    try:
        if os_name == "linux":
            print("\nPasso 1: Verificando versão atual do Go...")
            try:
                current_version = subprocess.check_output(["go", "version"], text=True)
                print(f"Versão atual: {current_version.strip()}")
            except:
                print("Go não encontrado ou não instalado")
            
            print("\nPasso 2: Removendo versão antiga do Go...")
            subprocess.run("sudo rm -rvf /usr/local/go", shell=True, check=True)
            
            print("\nBaixando Go 1.21.6...")
            subprocess.run("""
                curl -LO https://go.dev/dl/go1.21.6.linux-amd64.tar.gz && \
                sudo tar -xvf go1.21.6.linux-amd64.tar.gz -C /usr/local && \
                rm go1.21.6.linux-amd64.tar.gz
            """, shell=True, check=True)
            
            print("\nPasso 3: Configurando ambiente Go...")
            # Configurar .bashrc
            home = os.path.expanduser("~")
            bashrc_path = os.path.join(home, ".bashrc")
            
            # Ler conteúdo atual
            with open(bashrc_path, "r") as f:
                content = f.read()
            
            # Remover configurações antigas do Go
            content = re.sub(r"export GO(ROOT|PATH)=.*\n?", "", content)
            content = re.sub(r"export PATH=.*go/bin.*\n?", "", content)
            
            # Adicionar novas configurações exatamente como especificado
            go_config = """
# Go Environment Configuration
export GOROOT=/usr/local/go
export GOPATH=$HOME/go
export PATH=$GOPATH/bin:$GOROOT/bin:$PATH
"""
            with open(bashrc_path, "w") as f:
                f.write(content + go_config)
            
            print("\n✅ Go instalado e configurado com sucesso!")
            print("\n⚠️ IMPORTANTE: Execute estes comandos para ativar o Go:")
            print("\n1. Atualize suas variáveis de ambiente:")
            print("source ~/.bashrc")
            print("\n2. Verifique a instalação:")
            print("go version")
            print("Deve mostrar: go version go1.21.6 linux/amd64")
            print("\n3. Se a versão estiver correta, execute:")
            print("cd /mnt/e/pyopoy")
            print("python3 pyopoy.py")
            print("\n❌ O programa será encerrado agora. Execute os comandos acima.")
            exit(0)
        elif os_name == "darwin":
            subprocess.run("brew upgrade go", shell=True, check=True)
            print("\n✅ Go atualizado com sucesso!")
            print("\n⚠️ ATENÇÃO: Execute os seguintes comandos para ativar o Go imediatamente:")
            print("source ~/.zshrc # ou source ~/.bash_profile")
            print("go version # para verificar a versão")
            print("\n📝 Depois execute:")
            print("cd $WORKSPACE_DIR # navegue até a pasta do projeto")
            print("python3 pyopoy.py")
            print("E escolha a opção 12 novamente.")
            print("\n❌ O programa será encerrado agora. Execute os comandos acima e tente novamente.")
            exit(0)
        else:
            print("\n⚠️ Atualização automática do Go não suportada no Windows.")
            print("Por favor, baixe e instale a versão mais recente em: https://go.dev/dl/")
            return False
    except Exception as e:
        print(f"\n❌ Erro ao atualizar Go: {str(e)}")
        return False

# Verifica se a versão do Go é adequada para a ferramenta
def check_go_version_for_tool(tool):
    if not TOOLS_REQUIRED[tool]["min_go_version"]:
        return True
        
    current_version = get_go_version()
    if not current_version:
        return False
        
    return current_version >= TOOLS_REQUIRED[tool]["min_go_version"]

# Instala as ferramentas necessárias
def install_tools():
    os_name = get_os()
    print("\n🔧 Verificando e instalando ferramentas necessárias...")
    
    # Primeiro verifica a versão do Go
    go_version = get_go_version()
    if not go_version or go_version < MIN_GO_VERSION:
        print(f"\n⚠️ Versão do Go ({'.'.join(map(str, go_version)) if go_version else 'não instalado'}) é muito antiga.")
        print(f"Versão mínima requerida: {'.'.join(map(str, MIN_GO_VERSION))}")
        update_go()  # Removido o if pois agora a função exit() é chamada dentro de update_go()
        # O código não chegará aqui se o Go for atualizado, pois update_go() fará exit()
    
    # Verifica quais ferramentas estão faltando
    installed, missing = check_installed_tools()
    
    if not missing:
        print("\n✅ Todas as ferramentas já estão instaladas!")
        return
    
    # Separa ferramentas que podem ser instaladas via pacote
    packages_to_install = []
    for tool in missing:
        if TOOLS_REQUIRED[tool]["package"]:
            packages_to_install.append(TOOLS_REQUIRED[tool]["package"])
    
    # Instala pacotes via gerenciador de pacotes
    if packages_to_install:
        print(f"\n📦 Instalando pacotes: {', '.join(packages_to_install)}")
        if install_packages(packages_to_install):
            print("✅ Pacotes instalados com sucesso!")
        else:
            print("❌ Erro ao instalar alguns pacotes")
    
    # Instala ferramentas que precisam de comandos específicos
    for tool in missing:
        if TOOLS_REQUIRED[tool]["install_cmd"]:
            # Verifica se a versão do Go é adequada para a ferramenta
            if TOOLS_REQUIRED[tool]["min_go_version"] and not check_go_version_for_tool(tool):
                print(f"\n⚠️ Pulando instalação de {tool} - requer Go {'.'.join(map(str, TOOLS_REQUIRED[tool]['min_go_version']))} ou superior")
                continue
                
            print(f"\n🔧 Instalando {tool}...")
            try:
                subprocess.run(TOOLS_REQUIRED[tool]["install_cmd"], shell=True, check=True)
                print(f"✅ {tool} instalado com sucesso!")
            except subprocess.CalledProcessError as e:
                print(f"❌ Erro ao instalar {tool}: {str(e)}")
            except Exception as e:
                print(f"❌ Erro inesperado ao instalar {tool}: {str(e)}")
    
    if os_name == "windows":
        print("\n⚠️ No Windows, algumas ferramentas precisam ser instaladas manualmente no WSL:")
        for tool in missing:
            if TOOLS_REQUIRED[tool]["install_cmd"]:
                print(f"🔹 {tool}: {TOOLS_REQUIRED[tool]['install_cmd']}")
            elif TOOLS_REQUIRED[tool]["package"]:
                print(f"🔹 {tool}: sudo apt install -y {TOOLS_REQUIRED[tool]['package']}")
    
    # Verifica novamente após a instalação
    print("\n🔍 Verificando instalação...")
    check_installed_tools()

# Baixa a SecLists dentro do diretório do Pyopoy antes de qualquer outra coisa
def install_seclists():
    # Verifica se a pasta da SecLists existe
    if os.path.exists(SECLISTS_PATH):
        # Verifica se a pasta "Discovery/Web-Content/api" tem arquivos dentro
        test_path = os.path.join(SECLISTS_PATH, "Discovery/Web-Content/api")
        if os.path.exists(test_path) and len(os.listdir(test_path)) > 0:
            print(f"✅ SecLists já está instalada corretamente em {SECLISTS_PATH}")
            return
        else:
            print("⚠️ A SecLists está incompleta! Baixando novamente...")

            # Deleta a pasta corrompida antes de baixar
            subprocess.run(f"rm -rf {SECLISTS_PATH}", shell=True)

    # Clona corretamente a SecLists com `--depth 1` para evitar falhas
    print("\n📥 SecLists não encontrada! Baixando automaticamente...")
    try:
        subprocess.run(
            f"git clone --depth 1 https://github.com/danielmiessler/SecLists {SECLISTS_PATH}",
            shell=True,
            check=True
        )
        print(f"✅ SecLists baixada corretamente em {SECLISTS_PATH}")

        # Atualiza o config.json com o caminho correto
        update_config("seclists_path", SECLISTS_PATH)

    except subprocess.CalledProcessError:
        print("\n❌ Erro ao baixar a SecLists! Verifique sua conexão e tente novamente.")
        exit(1)


# Atualiza o config.json automaticamente
def update_config(key, value):
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
    else:
        config = {}

    config[key] = value

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

# Configuração automática
def setup():
    print("\n🔧 Configurando Pyopoy automaticamente...")

    create_config()  # Garante que o config.json exista antes de qualquer coisa
    install_seclists()  # Baixa a SecLists primeiro
    install_tools()  # Só então instala as ferramentas necessárias

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("\n✅ Configuração completa! Agora você pode rodar `python3 pyopoy.py`.")

if __name__ == "__main__":
    setup()
