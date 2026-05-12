/* ProgressTracker — poll an ingestion batch and render a subtle progress bar.
 *
 * HARDENING NOTES:
 * - Stops polling on ANY terminal state (done or failed), not just on
 *   data.done. Previous version could loop forever if the backend flagged
 *   failed but the client only watched 'done'.
 * - Stops polling after STALL_POLLS consecutive polls with zero progress,
 *   so a stuck batch no longer hammers the server forever.
 * - Stops polling after MAX_ERRORS consecutive HTTP / network errors.
 * - Exposes stop() so the UI can abort from outside (page unload, cancel).
 * - Always attaches a page-unload handler that calls stop().
 */
(function (global) {
  "use strict";

  const POLL_MS       = 1000;
  const STALL_POLLS   = 120;   // 120 × 1 s = 2 min with zero progress → give up
  const MAX_ERRORS    = 5;

  function escapeHtml(s) {
    return (s == null ? "" : String(s))
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function render(el, data, extra) {
    extra = extra || {};
    const pct = Math.max(0, Math.min(100, data.percent || 0));
    const processed = data.processed || 0;
    const total = data.total || 0;
    const failed = data.failed || 0;
    const current = escapeHtml(data.current || "");
    const label = total
      ? `${processed} / ${total} processed` + (failed ? ` · ${failed} failed` : "")
      : "Starting…";

    let stateClass;
    if (data.status === "failed" || extra.forceFailed) stateClass = "state-failed";
    else if (data.done)                                 stateClass = "state-done";
    else                                                stateClass = "state-running";

    el.innerHTML = `
      <div class="progress-card ${stateClass}">
        <div class="progress-row">
          <span class="progress-label">${label}</span>
          <span class="progress-pct">${pct}%</span>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
        ${current && !data.done && !extra.forceFailed ? `<div class="progress-current">Indexing <code>${current}</code>…</div>` : ""}
        ${(data.status === "failed" || extra.forceFailed)
            ? `<div class="progress-error">${escapeHtml(extra.errorMessage || data.error || "Batch did not complete.")}</div>`
            : ""}
      </div>
    `;
  }

  function track(batchId, containerEl, opts) {
    opts = opts || {};
    const pollMs   = opts.pollMs || POLL_MS;
    const tmpl     = opts.progressUrlTemplate || "";
    if (!tmpl) {
      console.error("ProgressTracker: missing progressUrlTemplate");
      return { stop: () => {} };
    }
    const url = tmpl.replace(/\/0\/progress\/?$/, `/${batchId}/progress/`);

    let stopped          = false;
    let errors           = 0;
    let stallCount       = 0;
    let lastProcessed    = -1;
    let lastStatus       = null;
    let lastData         = null;
    let timer            = null;

    function stop() {
      stopped = true;
      if (timer) { clearTimeout(timer); timer = null; }
      window.removeEventListener("beforeunload", stop);
    }
    window.addEventListener("beforeunload", stop);

    function finish(reason, errorMessage) {
      if (stopped) return;
      stopped = true;
      if (timer) { clearTimeout(timer); timer = null; }
      const base = lastData || { processed: 0, total: 0, percent: 0 };
      render(containerEl, base, { forceFailed: reason === "failed", errorMessage });
      if (typeof opts.onFinish === "function") opts.onFinish(reason, lastData);
      if (reason === "done" && typeof opts.onDone === "function") opts.onDone(lastData);
    }

    async function poll() {
      if (stopped) return;
      try {
        const resp = await fetch(url, { credentials: "same-origin" });
        if (resp.status === 404) {
          finish("failed", "Batch not found (server may have been restarted).");
          return;
        }
        if (!resp.ok) {
          errors += 1;
          if (errors >= MAX_ERRORS) {
            finish("failed", `Progress check failed (${resp.status}) repeatedly. Giving up.`);
            return;
          }
        } else {
          errors = 0;
          const data = await resp.json();
          lastData = data;

          // Detect stall: no forward movement AND status hasn't changed
          if (data.processed === lastProcessed && data.status === lastStatus) {
            stallCount += 1;
          } else {
            stallCount = 0;
          }
          lastProcessed = data.processed;
          lastStatus    = data.status;

          render(containerEl, data);

          // Terminal conditions - cover both "done" and "failed"
          if (data.status === "done" || data.status === "failed" || data.done) {
            if (data.status === "failed") {
              finish("failed", data.error || "Batch failed.");
            } else {
              finish("done");
            }
            return;
          }

          if (stallCount >= STALL_POLLS) {
            finish("failed",
              "No progress detected for 2 minutes. The worker appears to have stopped. " +
              "Check the server logs for errors.");
            return;
          }
        }
      } catch (err) {
        errors += 1;
        if (errors >= MAX_ERRORS) {
          finish("failed", "Network error while polling progress.");
          return;
        }
      }
      timer = setTimeout(poll, pollMs);
    }

    render(containerEl, {
      status: "running", processed: 0, total: 0, percent: 0,
      current: "", done: false,
    });
    poll();

    return { stop };
  }

  global.ProgressTracker = { track };
})(window);
