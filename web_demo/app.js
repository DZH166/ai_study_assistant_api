const state = { conversationId: null };
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);

function toast(text) {
  const element = $("#toast");
  element.textContent = text;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 2600);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error(`服务返回了无法解析的内容（HTTP ${response.status}）`);
  }
  if (!response.ok || body.success === false) {
    throw new Error(body.message || body.error?.detail || `请求失败（HTTP ${response.status}）`);
  }
  return body.data;
}

function escapeHtml(value = "") {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setConnection(ok, text) {
  $("#connectionDot").className = `dot ${ok ? "ok" : "error"}`;
  $("#connectionText").textContent = text;
}

async function refreshStatus() {
  try {
    const data = await api("/health");
    const config = data.config;
    const knowledgeBase = data.knowledge_base;
    setConnection(true, "后端已连接");
    $("#modelMode").textContent = config.use_mock_llm ? "本地模拟" : "真实模型";
    $("#kbReady").textContent = knowledgeBase.ready ? "索引已就绪" : "等待构建";
    $("#documentCount").textContent = knowledgeBase.document_count;
    $("#chunkCount").textContent = knowledgeBase.chunk_count;
    $("#indexVersion").textContent = knowledgeBase.version || "-";
  } catch (error) {
    setConnection(false, "后端连接失败");
    toast(error.message);
  }
}

$$('.nav-item').forEach((button) => {
  button.addEventListener("click", () => {
    $$('.nav-item').forEach((item) => item.classList.remove("active"));
    $$('.view').forEach((view) => view.classList.remove("active"));
    button.classList.add("active");
    $(`#view-${button.dataset.view}`).classList.add("active");
    if (button.dataset.view === "knowledge") loadDocuments();
  });
});

function appendMessage(role, text) {
  const root = $("#messages");
  root.querySelector(".empty-state")?.remove();
  const element = document.createElement("div");
  element.className = `message ${role}`;
  element.textContent = text;
  root.appendChild(element);
  root.scrollTop = root.scrollHeight;
  return element;
}

function renderSources(results) {
  const root = $("#chatSources");
  if (!results?.length) {
    root.innerHTML = '<p class="muted">本次回答暂无来源。</p>';
    return;
  }
  root.innerHTML = results.map((item) => `
    <div class="source-item">
      <strong>${escapeHtml(item.title || "知识库资料")}</strong>
      <span>${escapeHtml(item.section || "")}${item.final_score ? ` · 综合分 ${item.final_score}` : ""}</span>
    </div>`).join("");
}

function renderPendingTool(toolResults) {
  const root = $("#pendingTool");
  const pending = toolResults?.find((item) => item.execution_status === "pending_confirmation");
  if (!pending) {
    root.innerHTML = '<p class="muted">当前没有需要确认的写入操作。</p>';
    return;
  }
  root.innerHTML = `
    <div class="source-item">
      <strong>${escapeHtml(pending.tool_name)}</strong>
      <span>${escapeHtml(pending.confirmation_message || "该操作会修改系统状态")}</span>
      <div class="confirm-actions">
        <button class="button primary" data-tool-decision="approve">确认执行</button>
        <button class="button secondary" data-tool-decision="reject">拒绝</button>
      </div>
    </div>`;
  root.querySelector('[data-tool-decision="approve"]').addEventListener("click", () => confirmTool(pending.confirmation_id, true));
  root.querySelector('[data-tool-decision="reject"]').addEventListener("click", () => confirmTool(pending.confirmation_id, false));
}

async function confirmTool(confirmationId, approved) {
  try {
    const result = await api("/tools/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirmation_id: confirmationId, approved }),
    });
    $("#pendingTool").innerHTML = `<div class="notice">${approved ? "操作已确认执行" : "操作已拒绝"}：${escapeHtml(result.execution_status)}</div>`;
    toast(approved ? "工具执行完成" : "已拒绝工具操作");
  } catch (error) {
    toast(error.message);
  }
}

async function sendChat() {
  const input = $("#chatInput");
  const message = input.value.trim();
  if (!message) return toast("请先输入问题");
  const button = $("#sendChat");
  button.disabled = true;
  appendMessage("user", message);
  const pending = appendMessage("assistant", "正在思考并检查是否需要调用知识库…");
  try {
    const payload = { message, mode: $("#chatMode").value, temperature: 0.3 };
    if (state.conversationId) payload.conversation_id = state.conversationId;
    const data = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    pending.textContent = data.answer;
    state.conversationId = data.conversation_id;
    $("#conversationId").textContent = data.conversation_id;
    $("#historyRounds").textContent = data.history_rounds;
    $("#memoryStatus").textContent = data.memory_summary_used ? "已使用摘要记忆" : "未使用";
    $("#toolStatus").textContent = data.tool_used ? `已调用 ${data.tool_calls_count} 个工具` : "未使用";
    const knowledgeTool = data.tool_results?.find((item) => item.tool_name === "search_knowledge_base");
    renderSources(knowledgeTool?.result?.matches || []);
    renderPendingTool(data.tool_results);
    $("#chatDevDetail").textContent = JSON.stringify({ model: data.model, usage: data.usage, tool_results: data.tool_results, fallback: data.fallback_used }, null, 2);
    input.value = "";
  } catch (error) {
    pending.textContent = `请求失败：${error.message}`;
    pending.classList.add("error");
  } finally {
    button.disabled = false;
  }
}

$("#sendChat").addEventListener("click", sendChat);
$("#chatInput").addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") sendChat();
});
$("#newConversation").addEventListener("click", () => {
  state.conversationId = null;
  $("#conversationId").textContent = "未开始";
  $("#historyRounds").textContent = "0";
  $("#messages").innerHTML = '<div class="empty-state">已开始新对话。</div>';
  renderSources([]);
  renderPendingTool([]);
  toast("已开始新对话");
});

async function loadDocuments() {
  try {
    const data = await api("/knowledge-base/documents");
    const rows = $("#documentRows");
    rows.innerHTML = data.documents.length ? data.documents.map((document) => `
      <tr>
        <td><strong>${escapeHtml(document.file_name)}</strong><br><span class="muted">${escapeHtml(document.title)}</span></td>
        <td>${escapeHtml(document.file_type.toUpperCase())}</td><td>${document.page_count ?? "-"}</td>
        <td>${document.ocr_used ? "已使用" : "未使用"}</td><td><span class="tag">${escapeHtml(document.status)}</span></td>
        <td>${document.protected
          ? '<span class="muted">内置资料</span>'
          : `<button class="danger-link" data-delete="${document.document_id}">删除</button>`}</td>
      </tr>`).join("") : '<tr><td colspan="6" class="muted">暂无资料。</td></tr>';
    $$('[data-delete]').forEach((button) => button.addEventListener("click", () => deleteDocument(button.dataset.delete)));
  } catch (error) {
    toast(error.message);
  }
}

async function uploadFile(file) {
  if (!file) return;
  const progress = $("#uploadProgress");
  progress.textContent = `正在上传并解析 ${file.name}…`;
  const form = new FormData();
  form.append("file", file);
  try {
    const data = await api("/knowledge-base/documents/upload", { method: "POST", body: form });
    progress.textContent = data.message || "文档已索引";
    toast("上传和索引完成");
    await Promise.all([loadDocuments(), refreshStatus()]);
  } catch (error) {
    progress.textContent = `失败：${error.message}`;
  }
}

$("#chooseFile").addEventListener("click", () => $("#fileInput").click());
$("#fileInput").addEventListener("change", (event) => uploadFile(event.target.files[0]));
const uploadZone = $("#uploadZone");
["dragenter", "dragover"].forEach((name) => uploadZone.addEventListener(name, (event) => { event.preventDefault(); uploadZone.classList.add("drag"); }));
["dragleave", "drop"].forEach((name) => uploadZone.addEventListener(name, (event) => { event.preventDefault(); uploadZone.classList.remove("drag"); }));
uploadZone.addEventListener("drop", (event) => uploadFile(event.dataTransfer.files[0]));

async function deleteDocument(id) {
  if (!confirm("确认删除这份上传资料并重建索引吗？")) return;
  try {
    await api(`/knowledge-base/documents/${id}`, { method: "DELETE" });
    toast("文档已删除");
    await Promise.all([loadDocuments(), refreshStatus()]);
  } catch (error) {
    toast(error.message);
  }
}

$("#refreshDocuments").addEventListener("click", loadDocuments);
$("#rebuildIndex").addEventListener("click", async () => {
  if (!confirm("确认重新解析全部资料并重建索引吗？构建期间可能需要等待。")) return;
  const button = $("#rebuildIndex");
  button.disabled = true;
  try {
    await api("/knowledge-base/rebuild", { method: "POST" });
    toast("索引重建完成");
    await Promise.all([loadDocuments(), refreshStatus()]);
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
  }
});

function renderCandidates(rootId, items, scoreKey = "score") {
  const root = $(rootId);
  root.innerHTML = items?.length ? items.map((item) => `
    <div class="candidate"><strong>#${item.rank || ""} ${escapeHtml(item.title)}</strong>
    <span class="score">${scoreKey === "score" ? `分数 ${item.score}` : `RRF ${item.rrf_score ?? "-"} · 重排 ${item.rerank_score ?? "-"}`}</span>
    <p>${escapeHtml(item.snippet)}</p></div>`).join("") : '<p class="muted">没有候选。</p>';
}

$("#runDebug").addEventListener("click", async () => {
  const question = $("#debugQuestion").value.trim();
  if (!question) return toast("请输入调试问题");
  try {
    const data = await api("/knowledge-base/search/debug", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, top_k: 6 }),
    });
    const debug = data.debug;
    $("#debugSummary").textContent = data.status === "matched" ? `最终选中 ${data.retrieved_count} 条资料；重排状态：${debug.reranker_status}` : `未找到可用资料：${debug.rejection_reason}`;
    renderCandidates("#bm25Results", debug.bm25_candidates);
    renderCandidates("#vectorResults", debug.vector_candidates);
    renderCandidates("#fusedResults", debug.fused_candidates, "rrf");
  } catch (error) { toast(error.message); }
});

$("#runEvaluation").addEventListener("click", async () => {
  const button = $("#runEvaluation");
  button.disabled = true;
  try {
    const data = await api("/knowledge-base/evaluation/run", { method: "POST" });
    const metrics = data.metrics;
    $("#metricRecall").textContent = `${(metrics.recall_at_k * 100).toFixed(1)}%`;
    $("#metricMrr").textContent = metrics.mrr.toFixed(3);
    $("#metricSource").textContent = `${(metrics.source_hit_rate * 100).toFixed(1)}%`;
    $("#metricRefusal").textContent = `${(metrics.refusal_accuracy * 100).toFixed(1)}%`;
    $("#evaluationRows").innerHTML = data.details.map((item) => `
      <tr><td>${escapeHtml(item.question)}</td><td>${escapeHtml(item.expected_paths.join(", ") || "应拒答")}</td>
      <td>${escapeHtml(item.returned_paths.join(", ") || "无")}</td><td class="${item.passed ? "pass" : "fail"}">${item.passed ? "通过" : "未通过"}</td></tr>`).join("");
    toast("评估运行完成");
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
});

refreshStatus();
