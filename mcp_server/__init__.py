"""Servidor MCP do Pyopoy.

Expõe as operações de alto valor da CLI (enumeração, fuzzing, padrões,
payloads, web shells, análise/relatório via LLM) como *tools* MCP sobre stdio,
para uso em clientes como Cursor e Claude Desktop.

Executar: ``python -m mcp_server.server``.
"""
