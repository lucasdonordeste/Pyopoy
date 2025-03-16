# 🛠️ Pyopoy - CLI para Automação de Bug Bounty 🚀

![Pyopoy](https://img.shields.io/badge/BugBounty-Automation-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Python](https://img.shields.io/badge/Python-3.8%2B-yellow)
![Go](https://img.shields.io/badge/Go-1.24%2B-orange)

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
git clone https://github.com/seuusuario/pyopoy.git
cd pyopoy
```

### 🔹 **Passo 2: Instale os requisitos**
```bash
python3 pyopoy.py
```

A primeira execução verificará e instalará todas as dependências necessárias automaticamente.

---

## 🚀 **Como Usar**
Para executar o Pyopoy:
```bash
python3 pyopoy.py
```
Você verá um menu interativo como este:
```plaintext
Escolha uma opção:
1. Enumeração
2. Fuzzing
3. Bruteforce de Senhas
4. Enumeração de Usernames
5. Busca por Padrões
6. Teste de Payloads
7. Web Shells
8. Testes de Segurança em IA
9. Miscellaneous (Exploits, Bypass)
10. Modo Automático
11. Gerar Relatório
12. Atualizar Ferramentas
13. Sair
```
Selecione a opção desejada digitando o número correspondente.

---

## 📂 **Estrutura do Projeto**
```plaintext
pyopoy/
├── modules/
│   ├── ai_llm.py
│   ├── auto.py
│   ├── discovery.py
│   ├── fuzzing.py
│   ├── miscellaneous.py
│   ├── passwords.py
│   ├── pattern_matching.py
│   ├── payloads.py
│   ├── report.py
│   ├── usernames.py
│   ├── utils.py
│   ├── web_shells.py
├── config.json
├── pyopoy.py
├── README.md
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
O Pyopoy utiliza diversas ferramentas incríveis da comunidade de segurança:
- [Subfinder](https://github.com/projectdiscovery/subfinder) - Descoberta de subdomínios
- [Chaos](https://github.com/projectdiscovery/chaos-client) - APIs para enumeração
- [WFuzz](https://github.com/xmendez/wfuzz) - Fuzzing de endpoints
- [GoWitness](https://github.com/sensepost/gowitness) - Screenshot automático
- [Metabigor](https://github.com/j3ssie/metabigor) - Enumeração de ASN
- [HTTPX](https://github.com/projectdiscovery/httpx) - Scanner de domínios
- [Waybackurls](https://github.com/tomnomnom/waybackurls) - Arquivos históricos de URLs
- [Findomain](https://github.com/Findomain/Findomain) - Descoberta de domínios

💙 **Obrigado a todos os criadores e mantenedores dessas ferramentas incríveis!**

---

🔥 **Agora você está pronto para turbinar sua caçada de bugs com Pyopoy!** 🚀

