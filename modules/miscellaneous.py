import os
import subprocess
import json
from modules.utils import create_domain_structure

with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

def check_ssl_security(target, domain_path):
    try:
        print("\n🔍 Verificando segurança SSL/TLS...")
        ssl_dir = os.path.join(domain_path, "ssl")
        os.makedirs(ssl_dir, exist_ok=True)
        output = os.path.join(ssl_dir, "ssl_results.txt")
        
        print("⚡ Executando testssl.sh...")
        command = f"testssl.sh --quiet --color 0 {target} > {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            print("\n✅ Análise SSL/TLS concluída!")
            return True
        else:
            print("\n⚠️ Nenhum resultado SSL/TLS gerado.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao verificar SSL/TLS: {str(e)}")
        return False

def check_headers_security(target, domain_path):
    try:
        print("\n🔍 Verificando cabeçalhos de segurança...")
        headers_dir = os.path.join(domain_path, "headers")
        os.makedirs(headers_dir, exist_ok=True)
        output = os.path.join(headers_dir, "headers_results.txt")
        
        print("⚡ Analisando cabeçalhos HTTP...")
        command = f"curl -sI {target} > {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        security_headers = {
            "Strict-Transport-Security": "HSTS",
            "Content-Security-Policy": "CSP",
            "X-Frame-Options": "Clickjacking Protection",
            "X-Content-Type-Options": "MIME Sniffing Protection",
            "X-XSS-Protection": "XSS Protection",
            "Referrer-Policy": "Referrer Policy",
            "Feature-Policy": "Feature Policy",
            "Access-Control-Allow-Origin": "CORS"
        }
        
        headers_found = []
        headers_missing = []
        
        with open(output, 'r') as f:
            headers = f.read().lower()
            for header, description in security_headers.items():
                if header.lower() in headers:
                    headers_found.append(f"✅ {header} ({description})")
                else:
                    headers_missing.append(f"❌ {header} ({description})")
        

        with open(output, 'a') as f:
            f.write("\n\n=== ANÁLISE DE CABEÇALHOS DE SEGURANÇA ===\n\n")
            f.write("Cabeçalhos Presentes:\n")
            for header in headers_found:
                f.write(f"{header}\n")
            f.write("\nCabeçalhos Ausentes:\n")
            for header in headers_missing:
                f.write(f"{header}\n")
        
        print("\n=== Resumo da Análise ===")
        print(f"✅ Cabeçalhos encontrados: {len(headers_found)}")
        print(f"❌ Cabeçalhos ausentes: {len(headers_missing)}")
        
        return True
            
    except Exception as e:
        print(f"❌ Erro ao verificar cabeçalhos: {str(e)}")
        return False

def check_dns_security(target, domain_path):
    try:
        print("\n🔍 Verificando segurança DNS...")
        dns_dir = os.path.join(domain_path, "dns")
        os.makedirs(dns_dir, exist_ok=True)
        output = os.path.join(dns_dir, "dns_results.txt")
        
        print("⚡ Analisando registros DNS...")
        
        # Verificar registros comuns
        dns_types = ["A", "AAAA", "MX", "NS", "TXT", "SOA", "DNSKEY", "DS"]
        results = []
        
        for dns_type in dns_types:
            print(f"📡 Verificando registro {dns_type}...")
            command = f"dig +short {dns_type} {target}"
            process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            output_lines = process.communicate()[0].decode().strip()
            
            if output_lines:
                results.append(f"\n=== Registro {dns_type} ===\n{output_lines}")
        
        # Verificar DNSSEC
        print("🔐 Verificando DNSSEC...")
        command = f"dig +dnssec +short {target}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        dnssec_output = process.communicate()[0].decode().strip()
        
        # Salvar resultados
        with open(output, 'w') as f:
            f.write("🔍 ANÁLISE DE SEGURANÇA DNS\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Domínio: {target}\n")
            f.write(f"Data: {subprocess.check_output('date', shell=True).decode().strip()}\n\n")
            
            for result in results:
                f.write(result + "\n")
            
            f.write("\n=== DNSSEC ===\n")
            f.write(dnssec_output)
        
        print("\n✅ Análise DNS concluída!")
        return True
            
    except Exception as e:
        print(f"❌ Erro ao verificar DNS: {str(e)}")
        return False

def check_whois_info(target, domain_path):
    try:
        print("\n🔍 Obtendo informações WHOIS...")
        whois_dir = os.path.join(domain_path, "whois")
        os.makedirs(whois_dir, exist_ok=True)
        output = os.path.join(whois_dir, "whois_results.txt")
        
        print("⚡ Executando consulta WHOIS...")
        command = f"whois {target} > {output}"
        process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        
        while True:
            output_line = process.stdout.readline()
            if output_line == '' and process.poll() is not None:
                break
            if output_line:
                print(output_line.strip())
        
        if os.path.exists(output) and os.path.getsize(output) > 0:
            print("\n✅ Informações WHOIS coletadas!")
            return True
        else:
            print("\n⚠️ Nenhuma informação WHOIS encontrada.")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao obter informações WHOIS: {str(e)}")
        return False

def run():
    print("\n🔍 Verificações Diversas")
    print("=" * 50)
    print("\nEste módulo realiza verificações adicionais:")
    print("\n1. Segurança SSL/TLS")
    print("   - Verifica certificados")
    print("   - Testa configurações")
    print("   - Identifica vulnerabilidades")
    
    print("\n2. Cabeçalhos de Segurança")
    print("   - Analisa cabeçalhos HTTP")
    print("   - Verifica proteções")
    print("   - Sugere melhorias")
    
    print("\n3. Segurança DNS")
    print("   - Verifica registros")
    print("   - Testa DNSSEC")
    print("   - Analisa configurações")
    
    print("\n4. Informações WHOIS")
    print("   - Coleta dados de registro")
    print("   - Verifica exposição")
    print("   - Identifica contatos")
    
    target = input("\n📌 Digite o domínio alvo: ")
    if not target:
        print("❌ Alvo não pode estar vazio!")
        return
    
    domain_path = create_domain_structure(target)
    checks_performed = []
    
    while True:
        print("\n🔍 Verificações Disponíveis:")
        print("1. Segurança SSL/TLS")
        print("2. Cabeçalhos de Segurança")
        print("3. Segurança DNS")
        print("4. Informações WHOIS")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-4): ")
        
        if choice == "0":
            break
            
        if choice == "1":
            print("\n📝 Verificação SSL/TLS inclui:")
            print("- Versões suportadas")
            print("- Cifras disponíveis")
            print("- Vulnerabilidades conhecidas")
            
            if check_ssl_security(target, domain_path):
                checks_performed.append("ssl")
                
        elif choice == "2":
            print("\n📝 Verificação de cabeçalhos inclui:")
            print("- Cabeçalhos de segurança")
            print("- Políticas implementadas")
            print("- Recomendações de melhoria")
            
            if check_headers_security(target, domain_path):
                checks_performed.append("headers")
                
        elif choice == "3":
            print("\n📝 Verificação DNS inclui:")
            print("- Registros DNS")
            print("- Configuração DNSSEC")
            print("- Análise de segurança")
            
            if check_dns_security(target, domain_path):
                checks_performed.append("dns")
                
        elif choice == "4":
            print("\n📝 Verificação WHOIS inclui:")
            print("- Dados de registro")
            print("- Informações de contato")
            print("- Datas importantes")
            
            if check_whois_info(target, domain_path):
                checks_performed.append("whois")
                
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        next_choice = input("\n⚡ Deseja realizar outra verificação? (s/n): ").lower()
        if next_choice != 's':
            break
    

    if checks_performed:
        print("\n📊 Resumo das Verificações")
        print("=" * 50)
        
        print(f"\n📁 Diretório base: {domain_path}")
        print("🔍 Verificações realizadas:")
        
        for check_type in checks_performed:
            check_dir = os.path.join(domain_path, check_type)
            result_file = os.path.join(check_dir, f"{check_type}_results.txt")
            
            if os.path.exists(result_file):
                print(f"\n{check_type.upper()}:")
                print(f"  • Resultados em: {result_file}")
        
        print("\n⚠️ ATENÇÃO:")
        print("- Revise os resultados manualmente")
        print("- Implemente as recomendações sugeridas")
        print("- Mantenha as configurações atualizadas")
    else:
        print("\n⚠️ Nenhuma verificação foi realizada.")
    
    print("\n🔄 Retornando ao menu principal...")
