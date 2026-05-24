# 🛠️ Pyopoy - CLI para Automação de Bug Bounty 🚀

![Pyopoy](https://img.shields.io/badge/BugBounty-Automation-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Python](https://img.shields.io/badge/Python-3.8%2B-yellow)
![Go](https://img.shields.io/badge/Go-1.21%2B-orange)

Pyopoy é uma **ferramenta de linha de comando (CLI)** desenvolvida para **automatizar testes de segurança**, **enumeração**, **fuzzing**, **bruteforce**, **busca por padrões**, **payload testing** e muito mais. Ela utiliza uma combinação das melhores ferramentas open-source disponíveis, garantindo uma abordagem eficaz para **pentesters** e **bug hunters**.

## 🎯 **Recursos Principais**
- ✅ Enumeração de subdomínios e APIs
- ✅ Testes de fuzzing e wordlists
- ✅ Bruteforce de senhas e usernames
- ✅ Busca por padrões específicos
- ✅ Testes de payloads para vulnerabilidades
- ✅ Web Shells para pentesters
- ✅ Automação com relatórios detalhados

## 📜 **Índice**
- [📥 Instalação](#-instalação)
- [🚀 Como Usar](#-como-usar)
- [📂 Estrutura do Projeto](#-estrutura-do-projeto)
- [🔧 Funcionalidades](#-funcionalidades)
- [📊 Exemplo de Resultados](#-exemplo-de-resultados)
- [📖 Contribuindo](#-contribuindo)
- [📜 Licença](#-licença)
- [🙏 Agradecimentos](#-agradecimentos)

---

## 📥 **Instalação**

### 🔹 **Passo 1: Clone o repositório**
```bash
git clone https://github.com/lucasdonordeste/Pyopoy.git
cd pyopoy
```

### 🔹 **Passo 2: Crie o ambiente e instale as dependências Python**
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
(No Windows: `python -m venv .venv` e `.venv\Scripts\pip install -r requirements.txt`.)

### 🔹 **Passo 3: Instale as ferramentas externas (opcional, na 1ª vez)**
```bash
.venv/bin/python pyopoy.py setup
```
Isso instala as ferramentas de segurança (subfinder, ffuf, hydra...), baixa a SecLists e o
OSINT Brazuca Regex, e configura o alias. Multiplataforma (apt/brew/winget). Você também pode
fazer isso depois pela opção **Config / Instalar** dentro do menu.

> ✅ **Multiplataforma:** roda em macOS, Windows e Linux. Ferramentas externas ausentes são
> detectadas e degradam com mensagem clara — o app nunca quebra por causa disso.

### 🔹 **O que a instalação faz?**
- Instala e configura o Go na versão mais recente
- Instala todas as ferramentas necessárias
- Baixa a SecLists para wordlists
- Configura um alias global para fácil acesso
- Cria diretórios necessários para resultados

### 🔹 **Ferramentas instaladas**
- subfinder
- chaos
- amass
- findomain
- wfuzz
- gobuster
- ffuf
- hydra
- john
- nmap
- sqlmap
- nikto
- metabigor
- e outras...

### 🔹 **Configuração Manual (Se necessário)**
Se precisar configurar manualmente, siga estes passos:

1. Instale o Go:
```bash
sudo rm -rvf /usr/local/go
curl -LO https://go.dev/dl/go1.21.6.linux-amd64.tar.gz
sudo tar -xvf go1.21.6.linux-amd64.tar.gz -C /usr/local
rm go1.21.6.linux-amd64.tar.gz
```

2. Configure o ambiente Go:
```bash
echo 'export GOROOT=/usr/local/go' >> ~/.bashrc
echo 'export GOPATH=$HOME/go' >> ~/.bashrc
echo 'export PATH=$GOPATH/bin:$GOROOT/bin:$PATH' >> ~/.bashrc
source ~/.bashrc
```

3. Verifique a instalação:
```bash
go version  # Deve mostrar: go version go1.21.6 linux/amd64
```

4. Configure o alias do Pyopoy:
```bash
echo "alias pyopoy='cd /caminho/para/pyopoy && python3 pyopoy.py'" >> ~/.bashrc
source ~/.bashrc
```

## 🚨 **Solução de Problemas**

Se encontrar problemas com o Go após a instalação:

1. Verifique se o Go está no PATH:
```bash
which go
```

2. Se necessário, recarregue o ambiente:
```bash
source ~/.bashrc
```

3. Limpe o cache do shell:
```bash
hash -r
```

4. Se ainda houver problemas, adicione manualmente ao PATH:
```bash
export PATH=/usr/local/go/bin:$PATH
```

## 📝 **Uso**

Após a instalação, você pode usar o Pyopoy de duas formas:

1. Comando global (recomendado):
```bash
pyopoy
```

2. Manualmente do diretório do projeto:
```bash
cd /caminho/para/pyopoy
python3 pyopoy.py
```

---

## 🚀 **Três formas de usar**

O Pyopoy tem um núcleo compartilhado (`core/`) consumido por três interfaces:

### 1. CLI interativa (Rich)
```bash
.venv/bin/python pyopoy.py
```
Menu em duas colunas:
```plaintext
 1  🕵  Enumeração        8  🤖 IA / LLM
 2  📂 Fuzzing            9  🛠  Misc
 3  🔑 Bruteforce        10  ⚙  Modo Automático
 4  👤 Usernames         11  📊 Relatório
 5  🔍 Padrões           12  ✨ Dashboard Web
 6  🧬 Payloads          13  🔧 Config / Instalar
 7  🐚 Web Shells         0  Sair
```

### 2. Dashboard web local
```bash
.venv/bin/python pyopoy.py web
```
Abre `http://127.0.0.1:8765` (somente loopback) com barra lateral, explorador de resultados,
geradores e **streaming dos logs ao vivo** no navegador (SSE).

### 3. Servidor MCP (Cursor, Claude Desktop, Claude local…)
```bash
.venv/bin/python pyopoy.py mcp
```
Expõe as operações como *tools* MCP. Snippets de configuração para Cursor e Claude Desktop
(incl. Windows) estão em [`mcp_server/README.md`](mcp_server/README.md).

## 🤖 **Integração com LLM (OpenAI / Claude / Gemini)**

Defina a chave do provedor que for usar (suporta arquivo `.env`):
```bash
export ANTHROPIC_API_KEY=...   # ou OPENAI_API_KEY / GEMINI_API_KEY
```
O provedor padrão e os modelos ficam em `config.json` (bloco `llm`). Capacidades: analisar
resultados de scans, assistente interativo, gerar payloads/wordlists e relatórios em linguagem
natural — disponíveis na CLI (opção **IA / LLM**), no dashboard e via MCP.

---

## 📂 **Estrutura do Projeto**
```plaintext
pyopoy/
├── pyopoy.py              # ponto de entrada (CLI + subcomandos web/mcp/setup)
├── requirements.txt
├── CONTRACT.md            # contrato compartilhado entre todas as interfaces
├── core/                  # núcleo: config, console (Rich+sinks), shell seguro,
│   │                      #         paths, results, system, tools, setup
│   └── ...
├── modules/               # funcionalidades (cada uma com run() + funções estáveis)
│   ├── discovery.py  fuzzing.py  passwords.py  usernames.py
│   ├── pattern_matching.py  payloads.py  web_shells.py
│   ├── miscellaneous.py  report.py  auto.py  ai_security.py
├── llm/                   # provedores (OpenAI/Claude/Gemini) + analyze/assistant/
│   └── ...                #   generate/report
├── web/                   # dashboard FastAPI + frontend (static/)
│   └── ...
└── mcp_server/            # servidor MCP (stdio) + README com configs
    └── ...
```

---

## 🔧 **Funcionalidades**
### 🕵️ **1. Enumeração**
- Subdomínios
- APIs
- Servidores
- ASN

### 📂 **2. Fuzzing**
- Crawler de endpoints ocultos
- Descoberta de parâmetros vulneráveis

### 🔑 **3. Bruteforce**
- Senhas
- Usernames

### 🧬 **4. Teste de Payloads**
- SQL Injection
- XSS
- LFI/RFI
- RCE

### 🔍 **5. Busca por Padrões**
- Identificação de credenciais expostas
- Busca de padrões vulneráveis

---

## 📊 **Exemplo de Resultados**
Os resultados são armazenados de forma organizada em:
```plaintext
results/
├── dominio.com/
│   ├── enumeração/
│   │   ├── subdomains_200_OK.txt
│   │   ├── subdomains_403_Forbidden.txt
│   │   ├── apis_200_OK.txt
│   │   ├── apis_403_Forbidden.txt
│   ├── fuzzing/
│   │   ├── endpoints.txt
│   │   ├── parametros_vulneraveis.txt
│   ├── bruteforce/
│   │   ├── senhas_encontradas.txt
│   │   ├── usernames_válidos.txt
```
Cada domínio tem sua própria pasta com os resultados organizados por tipo e status HTTP.

---

## 📖 **Contribuindo**
Contribuições são sempre bem-vindas! Siga os passos abaixo:
1. Faça um fork do projeto
2. Crie uma nova branch (`git checkout -b minha-nova-feature`)
3. Commit suas mudanças (`git commit -m 'Adicionando nova feature'`)
4. Faça um push para a branch (`git push origin minha-nova-feature`)
5. Abra um Pull Request

---

## 📜 **Licença**
Este projeto é distribuído sob a licença MIT.

---

## 🙏 **Agradecimentos**
Este projeto utiliza e se beneficia das seguintes ferramentas e projetos de código aberto:

### 🎯 Ferramentas Principais
- [OSINT Brazuca Regex](https://github.com/osintbrazuca/osint-brazuca-regex) - Biblioteca de expressões regulares para identificação de padrões brasileiros
- [SecLists](https://github.com/danielmiessler/SecLists) - Coleção de múltiplas listas de tipos para testes de segurança

### 🔍 Ferramentas de Enumeração e Descoberta
- [Amass](https://github.com/OWASP/Amass) - Mapeamento de superfície de ataque em rede e descoberta de ativos
- [Subfinder](https://github.com/projectdiscovery/subfinder) - Descoberta passiva de subdomínios
- [Findomain](https://github.com/Findomain/Findomain) - Descoberta rápida e multiplataforma de subdomínios
- [Chaos](https://github.com/projectdiscovery/chaos-client) - APIs para enumeração de subdomínios
- [Metabigor](https://github.com/j3ssie/metabigor) - Ferramenta de OSINT sem necessidade de API
- [HTTPX](https://github.com/projectdiscovery/httpx) - Scanner de domínios HTTP rápido e multi-propósito
- [Waybackurls](https://github.com/tomnomnom/waybackurls) - Recuperação de URLs do Wayback Machine
- [GoWitness](https://github.com/sensepost/gowitness) - Screenshot automático de websites

### 🔨 Ferramentas de Fuzzing e Bruteforce
- [WFuzz](https://github.com/xmendez/wfuzz) - Fuzzing de aplicações web
- [Gobuster](https://github.com/OJ/gobuster) - Bruteforce de diretórios/arquivos e DNS
- [FFuf](https://github.com/ffuf/ffuf) - Fuzzing rápido de aplicações web
- [Hydra](https://github.com/vanhauser-thc/thc-hydra) - Ferramenta de cracking de login paralelo
- [John the Ripper](https://github.com/openwall/john) - Cracker de senhas rápido

### 🛡️ Ferramentas de Análise e Exploração
- [Nmap](https://nmap.org) - Scanner de rede e segurança
- [SQLMap](https://github.com/sqlmapproject/sqlmap) - Ferramenta automática de detecção e exploração de SQL injection
- [Nikto](https://github.com/sullo/nikto) - Scanner de vulnerabilidades em servidores web

### 🛠️ Bibliotecas e Utilitários
- [Git](https://git-scm.com/) - Sistema de controle de versão
- [Python Requests](https://requests.readthedocs.io/) - Biblioteca HTTP elegante para Python
- [tqdm](https://github.com/tqdm/tqdm) - Biblioteca para barras de progresso em Python

### 🌟 Agradecimentos Especiais
Agradecemos imensamente a todos os mantenedores e contribuidores destas ferramentas incríveis. Seu trabalho torna possível a existência do Pyopoy e contribui significativamente para a comunidade de segurança da informação.

Se você é mantenedor de alguma destas ferramentas e deseja que alteremos a forma como seu projeto é referenciado, por favor, nos avise!

🔥 **Agora você está pronto para turbinar sua caçada de bugs com Pyopoy!** 🚀

