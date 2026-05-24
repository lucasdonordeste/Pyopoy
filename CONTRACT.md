# Pyopoy — Contrato de Arquitetura (refactor 2.0)

Documento que TODOS os módulos/agentes devem seguir. Objetivo: CLI (Rich), servidor
MCP e **dashboard web local** compartilhando o mesmo núcleo (`core/` + `modules/`).

## Regras gerais (OBRIGATÓRIAS)

1. **Multiplataforma**: tem que rodar em macOS, Windows e Linux. Use `pathlib.Path`,
   nunca caminhos POSIX hardcoded (`/mnt/...`, `/bin/sh`, `/usr/local/...`). Para
   detectar SO use `core.system.os_name()`.
2. **Sem `shell=True`** e sem interpolar input do usuário em string de shell. Use
   `core.shell.run_command([...])` (lista de args).
3. **Nada de I/O de rede, `git pull`, `os.listdir` ou instalação em tempo de import.**
   Tudo preguiçoso, dentro de funções. Imports do módulo nunca podem quebrar.
4. **Português** nas mensagens; emojis ok. Use os helpers de `core.console` em vez
   de `print()` (assim a saída é espelhada para o dashboard web automaticamente).
5. Prefira **bibliotecas Python** a binários Unix-only (ex.: `requests` em vez de
   `curl`, `dnspython` em vez de `dig`, `socket` em vez de `nc`, `python-whois` em
   vez de `whois`, `datetime` em vez de chamar `date`). Se usar um binário externo,
   detecte com `core.shell.which(...)` e degrade com mensagem clara.

## core.config
- `get_config(reload=False) -> dict` — chaves: `seclists_path`, `output_directory`,
  `log_file`, `osint_brazuca_path`, `llm{provider, models{claude,openai,gemini}}`.
- `update_config(key, value)`, `save_config(cfg=None)`, `create_config()`.
- `PROJECT_ROOT: Path`.

## core.console  (substitui todos os `print()`)
- `console` (Rich Console com tema).
- `banner()`, `clear()`, `rule(t)`, `section(title, subtitle=None)`.
- `success(m)`, `warn(m)`, `error(m)`, `info(m)`, `hint(m)`, `step(m)`.
- `emit_line(text)` — imprime linha crua e espelha aos sinks.
- `ask(prompt, default=None, password=False) -> str`.
- `confirm(prompt, default=False) -> bool`.
- `menu(title, items, *, subtitle=None, back="0", back_label="Voltar") -> str`
  onde `items = list[(key, label)]`; retorna a key escolhida (já validada em loop).
- `spinner(text)` — context manager.
- `track` — re-export de `rich.progress.track`.
- **Sinks (para a web)**: `add_sink(fn)` / `remove_sink(fn)`. Toda saída dos helpers
  e de `run_command` é enviada aos sinks (thread-local). Módulos NÃO precisam saber
  disso — basta usar os helpers.

## core.shell  (SEM shell=True)
- `run_command(args, *, output_file=None, stream=True, echo=True, cwd=None,
  timeout=None, env=None, on_line=None) -> CommandResult`
  - `args`: lista de strings (preferível). Para redirecionar `>` use `output_file`.
  - `CommandResult`: `.returncode`, `.ok` (bool), `.stdout`, `.lines`.
- `which(tool) -> bool`.

## core.paths
- `results_root() -> Path`
- `target_slug(target) -> str` (host sem esquema/porta, seguro em qualquer SO)
- `target_dir(target, *parts) -> Path` (cria dirs; substitui `create_domain_structure`)

## core.results
- `process_results(results_file, output_dir, module_type="generic") -> Path|None`

## core.system
- `os_name() -> 'mac'|'windows'|'linux'`, `is_windows/is_mac/is_linux()`,
  `has(tool) -> bool`, `open_browser(url) -> bool`.

## Contrato dos módulos de feature (`modules/*.py`)
Cada módulo expõe `def run():` — entrada interativa via `core.console`.
Funções **não-interativas** com assinaturas ESTÁVEIS (consumidas por `auto.py`,
pela web e pelo MCP). Mantenha exatamente estes nomes/assinaturas:

- `discovery.enumerate_subdomains(target, domain_path) -> bool`
- `discovery.enum_apis(target, domain_path) -> bool`
- `fuzzing.gobuster_attack(target, domain_path) -> bool`
- `fuzzing.ffuf_attack(target, domain_path) -> bool`
- `passwords.hydra_attack(target, service, domain_path) -> bool`  # service: ssh|ftp|mysql
- `passwords.crack_hash(hash_input) -> tuple[bool, str|None]`     # quebra via wordlist
- `usernames.check_usernames(target) -> Path`
- `pattern_matching.search_patterns(target, output_dir=None, selected=None) -> dict`
- `pattern_matching.search_all_patterns(target, output_dir) -> dict`
- `miscellaneous.check_ssl_security(target, domain_path) -> bool`
- `miscellaneous.check_headers_security(target, domain_path) -> bool`
- `miscellaneous.check_dns_security(target, domain_path) -> bool`
- `miscellaneous.check_whois_info(target, domain_path) -> bool`
- `payloads.PAYLOAD_GENERATORS: dict[str, Callable[[], dict[str, list[str]]]]`
- `web_shells.SHELL_GENERATORS: dict[str, Callable[[], dict[str, list[str]]]]`
- `ai_security.test_ai_models(target, test_types: list[str])` ; `ai_security.run()`
- `report.generate_report(target) -> Path`

`domain_path` deve vir de `core.paths.target_dir(target)`.

## llm/  (pacote novo)
- `llm.providers.get_provider(name=None) -> LLMProvider`
  - `.chat(messages, system=None, **kw) -> str`, `.stream(messages, system=None) -> Iterator[str]`
  - provedores: `openai`, `claude`, `gemini`. Chaves via env:
    `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` (suporte a `.env`).
  - Se a chave/SDK faltar, erro claro e amigável (sem stacktrace).
- `llm.analyze.analyze_results(path_or_text) -> str`
- `llm.assistant.chat_loop()` (CLI) e `llm.assistant.ask(message, history=None) -> str`
- `llm.generate.generate_payloads(context) -> str`, `llm.generate.generate_wordlist(context) -> str`
- `llm.report.build_report(results_dir_or_target) -> str`

## web/  (dashboard local, pacote novo)
- FastAPI + frontend estático (dark, mesma identidade visual da CLI).
- Bind em `127.0.0.1` (somente local). `web.app:app` exporta o FastAPI.
- `web.server.start(host="127.0.0.1", port=8765, open_browser=True)`.
- Reaproveita as funções não-interativas dos módulos e o `llm/`.
- Streaming de logs ao navegador via SSE usando `core.console.add_sink` num
  worker thread por job.

## mcp_server/  (pacote novo)
- Servidor MCP stdio (`mcp` SDK) expondo operações de alto valor como tools.
- `mcp_server/server.py` executável: `python -m mcp_server.server`.
- Inclui snippets de config para Cursor e Claude Desktop no topo do arquivo/README.

## Estilo de código
- Type hints, docstrings curtas em PT, funções pequenas. Sem código morto.
