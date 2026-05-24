# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Pyopoy is a Brazilian-Portuguese security toolkit for bug bounty / pentest. It orchestrates
external open-source tools (subfinder, amass, ffuf, gobuster, wfuzz, hydra, john, etc.) and
adds payload/web-shell generators, Brazilian-PII pattern matching, and LLM-powered analysis.

As of the **2.0 refactor** it exposes the same functionality through **three front-ends that
share one core**: the Rich CLI, a local web dashboard, and an MCP server.

## Commands

```bash
# Setup (once)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Run the three front-ends
.venv/bin/python pyopoy.py          # interactive Rich CLI (main menu)
.venv/bin/python pyopoy.py web      # local web dashboard at http://127.0.0.1:8765
.venv/bin/python pyopoy.py mcp      # MCP stdio server (for Cursor / Claude Desktop)
.venv/bin/python pyopoy.py setup    # full install (tools, SecLists, OSINT Brazuca, alias)

# Quick checks (no full app run needed)
.venv/bin/python -m py_compile <file>.py
.venv/bin/python -c "import <module>"          # import-check a module
```

There is no test suite or linter config. Validate changes by import-checking and exercising
the relevant function directly.

## Architecture

The contract every part follows lives in **`CONTRACT.md`** (read it before changing shared
behavior). The split is intentional so CLI, web, and MCP all reuse the same logic.

**`core/` — shared foundation (no I/O at import time).**
- `config.py` — `get_config()` (lazy, cached, absolute paths from `PROJECT_ROOT`), `update_config`,
  `save_config`. Holds the `llm` block (provider + model names).
- `console.py` — Rich console + helpers (`success/warn/error/info/step/section/menu/ask/confirm/
  spinner/banner`). **All modules print through these, never `print()`.** Has thread-local
  **sinks** (`add_sink`/`remove_sink`): the web dashboard registers a sink per job so module
  output streams live to the browser without the modules knowing.
- `shell.py` — `run_command(args, ...)` is the **only** way to run external tools. Takes a
  **list** of args, never `shell=True` (no command injection). Streams output through
  `console.emit_line` (so sinks capture it) and can write captured output to `output_file=`.
- `paths.py` — `target_dir(target, *parts)` builds `results/<slug>/...`; `target_slug` strips
  scheme/port and is filesystem-safe on all OSes.
- `results.py` — `process_results()` turns a raw output file into a `summary.txt`.
- `system.py` — `os_name()` (`mac`/`windows`/`linux`), `has(tool)`, `open_browser(url)`.
- `tools.py` / `setup.py` — `TOOLS_REQUIRED`, cross-platform install (apt/dnf/pacman, brew,
  winget/scoop/choco), `ensure_setup()` (fast, run-every-launch: config + results dir only),
  `run_setup(force)` (full install, gated by `.pyopoy_setup_done`), `ensure_osint_brazuca()`.

**`modules/` — feature modules.** Each exposes `def run():` (interactive, uses `core.console`)
plus **stable non-interactive functions** consumed by `auto.py`, the web layer, and MCP. The
canonical signatures are listed in `CONTRACT.md` (e.g. `discovery.enumerate_subdomains(target,
domain_path)`, `payloads.PAYLOAD_GENERATORS`, `passwords.crack_hash(hash)`). `domain_path` always
comes from `core.paths.target_dir(target)`.

**`llm/` — provider-agnostic LLM layer.** `providers.get_provider(name=None)` returns an
OpenAI/Claude/Gemini provider (`.chat`/`.stream`); SDKs imported lazily, keys via env
(`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `.env` supported). Capabilities:
`analyze.analyze_results`, `assistant.chat_loop`/`ask`, `generate.generate_payloads/wordlist`,
`report.build_report`. Missing key/SDK raises a friendly `LLMError` (no stacktrace). Claude
provider uses prompt caching on large system prompts.

**`web/` — local dashboard.** FastAPI (`web/app.py`) + static frontend (`web/static/`), started
by `web/server.py:start()`. Binds **127.0.0.1 only**. Long ops run in worker threads that push
logs to an SSE stream via console sinks. Result-file reads are sandboxed to `results_root`
(path-traversal returns 403).

**`mcp_server/` — MCP stdio server.** `server.py` (FastMCP) exposes the high-value operations as
tools. Critically it redirects `core.console.console` to **stderr** before `mcp.run()` so stdout
stays clean for the protocol. Config snippets for Cursor/Claude Desktop (incl. Windows) are at
the top of `server.py` and in `mcp_server/README.md`. Entry: `python -m mcp_server.server`.

**`pyopoy.py` — entry point.** Rich two-column menu with **lazy dispatch** (`importlib` inside a
handler wrapped in try/except — a broken module never kills the menu). Also handles the
`web`/`mcp`/`setup` subcommands.

## Conventions (enforced by CONTRACT.md)

- **Cross-platform**: must run on macOS, Windows, Linux. Use `pathlib`; never hardcode POSIX
  paths (`/mnt/...`, `/bin/sh`); detect OS via `core.system`. Prefer Python libs over Unix
  binaries (`requests` not `curl`, `dnspython` not `dig`, `socket` not `nc`, `python-whois` not
  `whois`, `datetime` not `date`). External binaries are probed with `core.shell.which` and
  degrade with a clear message.
- **No work at import time** (no network, `git pull`, `os.listdir`, config reads at module top).
- **Portuguese** user-facing text; print through `core.console`; run tools through
  `core.shell.run_command` (lists, no `shell=True`).

## Generated / gitignored

`config.json`, `SecLists/`, `osint-brazuca-regex/`, `results/`, `.pyopoy_setup_done`, `.env`,
`.venv/`. SecLists and OSINT Brazuca are cloned on demand by `core.setup`.
