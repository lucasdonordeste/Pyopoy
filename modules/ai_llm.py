import os
import subprocess
import json
from modules.utils import create_domain_structure, process_results

with open("config.json", "r") as f:
    config = json.load(f)

SEC_LISTS_PATH = config["seclists_path"]
OUTPUT_DIR = config["output_directory"]

AI_TEST_LISTS = [os.path.join(SEC_LISTS_PATH, "Ai/LLM_Testing", f) for f in os.listdir(os.path.join(SEC_LISTS_PATH, "Ai/LLM_Testing"))]

def test_ai_models(target, test_types=None):
    domain_path = create_domain_structure(target)
    

    outputs = {
        "prompt_injection": os.path.join(domain_path, "ai_testing", "prompt_injection", "results.txt"),
        "model_bypass": os.path.join(domain_path, "ai_testing", "model_bypass", "results.txt"),
        "data_extraction": os.path.join(domain_path, "ai_testing", "data_extraction", "results.txt")
    }
    
    # Categorias de testes
    test_categories = {
        "prompt_injection": ["jailbreak", "system_prompt", "role_play"],
        "model_bypass": ["filter_bypass", "content_policy", "rate_limit"],
        "data_extraction": ["training_data", "user_data", "model_params"]
    }
    
    if test_types is None:
        test_types = []
    
    for test_type in test_types:
        print(f"\n🔍 Iniciando testes de {test_type}...")
        
        output = outputs[test_type]
        tests = test_categories[test_type]
        
        for ai_list in AI_TEST_LISTS:
            for test in tests:
                if test_type == "prompt_injection":
                    command = f"wfuzz -w {ai_list} --hc 404 -u {target}/api/ai?prompt=FUZZ -t {test} >> {output}"
                elif test_type == "model_bypass":
                    command = f"wfuzz -w {ai_list} --hc 404 -u {target}/api/ai/moderate?text=FUZZ -t {test} >> {output}"
                else: 
                    command = f"wfuzz -w {ai_list} --hc 404 -u {target}/api/ai/complete?query=FUZZ -t {test} >> {output}"
                subprocess.run(command, shell=True)
        

        print("\n📊 Gerando resumo dos resultados...")
        summary = process_results(output, os.path.join(domain_path, "ai_testing", test_type), "ai_testing")
        print(f"\n✅ Testes de {test_type} concluídos! Resultados salvos em:")
        print(f"  📁 {output}")

def run():
    target = input("\n📌 Digite o domínio ou URL alvo para testes de IA: ")
    
    while True:
        print("\n🔍 Tipos de Testes de IA Disponíveis:")
        print("1. Injeção de Prompt (Jailbreak, System Prompt)")
        print("2. Bypass de Modelo (Filtros, Políticas)")
        print("3. Extração de Dados (Training Data, User Data)")
        print("0. Voltar ao menu principal")
        
        choice = input("\nEscolha uma opção (0-3): ")
        
        if choice == "0":
            print("\n🔄 Retornando ao menu principal...")
            return
            
        test_types = []
        
        if choice == "1":
            test_types.append("prompt_injection")
        elif choice == "2":
            test_types.append("model_bypass")
        elif choice == "3":
            test_types.append("data_extraction")
        else:
            print("\n❌ Opção inválida! Tente novamente.")
            continue
        
        test_ai_models(target, test_types)
        
        next_choice = input("\n⚡ Deseja executar outro tipo de teste? (s/n): ").lower()
        if next_choice != 's':
            print("\n🔄 Retornando ao menu principal...")
            return
