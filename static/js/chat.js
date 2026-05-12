
(function () {
  "use strict";

  const chatWindow = document.getElementById("chat-window");
  if (!chatWindow) return;

  const sendUrl = chatWindow.dataset.sendUrl;

  const form       = document.getElementById("chat-form");
  const textarea   = document.getElementById("chat-text");
  const sendBtn    = document.getElementById("send-btn");
  const messagesEl = document.getElementById("messages");

  function getCsrf() {
    const hidden = document.querySelector("input[name=csrfmiddlewaretoken]");
    if (hidden) return hidden.value;
    const m = document.cookie.match(/csrftoken=([^;]+)/);
    return m ? m[1] : "";
  }
  function escapeHtml(s) {
    return (s == null ? "" : String(s))
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function scrollToBottom() { messagesEl.scrollTop = messagesEl.scrollHeight; }

  function appendUserMessage(text) {
    const el = document.createElement("div");
    el.className = "msg msg-user";
    el.innerHTML = `<div class="msg-bubble"><div class="msg-content">${escapeHtml(text).replace(/\n/g, "<br>")}</div></div>`;
    messagesEl.appendChild(el);
    scrollToBottom();
  }
  function appendTyping() {
    const el = document.createElement("div");
    el.className = "msg msg-assistant typing-wrap";
    el.innerHTML = `<div class="msg-bubble">
      <div class="typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span>
      <span style="margin-left:6px">thinking…</span></div></div>`;
    messagesEl.appendChild(el); scrollToBottom();
    return el;
  }
  function renderCitations(meta) {
    if (!meta) return "";
    let out = "";
    if (Array.isArray(meta.citations) && meta.citations.length) {
      const items = meta.citations.map(c => {
        const parts = [];
        parts.push(`<strong>${escapeHtml(c.source || "?")}</strong>`);
        if (c.page)  parts.push(`page ${escapeHtml(c.page)}`);
        if (c.slide) parts.push(`slide ${escapeHtml(c.slide)}`);
        if (c.row)   parts.push(`row ${escapeHtml(c.row)}`);
        if (c.score != null) parts.push(`<span class="muted small">(score ${escapeHtml(c.score)})</span>`);
        return `<li>${parts.join(" · ")}</li>`;
      }).join("");
      out += `<details class="msg-citations"><summary>${meta.citations.length} source(s)</summary><ul>${items}</ul></details>`;
    }
    if (Array.isArray(meta.specialists) && meta.specialists.length) {
      const items = meta.specialists.map(s =>
        `<li><strong>${escapeHtml(s.agent)}</strong>: ${escapeHtml((s.answer || "").slice(0, 200))}</li>`
      ).join("");
      let validator = "";
      if (meta.validator) {
        validator = `<li><em>Validator — ${escapeHtml(meta.validator.agent)}:</em> ${escapeHtml((meta.validator.answer || "").slice(0, 200))}</li>`;
      }
      out += `<details class="msg-citations"><summary>Orchestrator trace (${meta.specialists.length} specialist(s))</summary><ul>${items}${validator}</ul></details>`;
    }
    return out;
  }
  function appendAssistantMessage(answerText, answerHtml, meta) {
    const body = (answerHtml && String(answerHtml).trim())
      ? String(answerHtml)
      : escapeHtml(answerText || "").replace(/\n/g, "<br>");
    const el = document.createElement("div");
    el.className = "msg msg-assistant";
    el.innerHTML = `<div class="msg-bubble">
        <div class="msg-content markdown-body">${body}</div>
        ${renderCitations(meta)}
      </div>`;
    messagesEl.appendChild(el); scrollToBottom();
  }

  // ---------- send ----------
  async function sendMessage(text) {
    const hint = document.querySelector(".msg-hint");
    if (hint) hint.remove();
    appendUserMessage(text);
    const typing = appendTyping();
    sendBtn.disabled = true;
    textarea.disabled = true;
    try {
      const resp = await fetch(sendUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrf() },
        body: JSON.stringify({ text }),
      });
      typing.remove();
      if (!resp.ok) {
        const msg = await resp.text();
        appendAssistantMessage("Error: " + (msg || resp.status), null, null);
      } else {
        const data = await resp.json();
        appendAssistantMessage(data.answer || "", data.answer_html, data.meta || null);
      }
    } catch (err) {
      typing.remove();
      appendAssistantMessage("Network error: " + err.message, null, null);
    } finally {
      sendBtn.disabled = false;
      textarea.disabled = false;
      textarea.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = (textarea.value || "").trim();
    if (!text) return;
    textarea.value = "";
    sendMessage(text);
  });
  textarea.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  // ---------- session upload (managed tracker) ----------
  const uploadForm = document.getElementById("session-upload-form");
  if (uploadForm) {
    const fileInput  = document.getElementById("session-file");
    const progressEl = document.getElementById("session-progress");
    const docListEl  = document.getElementById("session-doc-list");
    const countEl    = document.getElementById("docs-count");
    const panel      = document.getElementById("session-panel");
    const uploadUrl  = uploadForm.dataset.uploadUrl;
    const progressUrlTemplate = uploadForm.dataset.progressUrlTemplate;
    const docsUrl    = uploadForm.dataset.docsUrl;

    let activeTracker = null;

    async function refreshDocList() {
      try {
        const resp = await fetch(docsUrl, { credentials: "same-origin" });
        if (!resp.ok) return;
        const html = await resp.text();
        docListEl.innerHTML = html;
        const items = docListEl.querySelectorAll("ul.doc-list li");
        if (countEl) countEl.textContent = items.length;
      } catch (_) {}
    }

    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!fileInput.files || fileInput.files.length === 0) return;
      const fd = new FormData();
      for (const f of fileInput.files) fd.append("documents", f);

      try {
        const resp = await fetch(uploadUrl, {
          method: "POST",
          headers: { "X-CSRFToken": getCsrf() },
          body: fd,
        });
        if (!resp.ok) {
          progressEl.innerHTML = `<div class="alert alert-error">Upload failed (${resp.status}).</div>`;
          return;
        }
        const data = await resp.json();
        fileInput.value = "";
        if (panel && !panel.open) panel.open = true;

        if (activeTracker) activeTracker.stop();
        activeTracker = ProgressTracker.track(data.batch_id, progressEl, {
          progressUrlTemplate: progressUrlTemplate,
          onDone:   async () => { await refreshDocList(); },
          onFinish: () => { activeTracker = null; },
        });
      } catch (err) {
        progressEl.innerHTML = `<div class="alert alert-error">Network error: ${escapeHtml(err.message)}</div>`;
      }
    });
  }

  scrollToBottom();
})();
