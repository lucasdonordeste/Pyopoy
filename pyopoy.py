import os
import modules.utils as utils

# 🔧 Garante que o Pyopoy está configurado antes de carregar qualquer módulo
utils.setup()

import json
import modules.discovery as discovery
import modules.fuzzing as fuzzing
import modules.passwords as passwords
import modules.usernames as usernames
import modules.pattern_matching as pattern_matching
import modules.payloads as payloads
import modules.web_shells as web_shells
import modules.ai_llm as ai_llm
import modules.miscellaneous as miscellaneous
import modules.auto as auto
import modules.report as report

# 🔥 Arte ASCII do Pyopoy
ASCII_ART = """
██████╗ ██╗   ██╗ ██████╗ ██████╗  ██████╗ ██╗   ██╗
██╔══██╗╚██╗ ██╔╝██╔═══██╗██╔══██╗██╔═══██╗╚██╗ ██╔╝
██████╔╝ ╚████╔╝ ██║   ██║██████╔╝██║   ██║ ╚████╔╝ 
██╔═══╝   ╚██╔╝  ██║   ██║██╔═══╝ ██║   ██║  ╚██╔╝  
██║        ██║   ╚██████╔╝██║     ╚██████╔╝   ██║   
╚═╝        ╚═╝    ╚═════╝ ╚═╝      ╚═════╝    ╚═╝   
   🚀 Pyopoy - CLI para Automação de Bug Bounty 🚀
"""

# Exibir banner
def show_banner():
    os.system("clear" if utils.get_os() != "windows" else "cls")
    print(ASCII_ART)  # 🔥 Exibe a arte ASCII antes do menu

# Menu principal
def main_menu():
    print("\nEscolha uma opção:")
    print("1. Enumeração")
    print("2. Fuzzing")
    print("3. Bruteforce de Senhas")
    print("4. Enumeração de Usernames")
    print("5. Busca por Padrões")
    print("6. Teste de Payloads")
    print("7. Web Shells")
    print("8. Testes de Segurança em IA")
    print("9. Miscellaneous (Exploits, Bypass)")
    print("10. Modo Automático")
    print("11. Gerar Relatório")
    print("12. Atualizar Ferramentas")
    print("13. Sair")

    choice = input("\nDigite o número da opção desejada: ")

    if choice == "1":
        discovery.run()
    elif choice == "2":
        fuzzing.run()
    elif choice == "3":
        passwords.run()
    elif choice == "4":
        usernames.run()
    elif choice == "5":
        pattern_matching.run()
    elif choice == "6":
        payloads.run()
    elif choice == "7":
        web_shells.run()
    elif choice == "8":
        ai_llm.run()
    elif choice == "9":
        miscellaneous.run()
    elif choice == "10":
        auto.run()
    elif choice == "11":
        report.run()
    elif choice == "12":
        utils.install_tools()
    elif choice == "13":
        exit()
    else:
        print("\n❌ Opção inválida!")
        main_menu()

if __name__ == "__main__":
    show_banner()
    main_menu()
