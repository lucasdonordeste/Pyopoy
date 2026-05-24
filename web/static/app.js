// Pyopoy Dashboard — lógica do frontend.
"use strict";

const VIEW_META = {
  enum: ["Enumeração", "Descoberta de subdomínios e APIs."],
  fuzz: ["Fuzzing", "Diretórios, arquivos, parâmetros e endpoints."],
  bruteforce: ["Bruteforce", "Quebra de credenciais de serviços (Hydra)."],
  patterns: ["Padrões", "Busca por segredos, chaves e tokens."],
  payloads: ["Payloads", "Geração instantânea de payloads de ataque."],
  webshells: ["Web Shells", "Geração de web shells por linguagem."],
  ai: ["IA / Assistente", "Assistente e análise de resultados com LLM."],
  report: ["Relatório", "Relatório em linguagem natural com IA."],
  results: ["Resultados", "Árvore de arquivos coletados."],
  config: ["Config", "Configuração e status das ferramentas."],
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ----------------------------------------------------------------------------
// Navegação
// ----------------------------------------------------------------------------
let currentView = "enum";

function switchView(view) {
  currentView = view;
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $$(".view").forEach((v) => v.classList.toggle("hidden", v.dataset.view !== view));
  const [title, subtitle] = VIEW_META[view] || [view, ""];
  $("#view-title").textContent = title;
  $("#view-subtitle").textContent = subtitle;

  if (view === "payloads") loadPayloadKinds();
  if (view === "webshells") loadShellLangs();
  if (view === "results") loadResults();
  if (view === "config") { loadConfig(); loadTools(); }
}

$$(".nav-item").forEach((btn) =>
  btn.addEventListener("click", () => switchView(btn.dataset.view))
);

// ----------------------------------------------------------------------------
// HTTP helpers
// ----------------------------------------------------------------------------
async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error((await safeDetail(r)) || r.statusText);
  return r.json();
}
async function postJSON(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error((await safeDetail(r)) || r.statusText);
  return r.json();
}
async function safeDetail(r) {
  try {
    const j = await r.clone().json();
    return j.detail || null;
  } catch {
    return null;
  }
}

// ----------------------------------------------------------------------------
// Console de logs + jobs (SSE)
// ----------------------------------------------------------------------------
const logOutput = $("#log-output");
const jobStatusEl = $("#job-status");
let activeSource = null;

$("#log-clear").addEventListener("click", () => (logOutput.textContent = ""));

function appendLog(line) {
  logOutput.textContent += line + "\n";
  logOutput.scrollTop = logOutput.scrollHeight;
}

function setJobStatus(text, cls) {
  jobStatusEl.textContent = text;
  jobStatusEl.className = "job-status" + (cls ? " " + cls : "");
}

async function startJob(operation, target, service) {
  if (!target) {
    appendLog("⚠️  Informe um alvo.");
    return;
  }
  if (activeSource) {
    activeSource.close();
    activeSource = null;
  }
  setJobStatus("iniciando…", "running");
  appendLog(`⚡ Iniciando '${operation}' em ${target}…`);
  let job;
  try {
    job = await postJSON(`/api/run/${operation}`, { target, service: service || null });
  } catch (e) {
    appendLog("❌ " + e.message);
    setJobStatus("erro", "error");
    return;
  }
  streamJob(job.job_id, operation);
}

function streamJob(jobId, operation) {
  setJobStatus(`${operation} • rodando`, "running");
  const src = new EventSource(`/api/stream/${jobId}`);
  activeSource = src;

  src.addEventListener("log", (e) => appendLog(JSON.parse(e.data).line));
  src.addEventListener("status", (e) => {
    const s = JSON.parse(e.data).status;
    setJobStatus(`${operation} • ${s}`, s);
  });
  src.addEventListener("done", (e) => {
    const s = JSON.parse(e.data).status;
    setJobStatus(`${operation} • ${s}`, s);
    src.close();
    activeSource = null;
    if (currentView === "results") loadResults();
  });
  src.onerror = () => {
    setJobStatus(`${operation} • desconectado`, "error");
    src.close();
    activeSource = null;
  };
}

// Botões "Iniciar" das operações longas.
$$("[data-run]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const op = btn.dataset.run;
    const target = $("#" + btn.dataset.target).value.trim();
    const service = btn.dataset.service ? $("#" + btn.dataset.service).value : null;
    startJob(op, target, service);
  });
});

// ----------------------------------------------------------------------------
// Padrões
// ----------------------------------------------------------------------------
$("#pat-run").addEventListener("click", async () => {
  const target = $("#pat-target").value.trim();
  if (!target) return;
  const card = $("#pat-output-card");
  const out = $("#pat-output");
  card.classList.remove("hidden");
  out.textContent = "Buscando…";
  try {
    const data = await postJSON("/api/patterns", { target });
    out.textContent = JSON.stringify(data.result, null, 2);
  } catch (e) {
    out.textContent = "❌ " + e.message;
  }
});

// ----------------------------------------------------------------------------
// Payloads
// ----------------------------------------------------------------------------
let payloadKindsLoaded = false;
async function loadPayloadKinds() {
  if (payloadKindsLoaded) return;
  const sel = $("#payload-kind");
  try {
    const data = await getJSON("/api/generate/payloads");
    sel.innerHTML = "";
    (data.kinds || []).forEach((k) => {
      const o = document.createElement("option");
      o.value = k;
      o.textContent = k.toUpperCase();
      sel.appendChild(o);
    });
    payloadKindsLoaded = data.kinds && data.kinds.length > 0;
    if (!payloadKindsLoaded) sel.innerHTML = "<option>nenhum disponível</option>";
  } catch (e) {
    sel.innerHTML = `<option>erro: ${e.message}</option>`;
  }
}

$("#payload-run").addEventListener("click", async () => {
  const kind = $("#payload-kind").value;
  const card = $("#payload-output-card");
  const out = $("#payload-output");
  card.classList.remove("hidden");
  out.textContent = "Gerando…";
  try {
    const data = await postJSON("/api/generate/payloads", { kind });
    renderGroups(out, data.payloads);
  } catch (e) {
    out.textContent = "❌ " + e.message;
  }
});

// ----------------------------------------------------------------------------
// Web Shells
// ----------------------------------------------------------------------------
let shellLangsLoaded = false;
async function loadShellLangs() {
  if (shellLangsLoaded) return;
  const sel = $("#shell-lang");
  try {
    const data = await getJSON("/api/generate/webshell");
    sel.innerHTML = "";
    (data.langs || []).forEach((l) => {
      const o = document.createElement("option");
      o.value = l;
      o.textContent = l.toUpperCase();
      sel.appendChild(o);
    });
    shellLangsLoaded = data.langs && data.langs.length > 0;
    if (!shellLangsLoaded) sel.innerHTML = "<option>nenhuma disponível</option>";
  } catch (e) {
    sel.innerHTML = `<option>erro: ${e.message}</option>`;
  }
}

$("#shell-run").addEventListener("click", async () => {
  const lang = $("#shell-lang").value;
  const card = $("#shell-output-card");
  const out = $("#shell-output");
  card.classList.remove("hidden");
  out.textContent = "Gerando…";
  try {
    const data = await postJSON("/api/generate/webshell", { lang });
    renderGroups(out, data.shells);
  } catch (e) {
    out.textContent = "❌ " + e.message;
  }
});

// Renderiza {categoria: [itens]} em grupos com botão de copiar.
function renderGroups(container, groups) {
  container.innerHTML = "";
  if (!groups || typeof groups !== "object") {
    container.textContent = "Sem resultados.";
    return;
  }
  Object.entries(groups).forEach(([category, items]) => {
    const g = document.createElement("div");
    g.className = "group";
    const t = document.createElement("div");
    t.className = "group-title";
    t.textContent = category;
    g.appendChild(t);
    (items || []).forEach((item) => {
      const block = document.createElement("div");
      block.className = "codeblock";
      block.textContent = item;
      const copy = document.createElement("button");
      copy.className = "copy-btn";
      copy.textContent = "copiar";
      copy.addEventListener("click", () => {
        navigator.clipboard.writeText(item).then(() => {
          copy.textContent = "copiado!";
          setTimeout(() => (copy.textContent = "copiar"), 1200);
        });
      });
      block.appendChild(copy);
      g.appendChild(block);
    });
    container.appendChild(g);
  });
}

// ----------------------------------------------------------------------------
// IA / Assistente (SSE com deltas)
// ----------------------------------------------------------------------------
$$("#ai-tabs .tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    $$("#ai-tabs .tab").forEach((t) => t.classList.toggle("active", t === tab));
    $$('.tab-panel').forEach((p) =>
      p.classList.toggle("hidden", p.dataset.tab !== tab.dataset.tab)
    );
  });
});

function streamLLM(url, body, onDelta, onError, onDone) {
  fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(async (resp) => {
    if (!resp.ok || !resp.body) {
      onError((await safeDetail(resp)) || resp.statusText);
      return;
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        handleSSEBlock(block, onDelta, onError, onDone);
      }
    }
    onDone && onDone();
  }).catch((e) => onError(e.message));
}

function handleSSEBlock(block, onDelta, onError, onDone) {
  let event = "message";
  let data = "";
  block.split("\n").forEach((line) => {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  });
  if (!data) return;
  let parsed;
  try { parsed = JSON.parse(data); } catch { return; }
  if (event === "delta" && parsed.text) onDelta(parsed.text);
  else if (event === "error") onError(parsed.message);
  else if (event === "done") onDone && onDone();
}

// Chat
const chatLog = $("#chat-log");
function addMsg(text, cls) {
  const m = document.createElement("div");
  m.className = "msg " + cls;
  m.textContent = text;
  chatLog.appendChild(m);
  chatLog.scrollTop = chatLog.scrollHeight;
  return m;
}

function sendChat() {
  const input = $("#chat-input");
  const message = input.value.trim();
  if (!message) return;
  addMsg(message, "user");
  input.value = "";
  const bot = addMsg("…", "bot");
  let acc = "";
  streamLLM(
    "/api/llm/chat",
    { message },
    (t) => { acc += t; bot.textContent = acc; chatLog.scrollTop = chatLog.scrollHeight; },
    (err) => { bot.className = "msg err"; bot.textContent = "❌ " + err; },
    () => { if (!acc) bot.textContent = "(sem resposta)"; }
  );
}
$("#chat-send").addEventListener("click", sendChat);
$("#chat-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });

// Analisar
$("#analyze-run").addEventListener("click", () => {
  const target = $("#analyze-target").value.trim();
  if (!target) return;
  const out = $("#analyze-output");
  out.textContent = "";
  let acc = "";
  streamLLM(
    "/api/llm/analyze",
    { target_or_path: target },
    (t) => { acc += t; out.textContent = acc; },
    (err) => { out.textContent = "❌ " + err; },
    () => { if (!acc) out.textContent = "(sem resposta)"; }
  );
});

// ----------------------------------------------------------------------------
// Relatório (IA)
// ----------------------------------------------------------------------------
$("#report-run").addEventListener("click", () => {
  const target = $("#report-target").value.trim();
  if (!target) return;
  const card = $("#report-output-card");
  const out = $("#report-output");
  card.classList.remove("hidden");
  out.textContent = "";
  let acc = "";
  streamLLM(
    "/api/llm/report",
    { target },
    (t) => { acc += t; out.textContent = acc; },
    (err) => { out.textContent = "❌ " + err; },
    () => { if (!acc) out.textContent = "(sem resposta)"; }
  );
});

// ----------------------------------------------------------------------------
// Resultados (árvore + leitura de arquivo)
// ----------------------------------------------------------------------------
$("#results-refresh").addEventListener("click", loadResults);

async function loadResults() {
  const treeEl = $("#results-tree");
  treeEl.textContent = "Carregando…";
  try {
    const tree = await getJSON("/api/results");
    treeEl.innerHTML = "";
    const ul = document.createElement("ul");
    (tree.children || []).forEach((c) => ul.appendChild(renderTreeNode(c)));
    if (!ul.children.length) treeEl.textContent = "Nenhum resultado ainda.";
    else treeEl.appendChild(ul);
  } catch (e) {
    treeEl.textContent = "❌ " + e.message;
  }
}

function renderTreeNode(node) {
  const li = document.createElement("li");
  const span = document.createElement("span");
  span.className = "node " + node.type;
  if (node.type === "dir") {
    span.textContent = "📁 " + node.name;
    const childUl = document.createElement("ul");
    childUl.classList.add("hidden");
    (node.children || []).forEach((c) => childUl.appendChild(renderTreeNode(c)));
    span.addEventListener("click", () => childUl.classList.toggle("hidden"));
    li.appendChild(span);
    li.appendChild(childUl);
  } else {
    span.innerHTML = `📄 ${node.name} <span class="size">${fmtSize(node.size)}</span>`;
    span.addEventListener("click", () => {
      $$(".tree .node.active").forEach((n) => n.classList.remove("active"));
      span.classList.add("active");
      openFile(node.path, node.name);
    });
    li.appendChild(span);
  }
  return li;
}

async function openFile(path, name) {
  $("#file-title").textContent = name;
  const out = $("#file-content");
  out.textContent = "Carregando…";
  try {
    const r = await fetch(`/api/results/file?path=${encodeURIComponent(path)}`);
    if (!r.ok) throw new Error((await safeDetail(r)) || r.statusText);
    out.textContent = await r.text();
  } catch (e) {
    out.textContent = "❌ " + e.message;
  }
}

function fmtSize(bytes) {
  if (bytes == null) return "";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / 1024 / 1024).toFixed(1) + " MB";
}

// ----------------------------------------------------------------------------
// Config & Ferramentas
// ----------------------------------------------------------------------------
$("#config-refresh").addEventListener("click", loadConfig);
$("#tools-refresh").addEventListener("click", loadTools);

async function loadConfig() {
  const out = $("#config-output");
  out.textContent = "Carregando…";
  try {
    const cfg = await getJSON("/api/config");
    out.textContent = JSON.stringify(cfg, null, 2);
  } catch (e) {
    out.textContent = "❌ " + e.message;
  }
}

async function loadTools() {
  const el = $("#tools-list");
  el.textContent = "Carregando…";
  try {
    const data = await getJSON("/api/tools");
    el.innerHTML = "";
    (data.tools || []).forEach((t) => {
      const row = document.createElement("div");
      row.className = "tool-row";
      row.innerHTML = `
        <span class="name">${t.name}</span>
        <span class="desc">${t.description}</span>
        <span class="badge ${t.installed ? "ok" : "miss"}">${t.installed ? "instalado" : "ausente"}</span>`;
      el.appendChild(row);
    });
  } catch (e) {
    el.textContent = "❌ " + e.message;
  }
}

// ----------------------------------------------------------------------------
// Boot
// ----------------------------------------------------------------------------
switchView("enum");
