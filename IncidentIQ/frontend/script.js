const API = "/api";
let currentIncidentId = null;

// ---------------- utilities ----------------
function $(sel, root = document) { return root.querySelector(sel); }
function $all(sel, root = document) { return [...root.querySelectorAll(sel)]; }

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.add("hidden"), 2600);
}

function fmtDate(iso) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    });
  } catch { return iso; }
}

async function api(path, opts = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

// ---------------- tabs ----------------
$all(".tab").forEach(tab => {
  tab.addEventListener("click", () => {
    $all(".tab").forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    $all(".view").forEach(v => v.classList.remove("active"));
    $(`#view-${tab.dataset.view}`).classList.add("active");
    if (tab.dataset.view === "incidents") loadIncidents();
    if (tab.dataset.view === "memory") loadMemory();
  });
});

// ---------------- stats ----------------
async function loadStats() {
  try {
    const s = await api("/memory/stats");
    $("#statTotal").textContent = s.total_incidents_learned;
    $("#statSolutions").textContent = s.successful_solutions;
    $("#statRepeated").textContent = s.repeated_problems;
    const chipRow = $("#statServices");
    if (s.services.length === 0) {
      chipRow.innerHTML = `<span class="dim">none yet</span>`;
    } else {
      chipRow.innerHTML = s.services.map(s2 => `<span class="chip">${escapeHtml(s2)}</span>`).join("");
    }
  } catch (e) { console.error(e); }
}

function escapeHtml(str) {
  const d = document.createElement("div");
  d.textContent = str ?? "";
  return d.innerHTML;
}

// ---------------- report / analyze ----------------
$("#incidentForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const fd = new FormData(form);
  const payload = Object.fromEntries(fd.entries());

  const submitBtn = form.querySelector("button[type=submit]");
  submitBtn.disabled = true;
  submitBtn.textContent = "Analyzing…";

  try {
    const incident = await api("/incidents", { method: "POST", body: JSON.stringify(payload) });
    currentIncidentId = incident.id;
    const analysis = await api(`/incidents/${incident.id}/analyze`, { method: "POST" });
    renderAnalysis(analysis);
    toast("Incident analyzed");
  } catch (err) {
    toast("Error: " + err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Analyze incident";
  }
});

function renderAnalysis(a) {
  $("#analysisEmpty").classList.add("hidden");
  const box = $("#analysisResult");
  box.classList.remove("hidden");

  const confLabel = { high: "High confidence — memory match", medium: "Medium confidence — memory match", low: "Low confidence — no memory match" }[a.confidence];

  const recallHtml = a.recall_results.length
    ? a.recall_results.map(r => `
        <div class="recall-item">
          <div class="recall-top">
            <span class="recall-title">${escapeHtml(r.record.title)} <span class="dim">· ${escapeHtml(r.record.service)}</span></span>
            <span class="recall-score">match ${r.score.toFixed(2)}</span>
          </div>
          <div class="recall-meta">Root cause: ${escapeHtml(r.record.root_cause)}</div>
          <div class="recall-meta">Fix: ${escapeHtml(r.record.solution)}</div>
        </div>
      `).join("")
    : `<p class="dim">No matches yet — this looks new to IncidentIQ.</p>`;

  box.innerHTML = `
    <span class="confidence-badge ${a.confidence}">${confLabel}</span>

    <div class="compare">
      <div class="compare-col">
        <h4>Without Hindsight — generic triage</h4>
        <ul>${a.possible_causes.map(c => `<li>${escapeHtml(c)}</li>`).join("")}</ul>
      </div>
      <div class="compare-col ${a.has_memory_match ? "memory-col" : ""}">
        <h4>${a.has_memory_match ? "With Hindsight — memory recall" : "Memory recall"}</h4>
        ${recallHtml}
      </div>
    </div>

    <div class="recommendation-box"><strong>Recommendation:</strong> ${escapeHtml(a.recommendation)}</div>

    <div class="compare-col" style="margin-bottom:14px;">
      <h4>Suggested investigation steps</h4>
      <ul>${a.investigation_steps.map(s => `<li>${escapeHtml(s)}</li>`).join("")}</ul>
    </div>

    <div class="analyze-actions">
      <button class="primary-btn" id="openResolveBtn">Mark resolved &amp; teach IncidentIQ</button>
    </div>
  `;

  $("#openResolveBtn").addEventListener("click", () => openResolveModal(a.incident.id));
}

// ---------------- incidents list ----------------
async function loadIncidents() {
  const list = $("#incidentsList");
  list.innerHTML = `<p class="dim">Loading…</p>`;
  try {
    const incidents = await api("/incidents");
    if (incidents.length === 0) {
      list.innerHTML = `<div class="empty-state"><div class="empty-icon">◇</div><p>No incidents reported yet.</p></div>`;
      return;
    }
    list.innerHTML = incidents.map(inc => `
      <div class="incident-card">
        <div class="incident-card-main">
          <div class="incident-card-title"><span class="sev-dot sev-${inc.severity}"></span>${escapeHtml(inc.title)}</div>
          <div class="incident-card-meta">
            <span>${escapeHtml(inc.service)}</span>
            <span>${escapeHtml(inc.environment)}</span>
            <span>${fmtDate(inc.created_at)}</span>
          </div>
          <div class="incident-card-err">${escapeHtml(inc.error_message)}</div>
        </div>
        <div class="card-actions">
          <span class="status-pill ${inc.status === "resolved" ? "resolved" : "open"}">${escapeHtml(inc.status)}</span>
          ${inc.status !== "resolved" ? `<button class="ghost-btn small" data-resolve="${inc.id}">Resolve</button>` : ""}
        </div>
      </div>
    `).join("");

    $all("[data-resolve]").forEach(btn => {
      btn.addEventListener("click", () => openResolveModal(btn.dataset.resolve));
    });
  } catch (e) {
    list.innerHTML = `<p class="dim">Failed to load incidents.</p>`;
  }
}
$("#refreshIncidentsBtn").addEventListener("click", loadIncidents);

// ---------------- memory list ----------------
async function loadMemory() {
  const list = $("#memoryList");
  list.innerHTML = `<p class="dim">Loading…</p>`;
  try {
    const records = await api("/memory");
    if (records.length === 0) {
      list.innerHTML = `<div class="empty-state"><div class="empty-icon">◇</div><p>Memory is empty. Resolve an incident, or click "Seed demo memory" above.</p></div>`;
      return;
    }
    records.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
    list.innerHTML = records.map(r => `
      <div class="memory-card">
        <div class="incident-card-main">
          <div class="memory-title">${escapeHtml(r.title)} <span class="dim">· ${escapeHtml(r.service)}</span></div>
          <div class="memory-meta">${escapeHtml(r.environment)} · learned ${fmtDate(r.created_at)}</div>
          <div class="memory-field"><b>Root cause:</b> ${escapeHtml(r.root_cause)}</div>
          <div class="memory-field"><b>Solution:</b> ${escapeHtml(r.solution)}</div>
          ${r.lessons_learned ? `<div class="memory-field"><b>Lesson:</b> ${escapeHtml(r.lessons_learned)}</div>` : ""}
        </div>
      </div>
    `).join("");
  } catch (e) {
    list.innerHTML = `<p class="dim">Failed to load memory.</p>`;
  }
  loadStats();
}
$("#refreshMemoryBtn").addEventListener("click", loadMemory);

// ---------------- resolve modal ----------------
function openResolveModal(incidentId) {
  currentIncidentId = incidentId;
  $("#resolveForm").reset();
  $("#resolveModal").classList.remove("hidden");
}
$("#resolveModalClose").addEventListener("click", () => $("#resolveModal").classList.add("hidden"));
$("#resolveModal").addEventListener("click", (e) => {
  if (e.target.id === "resolveModal") $("#resolveModal").classList.add("hidden");
});

$("#resolveForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  try {
    await api(`/incidents/${currentIncidentId}/resolve`, { method: "POST", body: JSON.stringify(payload) });
    $("#resolveModal").classList.add("hidden");
    toast("Stored in Hindsight memory");
    loadStats();
    if ($("#view-incidents").classList.contains("active")) loadIncidents();
    if ($("#view-memory").classList.contains("active")) loadMemory();
  } catch (err) {
    toast("Error: " + err.message);
  }
});

// ---------------- seed / reset ----------------
$("#seedBtn").addEventListener("click", async () => {
  try {
    const res = await api("/memory/seed", { method: "POST" });
    toast(`Seeded ${res.seeded} incidents into memory`);
    loadStats();
    if ($("#view-memory").classList.contains("active")) loadMemory();
  } catch (err) {
    toast("Error: " + err.message);
  }
});

$("#resetBtn").addEventListener("click", async () => {
  if (!confirm("This wipes all incidents and memory. Continue?")) return;
  try {
    await api("/memory/reset", { method: "POST" });
    toast("Reset complete");
    loadStats();
    $("#analysisResult").classList.add("hidden");
    $("#analysisEmpty").classList.remove("hidden");
    if ($("#view-incidents").classList.contains("active")) loadIncidents();
    if ($("#view-memory").classList.contains("active")) loadMemory();
  } catch (err) {
    toast("Error: " + err.message);
  }
});

// ---------------- init ----------------
loadStats();
