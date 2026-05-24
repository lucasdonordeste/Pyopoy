"""Aplicação FastAPI do dashboard web local do Pyopoy.

Princípios (contrato 2.0):
- Imports de ``modules``/``llm`` são SEMPRE preguiçosos (dentro dos handlers),
  para que a app suba mesmo se algum módulo ainda não estiver refatorado e para
  não disparar I/O de rede em tempo de import.
- Operações longas (enum/fuzz/misc/bruteforce/auto) rodam em uma thread de
  trabalho; os logs são capturados via ``core.console.add_sink`` e entregues ao
  navegador por SSE (``/api/stream/{job_id}``).
- Segurança: bind só em 127.0.0.1 (ver ``web.server``); leitura de arquivos de
  resultados é restrita a ``results_root()`` (rejeita path traversal); chaves
  sensíveis nunca são expostas.
"""
from __future__ import annotations

import json
import queue
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Any, Callable, Iterator

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core import console
from core.paths import results_root

app = FastAPI(title="Pyopoy Dashboard", version="2.0")

STATIC_DIR = Path(__file__).resolve().parent / "static"

# --------------------------------------------------------------------------- #
# Registro de jobs em memória.
# Cada job: fila de linhas + estado. A thread de trabalho usa add_sink/remove_sink
# para espelhar a saída de core.console (e de run_command) para a fila.
# --------------------------------------------------------------------------- #
_DONE = "__PYOPOY_JOB_DONE__"  # sentinela que encerra o stream SSE


class Job:
    """Estado de um job assíncrono e sua fila de logs."""

    def __init__(self, job_id: str, operation: str, target: str):
        self.id = job_id
        self.operation = operation
        self.target = target
        self.queue: "queue.Queue[str]" = queue.Queue()
        self.status = "running"  # running | done | error
        self.started_at = time.time()
        self.finished_at: float | None = None


_jobs: dict[str, Job] = {}
_jobs_lock = threading.Lock()


def _register_job(operation: str, target: str) -> Job:
    job = Job(uuid.uuid4().hex, operation, target)
    with _jobs_lock:
        _jobs[job.id] = job
    return job


def _get_job(job_id: str) -> Job:
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job não encontrado.")
    return job


def _run_job(job: Job, work: Callable[[], None]) -> None:
    """Executa ``work`` em thread, espelhando os logs do console para a fila.

    O ``add_sink`` é thread-local (ver core.console), então cada job captura
    somente a própria saída.
    """

    def sink(line: str) -> None:
        try:
            job.queue.put(line)
        except Exception:
            pass

    console.add_sink(sink)
    try:
        work()
        job.status = "done"
        job.queue.put("✅ Operação concluída.")
    except Exception as exc:  # noqa: BLE001 - reportamos qualquer falha ao navegador
        job.status = "error"
        job.queue.put(f"❌ Erro na operação: {exc}")
        job.queue.put(traceback.format_exc())
    finally:
        console.remove_sink(sink)
        job.finished_at = time.time()
        job.queue.put(_DONE)


def _start_job(operation: str, target: str, work: Callable[[], None]) -> Job:
    job = _register_job(operation, target)
    thread = threading.Thread(
        target=_run_job, args=(job, work), name=f"pyopoy-job-{operation}", daemon=True
    )
    thread.start()
    return job


def _sse_events(job: Job) -> Iterator[str]:
    """Gera eventos SSE consumindo a fila do job até o sentinela de término."""
    yield _sse("status", {"status": job.status, "job_id": job.id})
    while True:
        try:
            line = job.queue.get(timeout=30)
        except queue.Empty:
            # keep-alive para não derrubar a conexão
            yield ": keep-alive\n\n"
            continue
        if line == _DONE:
            yield _sse("status", {"status": job.status, "job_id": job.id})
            yield _sse("done", {"status": job.status})
            break
        yield _sse("log", {"line": line})


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# --------------------------------------------------------------------------- #
# Modelos de requisição
# --------------------------------------------------------------------------- #
class PayloadReq(BaseModel):
    kind: str


class WebShellReq(BaseModel):
    lang: str


class PatternsReq(BaseModel):
    target: str


class AnalyzeReq(BaseModel):
    target_or_path: str


class ReportReq(BaseModel):
    target: str


class ChatReq(BaseModel):
    message: str


class RunReq(BaseModel):
    target: str
    service: str | None = None  # usado por bruteforce (ssh|ftp|mysql)


# --------------------------------------------------------------------------- #
# Páginas estáticas
# --------------------------------------------------------------------------- #
@app.get("/")
def index() -> FileResponse:
    """Serve a página principal do dashboard."""
    return FileResponse(STATIC_DIR / "index.html")


# --------------------------------------------------------------------------- #
# Config & ferramentas
# --------------------------------------------------------------------------- #
_SENSITIVE_HINTS = ("key", "token", "secret", "password", "passwd", "api")


def _redact(value: Any) -> Any:
    """Oculta valores de chaves sensíveis recursivamente."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if any(h in str(k).lower() for h in _SENSITIVE_HINTS):
                out[k] = "••••••••" if v else ""
            else:
                out[k] = _redact(v)
        return out
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


@app.get("/api/config")
def api_config() -> JSONResponse:
    """Retorna a configuração efetiva, com chaves sensíveis ocultadas."""
    from core.config import get_config

    cfg = get_config()
    return JSONResponse(_redact(cfg))


# Ferramentas externas que o Pyopoy pode usar (rótulo + binário).
_TOOLS = [
    ("subfinder", "Enumeração de subdomínios"),
    ("amass", "Enumeração de subdomínios"),
    ("findomain", "Enumeração de subdomínios"),
    ("chaos", "Enumeração de subdomínios"),
    ("gobuster", "Fuzzing de diretórios"),
    ("ffuf", "Fuzzing web/API"),
    ("hydra", "Bruteforce de serviços"),
    ("john", "Quebra de hashes"),
    ("nmap", "Varredura de portas"),
    ("git", "Controle de versão / OSINT"),
]


@app.get("/api/tools")
def api_tools() -> JSONResponse:
    """Status (instalado/ausente) das ferramentas externas suportadas."""
    from core.shell import which

    tools = [
        {"name": name, "description": desc, "installed": bool(which(name))}
        for name, desc in _TOOLS
    ]
    return JSONResponse({"tools": tools})


# --------------------------------------------------------------------------- #
# Resultados (árvore + leitura segura de arquivos)
# --------------------------------------------------------------------------- #
def _build_tree(base: Path, node: Path) -> dict[str, Any]:
    """Monta recursivamente a árvore de arquivos/pastas relativa a ``base``."""
    rel = node.relative_to(base)
    entry: dict[str, Any] = {
        "name": node.name or str(base),
        "path": str(rel) if str(rel) != "." else "",
        "type": "dir" if node.is_dir() else "file",
    }
    if node.is_dir():
        children = []
        try:
            for child in sorted(
                node.iterdir(), key=lambda p: (p.is_file(), p.name.lower())
            ):
                children.append(_build_tree(base, child))
        except OSError:
            children = []
        entry["children"] = children
    else:
        try:
            entry["size"] = node.stat().st_size
        except OSError:
            entry["size"] = 0
    return entry


@app.get("/api/results")
def api_results() -> JSONResponse:
    """Árvore de arquivos sob ``results_root()``."""
    root = results_root()
    return JSONResponse(_build_tree(root, root))


def _safe_results_path(rel: str) -> Path:
    """Resolve ``rel`` dentro de ``results_root()`` (rejeita path traversal)."""
    root = results_root().resolve()
    candidate = (root / rel).resolve()
    if candidate != root and root not in candidate.parents:
        raise HTTPException(status_code=403, detail="Caminho fora de results/.")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return candidate


@app.get("/api/results/file")
def api_results_file(path: str = Query(...)) -> PlainTextResponse:
    """Conteúdo (texto) de um arquivo dentro de ``results/``."""
    file = _safe_results_path(path)
    try:
        text = file.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Falha ao ler: {exc}") from exc
    return PlainTextResponse(text)


# --------------------------------------------------------------------------- #
# Geradores instantâneos (payloads / web shells)
# --------------------------------------------------------------------------- #
def _payload_generators() -> dict[str, Callable[[], dict]]:
    """Retorna PAYLOAD_GENERATORS, com fallback para os generators legados."""
    from modules import payloads as mod

    gens = getattr(mod, "PAYLOAD_GENERATORS", None)
    if isinstance(gens, dict) and gens:
        return gens
    # Fallback: descobre funções ``generate_<kind>_payloads`` (módulo legado).
    fallback: dict[str, Callable[[], dict]] = {}
    for name in dir(mod):
        if name.startswith("generate_") and name.endswith("_payloads"):
            kind = name[len("generate_"):-len("_payloads")]
            fallback[kind] = getattr(mod, name)
    return fallback


def _shell_generators() -> dict[str, Callable[[], dict]]:
    """Retorna SHELL_GENERATORS, com fallback para os generators legados."""
    from modules import web_shells as mod

    gens = getattr(mod, "SHELL_GENERATORS", None)
    if isinstance(gens, dict) and gens:
        return gens
    fallback: dict[str, Callable[[], dict]] = {}
    for name in dir(mod):
        if name.startswith("generate_") and name.endswith("_shells"):
            lang = name[len("generate_"):-len("_shells")]
            fallback[lang] = getattr(mod, name)
    return fallback


@app.get("/api/generate/payloads")
def api_payload_kinds() -> JSONResponse:
    """Lista as categorias de payloads disponíveis."""
    return JSONResponse({"kinds": sorted(_payload_generators().keys())})


@app.post("/api/generate/payloads")
def api_generate_payloads(req: PayloadReq) -> JSONResponse:
    """Gera payloads de uma categoria (instantâneo, sem persistir)."""
    gens = _payload_generators()
    gen = gens.get(req.kind)
    if gen is None:
        raise HTTPException(
            status_code=404,
            detail=f"Categoria de payload desconhecida: {req.kind}",
        )
    try:
        result = gen()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return JSONResponse({"kind": req.kind, "payloads": result})


@app.get("/api/generate/webshell")
def api_shell_langs() -> JSONResponse:
    """Lista as linguagens de web shell disponíveis."""
    return JSONResponse({"langs": sorted(_shell_generators().keys())})


@app.post("/api/generate/webshell")
def api_generate_webshell(req: WebShellReq) -> JSONResponse:
    """Gera web shells de uma linguagem (instantâneo, sem persistir)."""
    gens = _shell_generators()
    gen = gens.get(req.lang)
    if gen is None:
        raise HTTPException(
            status_code=404, detail=f"Linguagem desconhecida: {req.lang}"
        )
    try:
        result = gen()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return JSONResponse({"lang": req.lang, "shells": result})


# --------------------------------------------------------------------------- #
# Busca por padrões (JSON, geralmente rápida)
# --------------------------------------------------------------------------- #
@app.post("/api/patterns")
def api_patterns(req: PatternsReq) -> JSONResponse:
    """Executa ``pattern_matching.search_patterns`` e devolve o resultado."""
    if not req.target.strip():
        raise HTTPException(status_code=400, detail="Alvo não pode ser vazio.")
    try:
        from modules import pattern_matching as pm
    except Exception as exc:  # noqa: BLE001 - módulo pode falhar no import
        raise HTTPException(
            status_code=500, detail=f"Módulo de padrões indisponível: {exc}"
        ) from exc
    try:
        result = pm.search_patterns(req.target)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return JSONResponse({"target": req.target, "result": result})


# --------------------------------------------------------------------------- #
# LLM / IA — streaming via SSE quando possível
# --------------------------------------------------------------------------- #
def _llm_text_stream(text_fn: Callable[[], str]) -> StreamingResponse:
    """Envelopa uma chamada de LLM que retorna texto completo em uma resposta SSE."""

    def gen() -> Iterator[str]:
        try:
            text = text_fn()
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": str(exc)})
            return
        # Emite em pedaços para uma sensação de streaming no navegador.
        for chunk in _chunks(text, 400):
            yield _sse("delta", {"text": chunk})
        yield _sse("done", {})

    return StreamingResponse(gen(), media_type="text/event-stream")


def _chunks(text: str, size: int) -> Iterator[str]:
    for i in range(0, len(text), size):
        yield text[i : i + size]


@app.post("/api/llm/analyze")
def api_llm_analyze(req: AnalyzeReq) -> StreamingResponse:
    """Analisa resultados/texto com a LLM configurada."""

    def work() -> str:
        from llm.analyze import analyze_results

        return analyze_results(req.target_or_path)

    return _llm_text_stream(work)


@app.post("/api/llm/report")
def api_llm_report(req: ReportReq) -> StreamingResponse:
    """Gera um relatório em linguagem natural a partir dos resultados do alvo."""

    def work() -> str:
        from llm.report import build_report

        return build_report(req.target)

    return _llm_text_stream(work)


@app.post("/api/llm/chat")
def api_llm_chat(req: ChatReq) -> StreamingResponse:
    """Conversa com o assistente. Usa streaming real do provider se disponível."""

    def gen() -> Iterator[str]:
        try:
            from llm.assistant import ask
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": f"Assistente indisponível: {exc}"})
            return
        try:
            answer = ask(req.message)
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": str(exc)})
            return
        for chunk in _chunks(answer, 400):
            yield _sse("delta", {"text": chunk})
        yield _sse("done", {})

    return StreamingResponse(gen(), media_type="text/event-stream")


# --------------------------------------------------------------------------- #
# Operações longas em background (jobs) + streaming SSE
# --------------------------------------------------------------------------- #
def _operation_worker(operation: str, target: str, service: str | None) -> Callable[[], None]:
    """Constrói o callable que executa a operação longa, em thread.

    Imports preguiçosos; usa as funções não-interativas estáveis do contrato.
    ``domain_path`` vem de ``core.paths.target_dir(target)``.
    """

    def work() -> None:
        from core.paths import target_dir

        domain_path = target_dir(target)

        if operation == "enum":
            from modules import discovery

            console.section(f"Enumeração — {target}")
            discovery.enumerate_subdomains(target, domain_path)
            if target.startswith(("http://", "https://")):
                discovery.enum_apis(target, domain_path)

        elif operation == "fuzz":
            from modules import fuzzing

            console.section(f"Fuzzing — {target}")
            fuzzing.gobuster_attack(target, domain_path)
            fuzzing.ffuf_attack(target, domain_path)

        elif operation == "bruteforce":
            from modules import passwords

            svc = (service or "ssh").lower()
            console.section(f"Bruteforce ({svc}) — {target}")
            passwords.hydra_attack(target, svc, domain_path)

        elif operation == "misc":
            from modules import miscellaneous

            console.section(f"Verificações diversas — {target}")
            miscellaneous.check_ssl_security(target, domain_path)
            miscellaneous.check_headers_security(target, domain_path)
            miscellaneous.check_dns_security(target, domain_path)
            miscellaneous.check_whois_info(target, domain_path)

        elif operation == "auto":
            _run_auto(target, domain_path)

        else:
            raise ValueError(f"Operação desconhecida: {operation}")

    return work


def _run_auto(target: str, domain_path) -> None:
    """Pipeline completo, tolerante a falhas de etapas individuais."""
    console.section(f"Modo Automático — {target}")

    def safe(label: str, fn: Callable[[], Any]) -> None:
        try:
            console.step(label)
            fn()
        except Exception as exc:  # noqa: BLE001
            console.error(f"{label} falhou: {exc}")

    from modules import discovery, fuzzing, miscellaneous

    safe("Enumeração de subdomínios", lambda: discovery.enumerate_subdomains(target, domain_path))
    if target.startswith(("http://", "https://")):
        safe("Fuzzing de APIs", lambda: discovery.enum_apis(target, domain_path))
    safe("Fuzzing (gobuster)", lambda: fuzzing.gobuster_attack(target, domain_path))
    safe("Fuzzing (ffuf)", lambda: fuzzing.ffuf_attack(target, domain_path))
    safe("Verificação SSL", lambda: miscellaneous.check_ssl_security(target, domain_path))
    safe("Cabeçalhos de segurança", lambda: miscellaneous.check_headers_security(target, domain_path))
    safe("DNS", lambda: miscellaneous.check_dns_security(target, domain_path))
    safe("WHOIS", lambda: miscellaneous.check_whois_info(target, domain_path))

    # Busca por padrões e relatório são best-effort (módulos podem não estar prontos).
    def patterns() -> None:
        from modules import pattern_matching as pm

        pm.search_patterns(target)

    def report() -> None:
        from modules import report as rp

        rp.generate_report(target)

    safe("Busca por padrões", patterns)
    safe("Geração de relatório", report)


_VALID_OPERATIONS = {"enum", "fuzz", "bruteforce", "misc", "auto"}


@app.post("/api/run/{operation}")
def api_run(operation: str, req: RunReq) -> JSONResponse:
    """Inicia uma operação longa em background. Retorna o ``job_id``."""
    if operation not in _VALID_OPERATIONS:
        raise HTTPException(status_code=404, detail=f"Operação inválida: {operation}")
    if not req.target.strip():
        raise HTTPException(status_code=400, detail="Alvo não pode ser vazio.")

    work = _operation_worker(operation, req.target.strip(), req.service)
    job = _start_job(operation, req.target.strip(), work)
    return JSONResponse({"job_id": job.id, "operation": operation, "status": job.status})


@app.get("/api/stream/{job_id}")
def api_stream(job_id: str) -> StreamingResponse:
    """SSE com os logs do job em tempo real."""
    job = _get_job(job_id)
    return StreamingResponse(
        _sse_events(job),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/jobs")
def api_jobs() -> JSONResponse:
    """Lista jobs conhecidos (para depuração / reconexão)."""
    with _jobs_lock:
        items = [
            {
                "job_id": j.id,
                "operation": j.operation,
                "target": j.target,
                "status": j.status,
            }
            for j in _jobs.values()
        ]
    return JSONResponse({"jobs": items})


# Monta os estáticos por último para não capturar as rotas de API acima.
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
