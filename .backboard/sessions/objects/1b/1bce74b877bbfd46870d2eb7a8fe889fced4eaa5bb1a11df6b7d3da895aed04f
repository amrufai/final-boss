const findBtn = document.getElementById("find-btn");
const profileInput = document.getElementById("profile-input");
const statusPanel = document.getElementById("status-panel");
const errorPanel = document.getElementById("error-panel");
const resultsPanel = document.getElementById("results-panel");

const STEPS = ["scout", "strategist", "advocate", "critic", "revise"];
const STEP_DURATIONS_MS = [3500, 3000, 3000, 2500, 3000]; // rough pacing for the live status UI

function resetStatus() {
  statusPanel.classList.remove("hidden");
  STEPS.forEach((step) => {
    const row = statusPanel.querySelector(`[data-step="${step}"]`);
    row.classList.remove("active", "done");
  });
}

function setStepActive(index) {
  STEPS.forEach((step, i) => {
    const row = statusPanel.querySelector(`[data-step="${step}"]`);
    if (i < index) {
      row.classList.remove("active");
      row.classList.add("done");
    } else if (i === index) {
      row.classList.add("active");
      row.classList.remove("done");
    } else {
      row.classList.remove("active", "done");
    }
  });
}

function markAllDone() {
  STEPS.forEach((step) => {
    const row = statusPanel.querySelector(`[data-step="${step}"]`);
    row.classList.remove("active");
    row.classList.add("done");
  });
}

function showError(message) {
  errorPanel.textContent = message;
  errorPanel.classList.remove("hidden");
}

function hideError() {
  errorPanel.classList.add("hidden");
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderRawFindings(items) {
  const container = document.getElementById("tab-raw");
  if (!items || !items.length) {
    container.innerHTML = '<div class="empty-state">No opportunities found.</div>';
    return;
  }
  container.innerHTML = items
    .map((item) => {
      const link = item.source_link
        ? `<a class="source-link" href="${escapeHtml(item.source_link)}" target="_blank" rel="noopener">View source &rarr;</a>`
        : "";
      return `
        <div class="card">
          <h3>${escapeHtml(item.title)}</h3>
          <div class="meta">
            <span class="pill">${escapeHtml(item.organization || "Unknown org")}</span>
            <span class="pill type">${escapeHtml(item.type || "Opportunity")}</span>
            ${item.deadline ? `<span class="pill">Deadline: ${escapeHtml(item.deadline)}</span>` : ""}
          </div>
          ${item.eligibility ? `<p>${escapeHtml(item.eligibility)}</p>` : ""}
          ${link}
        </div>`;
    })
    .join("");
}

function renderRankedMatches(items) {
  const container = document.getElementById("tab-ranked");
  if (!items || !items.length) {
    container.innerHTML = '<div class="empty-state">No ranked matches.</div>';
    return;
  }
  container.innerHTML = items
    .map((item, i) => {
      const score = Number(item.fit_score) || 0;
      const pct = Math.max(0, Math.min(100, (score / 10) * 100));
      const link = item.source_link
        ? `<a class="source-link" href="${escapeHtml(item.source_link)}" target="_blank" rel="noopener">View source &rarr;</a>`
        : "";
      return `
        <div class="card">
          <h3><span class="rank-badge">${i + 1}</span>${escapeHtml(item.title)}</h3>
          <div class="meta">
            <span class="pill">${escapeHtml(item.organization || "Unknown org")}</span>
            <span class="pill type">${escapeHtml(item.type || "Opportunity")}</span>
            ${item.deadline ? `<span class="pill">Deadline: ${escapeHtml(item.deadline)}</span>` : ""}
          </div>
          ${item.why_this_fits ? `<div class="why-fit">${escapeHtml(item.why_this_fits)}</div>` : ""}
          <div class="fit-score-row">
            <div class="fit-bar-track"><div class="fit-bar-fill" style="width:${pct}%"></div></div>
            <span class="fit-score-label">${score}/10</span>
          </div>
          ${link}
        </div>`;
    })
    .join("");
}

function renderProse(elId, text) {
  const container = document.getElementById(elId);
  container.innerHTML = `<div class="prose-card">${escapeHtml(text || "No content returned.")}</div>`;
}

function renderCritique(items) {
  const container = document.getElementById("tab-critique");
  if (!items || !items.length) {
    container.innerHTML = '<div class="empty-state">No critique returned.</div>';
    return;
  }
  container.innerHTML = `<ul class="critique-list">${items
    .map((point) => `<li>${escapeHtml(point)}</li>`)
    .join("")}</ul>`;
}

function setupTabs() {
  const tabButtons = document.querySelectorAll(".tab-btn");
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
}
setupTabs();

let statusTimer = null;

function runStatusAnimation() {
  let index = 0;
  setStepActive(0);
  statusTimer = setInterval(() => {
    index += 1;
    if (index >= STEPS.length) {
      clearInterval(statusTimer);
      statusTimer = null;
      return;
    }
    setStepActive(index);
  }, 3000);
}

findBtn.addEventListener("click", async () => {
  const profile = profileInput.value.trim();
  if (!profile) {
    showError("Please describe your profile before searching.");
    return;
  }

  hideError();
  resultsPanel.classList.add("hidden");
  resetStatus();
  findBtn.disabled = true;
  findBtn.textContent = "Working...";
  runStatusAnimation();

  try {
    const response = await fetch("/api/scout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile }),
    });
    const data = await response.json();

    if (statusTimer) {
      clearInterval(statusTimer);
      statusTimer = null;
    }

    if (!response.ok) {
      showError(data.error || "Something went wrong while running the pipeline.");
      STEPS.forEach((step) => {
        statusPanel.querySelector(`[data-step="${step}"]`).classList.remove("active");
      });
      return;
    }

    markAllDone();
    renderRawFindings(data.raw_opportunities);
    renderRankedMatches(data.ranked_matches);
    renderProse("tab-draft", data.first_draft);
    renderCritique(data.critique);
    renderProse("tab-final", data.final_pitch);
    resultsPanel.classList.remove("hidden");
  } catch (err) {
    if (statusTimer) {
      clearInterval(statusTimer);
      statusTimer = null;
    }
    showError(`Network error: ${err.message}`);
  } finally {
    findBtn.disabled = false;
    findBtn.textContent = "Find Opportunities";
  }
});
