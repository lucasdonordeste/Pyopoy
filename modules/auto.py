import os
import json
import modules.utils as utils
import modules.discovery as discovery
import modules.fuzzing as fuzzing
import modules.passwords as passwords
import modules.usernames as usernames
import modules.pattern_matching as pattern_matching
import modules.payloads as payloads
import modules.web_shells as web_shells
import modules.ai_llm as ai_llm
import modules.miscellaneous as miscellaneous

# Carregar configuração
with open("config.json", "r") as f:
    config = json.load(f)

OUTPUT_DIR = config["output_directory"]

def run():
    target = input("\n📌 Digite o domínio ou URL alvo para o Modo Automático: ")

    print("\n🚀 Iniciando verificações completas...")
    utils.log_action(f"Modo Automático iniciado para {target}")

    discovery.enum_subdomains(target)
    discovery.enum_apis(target)
    fuzzing.wfuzz_attack(target)
    fuzzing.gobuster_attack(target)
    fuzzing.ffuf_attack(target)
    passwords.hydra_attack(target, "ssh")
    usernames.check_usernames(target)
    pattern_matching.grep_patterns(target)
    payloads.test_payloads(target)
    web_shells.find_web_shells(target)
    ai_llm.test_ai_models(target)
    miscellaneous.run_misc(target)

    utils.log_action(f"Modo Automático concluído para {target}")
    print("\n✅ Modo Automático finalizado!")
