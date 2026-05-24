# Pyopoy — Servidor MCP

Servidor [MCP](https://modelcontextprotocol.io) (stdio) que expõe as operações
de alto valor do Pyopoy como *tools*, reaproveitando o mesmo núcleo
(`core/` + `modules/`) e o pacote `llm/` usados pela CLI e pelo dashboard web.

Construído sobre o SDK oficial `mcp` (API de alto nível `FastMCP`).

## Como rodar

```bash
cd /Volumes/ssd_external/Jobs/Pyopoy
.venv/bin/python -m mcp_server.server
```

O servidor fala MCP via **stdio**. Normalmente você não o roda à mão — registra-o
num cliente (Cursor, Claude Desktop) que o inicia automaticamente.

> ⚠️ **stdout é o canal do protocolo.** Em modo MCP nada pode ser impresso no
> stdout além do JSON-RPC. O servidor redireciona toda a saída do `core.console`
> (helpers e `run_command`) para o **stderr** logo no início (`_silence_stdout`),
> de modo que os logs continuem visíveis nos logs do cliente sem corromper o
> protocolo.

## Registro nos clientes

Use sempre o Python do venv do projeto e `-m mcp_server.server`. Ajuste os
caminhos para a sua máquina.

### Cursor — `~/.cursor/mcp.json`

```json
{
  "mcpServers": {
    "pyopoy": {
      "command": "/Volumes/ssd_external/Jobs/Pyopoy/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/Volumes/ssd_external/Jobs/Pyopoy"
    }
  }
}
```

### Claude Desktop — `claude_desktop_config.json`

macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "pyopoy": {
      "command": "/Volumes/ssd_external/Jobs/Pyopoy/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/Volumes/ssd_external/Jobs/Pyopoy"
    }
  }
}
```

### Windows

No Windows o Python do venv fica em `.venv\Scripts\python.exe`:

```json
{
  "mcpServers": {
    "pyopoy": {
      "command": "C:\\caminho\\para\\Pyopoy\\.venv\\Scripts\\python.exe",
      "args": ["-m", "mcp_server.server"],
      "cwd": "C:\\caminho\\para\\Pyopoy"
    }
  }
}
```

## Tools expostas

| Tool | Parâmetros | O que faz |
|------|------------|-----------|
| `enumerate_subdomains` | `target` | Enumera subdomínios (subfinder/amass/findomain/chaos) e salva o relatório consolidado em `results/<alvo>/enum/all_subdomains.txt`. |
| `fuzz_directories` | `target` | Fuzzing de diretórios/arquivos com gobuster; saída em `results/<alvo>/fuzzing/`. |
| `search_patterns` | `target_or_path` | Procura padrões sensíveis (e-mails, tokens, chaves, etc.) numa URL ou arquivo. Retorna um resumo dos matches. |
| `generate_payloads` | `kind` | Gera payloads por tipo: `xss`, `sqli`, `rce`, `lfi`, `ssti`, `xxe`, `ssrf`, `nosql`. |
| `generate_web_shell` | `lang` | Gera web shells por linguagem: `php`, `jsp`, `aspx`, `python`. |
| `analyze_results` | `target_or_path` | Analisa resultados (arquivo/dir/texto) com o LLM configurado. |
| `build_report` | `target` | Monta um relatório consolidado do alvo com auxílio do LLM. |
| `list_results` | — | Lista os alvos e arquivos existentes em `results/`. |

### Degradação amigável

- Tools que dependem de **ferramentas externas** (gobuster, subfinder, etc.)
  retornam texto claro quando a ferramenta não está instalada — as funções dos
  módulos já degradam via `core.shell`.
- Tools de **LLM** (`analyze_results`, `build_report`) retornam uma mensagem
  amigável se o pacote `llm/`, o provedor ou a API key não estiverem disponíveis.
- Todos os imports dos módulos/LLM são **preguiçosos** (feitos dentro de cada
  tool), então o servidor sobe mesmo que algum módulo tenha problema.

> Observação: `enumerate_subdomains` e `fuzz_directories` chamam as funções de
> contrato dos módulos, que hoje incluem menus interativos (`core.console.menu`).
> Em modo MCP (sem TTY) isso é tratado com captura de erro, retornando uma
> mensagem em vez de derrubar o servidor.

## Validação rápida

```bash
cd /Volumes/ssd_external/Jobs/Pyopoy
.venv/bin/python -m py_compile mcp_server/server.py
.venv/bin/python -c "import mcp_server.server; print('ok')"
```
