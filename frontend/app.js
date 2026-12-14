import { renderGarmentVisual } from "./garments.js";

const OCCASIONS = ["casual", "work", "formal", "date", "party", "travel", "workout"];
const WEATHER_TAGS = ["sunny", "mild", "cloudy", "rainy", "windy", "cold", "hot"];
const COLOR_OPTIONS = [
  { name: "black", hex: "#1F2024" },
  { name: "white", hex: "#F4F2EC" },
  { name: "ivory", hex: "#ECE7DC" },
  { name: "grey", hex: "#8F9499" },
  { name: "charcoal", hex: "#3B3E44" },
  { name: "navy", hex: "#24344D" },
  { name: "indigo", hex: "#2A3F5F" },
  { name: "olive", hex: "#5E6B4F" },
  { name: "sage", hex: "#8B9E87" },
  { name: "camel", hex: "#B58D63" },
  { name: "sand", hex: "#CFC2AC" },
  { name: "brown", hex: "#5C3D2E" },
  { name: "burgundy", hex: "#6E2C36" },
  { name: "terracotta", hex: "#B55D43" },
  { name: "mustard", hex: "#C49635" },
  { name: "neon", hex: "#C8FF00" },
];

const state = {
  wardrobe: [],
  preferences: {},
  savedOutfits: [],
  logs: [],
  occasion: "casual",
  condition: "mild",
  temperatureC: 18,
  lockedIds: [],
  lastOutfits: [],
  lastTrace: [],
  lastContext: null,
  wardrobeCat: "all",
  filterFavs: false,
  filterLaundry: false,
  searchQuery: "",
  savedFavOnly: false,
  modalPhotoData: "",
  prefColors: [],
  avoidColors: [],
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function toast(msg, type = "default") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s ease";
    setTimeout(() => el.remove(), 260);
  }, 3000);
}

function formatTemp(tempC) {
  if ((state.preferences.temperature_unit || "C") === "F") {
    return `${Math.round((tempC * 9) / 5 + 32)}°F`;
  }
  return `${Math.round(tempC)}°C`;
}

function escapeHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function titleCase(s) {
  return String(s || "")
    .replace(/-/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

// ---------------------------------------------------------------------------
// Initialization & Data Loading
// ---------------------------------------------------------------------------

async function init() {
  bindEvents();
  buildModalTagChips();
  await loadAll();
  try {
    const h = await api("/api/health");
    const statusText = document.getElementById("agent-status-text");
    statusText.textContent = h.llm_configured ? "3 Agents + Live LLM" : "3 AI Agents Ready";
  } catch {
    // ignore
  }
}

async function loadAll() {
  const [wRes, pRes, oRes, lRes] = await Promise.all([
    api("/api/wardrobe"),
    api("/api/preferences"),
    api("/api/outfits"),
    api("/api/logs"),
  ]);
  state.wardrobe = wRes.items || [];
  state.preferences = pRes.preferences || {};
  state.savedOutfits = oRes.outfits || [];
  state.logs = lRes.logs || [];

  document.getElementById("nav-wardrobe-count").textContent = state.wardrobe.length;
  document.getElementById("nav-saved-count").textContent = state.savedOutfits.length;
  document.getElementById("weather-city").value = state.preferences.default_city || "";
  document.getElementById("temp-display").textContent = formatTemp(state.temperatureC);

  renderLockDropdown();
  renderWardrobe();
  renderSavedOutfits();
  renderLogs();
  populatePreferencesForm();
}

// ---------------------------------------------------------------------------
// Tab Switching
// ---------------------------------------------------------------------------

function switchTab(tabId) {
  document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabId}`));
  if (tabId === "profile") {
    loadHealthAnalysis();
  }
  if (tabId === "lookbook") {
    loadLookbookAndLogs();
  }
}

async function loadLookbookAndLogs() {
  const [oRes, lRes] = await Promise.all([api("/api/outfits"), api("/api/logs")]);
  state.savedOutfits = oRes.outfits || [];
  state.logs = lRes.logs || [];
  document.getElementById("nav-saved-count").textContent = state.savedOutfits.length;
  renderSavedOutfits();
  renderLogs();
}

// ---------------------------------------------------------------------------
// Studio Controls & Recommendation Pipeline
// ---------------------------------------------------------------------------

function renderLockDropdown() {
  const sel = document.getElementById("lock-item-select");
  const available = state.wardrobe.filter((it) => !state.lockedIds.includes(it.id));
  sel.innerHTML = `<option value="">+ Lock a wardrobe piece...</option>` +
    available.map((it) => `<option value="${it.id}">${escapeHtml(it.name)} (${it.category})</option>`).join("");

  const list = document.getElementById("locked-list");
  list.innerHTML = state.lockedIds.map((id) => {
    const it = state.wardrobe.find((x) => x.id === id);
    if (!it) return "";
    return `<span class="locked-pill">
      ${escapeHtml(it.name)}
      <button type="button" data-unlock="${id}" aria-label="Remove lock">×</button>
    </span>`;
  }).join("");
  list.querySelectorAll("[data-unlock]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.lockedIds = state.lockedIds.filter((x) => x !== btn.dataset.unlock);
      renderLockDropdown();
    });
  });
}

async function fetchLiveWeather() {
  const city = document.getElementById("weather-city").value.trim();
  const fb = document.getElementById("weather-feedback");
  const btn = document.getElementById("btn-fetch-weather");
  btn.disabled = true;
  btn.textContent = "...";
  try {
    const res = await api(`/api/weather?city=${encodeURIComponent(city)}`);
    fb.style.display = "block";
    if (res.ok) {
      state.temperatureC = Math.round(res.temperature_c);
      state.condition = res.condition;
      document.getElementById("temp-slider").value = Math.max(-5, Math.min(38, state.temperatureC));
      document.getElementById("temp-display").textContent = formatTemp(state.temperatureC);
      document.querySelectorAll("#condition-chips .chip").forEach((c) => {
        c.classList.toggle("active", c.dataset.condition === state.condition);
      });
      fb.style.color = "var(--sage)";
      fb.textContent = `${res.city}: ${res.description}, ${formatTemp(res.temperature_c)} · Wind ${res.wind_kmh} km/h`;
    } else {
      fb.style.color = "var(--amber)";
      fb.textContent = res.error || "Could not fetch live weather.";
    }
  } catch (e) {
    fb.style.display = "block";
    fb.style.color = "var(--amber)";
    fb.textContent = e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "Live";
  }
}

async function runRecommendations() {
  const btn = document.getElementById("btn-recommend");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span><span>Agents Collaborating...</span>`;

  const payload = {
    occasion: state.occasion,
    weather_condition: state.condition,
    temperature_c: state.temperatureC,
    user_prompt: document.getElementById("user-prompt").value.trim(),
    locked_ids: state.lockedIds,
    include_laundry: document.getElementById("include-laundry").checked,
  };

  try {
    const res = await api("/api/recommend", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.lastOutfits = res.outfits || [];
    state.lastTrace = res.trace || [];
    state.lastContext = res.context || payload;

    renderPipelineTrace(res);
    renderRecommendations(res);
    if (res.outfits && res.outfits.length) {
      toast(`Generated ${res.outfits.length} audited outfits!`, "success");
    }
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<span>Run AI Styling Agents</span>`;
  }
}

function renderPipelineTrace(res) {
  const el = document.getElementById("pipeline-container");
  const trace = res.trace || [];
  if (!trace.length) {
    el.innerHTML = "";
    return;
  }
  const revTag = res.revisions > 0 ? ` · ${res.revisions} Revision Loop` : "";
  el.innerHTML = `
    <div class="pipeline-card">
      <div class="pipeline-header">
        <div>
          <strong style="font-size: 13px;">Multi-Agent Pipeline Trace</strong>
          <span style="font-size: 12px; color: var(--ink-muted); margin-left: 8px;">
            ${res.candidates_evaluated || 0} candidates evaluated${revTag}
          </span>
        </div>
        <span class="mini-badge" style="color: var(--sage); background: var(--sage-soft); border-color: transparent;">
          ${res.llm_enhanced ? "LLM Enriched" : "Local Multi-Agent Engine"}
        </span>
      </div>
      <div class="pipeline-steps">
        ${trace.map((step) => `
          <div class="agent-step ${step.status === "warning" ? "warning" : ""}">
            <div class="agent-step-top">
              <span class="agent-name">${escapeHtml(step.agent)}</span>
              <span class="agent-time">${step.duration_ms ? `${step.duration_ms}ms` : "done"}</span>
            </div>
            <div class="agent-role">${escapeHtml(step.role)}</div>
            <div class="agent-summary">${escapeHtml(step.summary)}</div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function renderRecommendations(res) {
  const container = document.getElementById("recommendations-container");
  const outfits = res.outfits || [];
  if (!outfits.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">!</div>
        <h3 class="empty-title">No outfits available</h3>
        <p class="empty-desc">${escapeHtml(res.message || "Try including laundry items or adding more pieces to your wardrobe.")}</p>
      </div>
    `;
    return;
  }

  container.innerHTML = `<div class="outfits-list">${outfits.map((o, idx) => renderOutfitCard(o, idx)).join("")}</div>`;

  // Wire actions
  container.querySelectorAll("[data-save-idx]").forEach((btn) => {
    btn.addEventListener("click", () => saveRecommendedOutfit(Number(btn.dataset.saveIdx)));
  });
  container.querySelectorAll("[data-wear-idx]").forEach((btn) => {
    btn.addEventListener("click", () => wearRecommendedOutfit(Number(btn.dataset.wearIdx)));
  });
  container.querySelectorAll(".swap-select").forEach((sel) => {
    sel.addEventListener("change", () => {
      if (!sel.value) return;
      swapItemInOutfit(Number(sel.dataset.outfitIdx), sel.dataset.oldId, sel.value);
    });
  });
}

function renderOutfitCard(o, idx) {
  const b = o.breakdown || {};
  const scoreClass = o.total_score >= 82 ? "" : "mid";
  const metricBar = (label, val) => {
    const v = Math.round(val || 0);
    const cls = v >= 80 ? "" : v >= 62 ? "mid" : "low";
    return `<div class="metric-item">
      <div class="metric-top"><span>${label}</span><strong>${v}</strong></div>
      <div class="metric-bar"><div class="metric-fill ${cls}" style="width:${v}%"></div></div>
    </div>`;
  };

  return `
    <article class="outfit-card ${idx === 0 ? "rank-1" : ""}">
      <div class="outfit-header">
        <div>
          <span class="rank-badge">${idx === 0 ? "Top Pick" : `Option #${idx + 1}`}</span>
          <h3 class="outfit-name">${escapeHtml(o.name)}</h3>
        </div>
        <div class="score-pill ${scoreClass}">
          <span class="score-num">${Math.round(o.total_score)}</span>
          <span class="score-label">Suitability</span>
        </div>
      </div>

      <div class="flatlay-grid">
        ${o.items.map((it) => {
          const alts = (o.swap_options && o.swap_options[it.id]) || [];
          return `
            <div class="flatlay-item">
              <div class="flatlay-visual">${renderGarmentVisual(it)}</div>
              <span class="flatlay-cat">${escapeHtml(it.category)}</span>
              <span class="flatlay-name">${escapeHtml(it.name)}</span>
              <span class="flatlay-color">
                <span class="color-dot" style="background:${it.color_hex};"></span>
                ${escapeHtml(titleCase(it.primary_color))} · ${escapeHtml(titleCase(it.fabric))}
              </span>
              ${alts.length ? `
                <select class="swap-select" data-outfit-idx="${idx}" data-old-id="${it.id}">
                  <option value="">Swap piece...</option>
                  ${alts.map((a) => `<option value="${a.id}">${escapeHtml(a.name)}</option>`).join("")}
                </select>
              ` : ""}
            </div>
          `;
        }).join("")}
      </div>

      <div class="breakdown-grid">
        ${metricBar("Weather", b.weather)}
        ${metricBar("Occasion", b.occasion)}
        ${metricBar("Harmony", b.harmony)}
        ${metricBar("Style Fit", b.preference)}
        ${metricBar("Freshness", b.freshness)}
      </div>

      <div class="outfit-reasoning">
        <strong>Stylist Note:</strong> ${escapeHtml(o.reasoning)}
      </div>

      ${o.warnings && o.warnings.length ? `
        <div class="outfit-warnings">
          ${o.warnings.map((w) => `<div class="warning-tag">⚠ ${escapeHtml(w)}</div>`).join("")}
        </div>
      ` : ""}

      <div class="outfit-actions">
        <button class="btn btn-secondary btn-sm" data-save-idx="${idx}" type="button">Save to Lookbook</button>
        <button class="btn btn-primary btn-sm" data-wear-idx="${idx}" type="button">Wear Today</button>
      </div>
    </article>
  `;
}

async function swapItemInOutfit(outfitIdx, oldId, newId) {
  const o = state.lastOutfits[outfitIdx];
  if (!o) return;
  const newIds = o.item_ids.map((id) => (id === oldId ? newId : id));
  try {
    const res = await api("/api/outfits/score", {
      method: "POST",
      body: JSON.stringify({
        item_ids: newIds,
        ...(state.lastContext || {}),
      }),
    });
    state.lastOutfits[outfitIdx] = res.outfit;
    renderRecommendations({ outfits: state.lastOutfits });
    toast("Outfit updated & re-scored by Suitability Critic!", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function saveRecommendedOutfit(idx) {
  const o = state.lastOutfits[idx];
  const ctx = state.lastContext || {};
  if (!o) return;
  try {
    await api("/api/outfits", {
      method: "POST",
      body: JSON.stringify({
        name: o.name,
        occasion: ctx.occasion || state.occasion,
        weather_condition: ctx.weather_condition || state.condition,
        temperature_c: ctx.temperature_c ?? state.temperatureC,
        item_ids: o.item_ids,
        total_score: o.total_score,
        breakdown: o.breakdown,
        reasoning: o.reasoning,
        warnings: o.warnings || [],
      }),
    });
    await loadLookbookAndLogs();
    toast(`Saved "${o.name}" to your Lookbook!`, "success");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function wearRecommendedOutfit(idx) {
  const o = state.lastOutfits[idx];
  if (!o) return;
  try {
    await api("/api/wear-items", {
      method: "POST",
      body: JSON.stringify({ item_ids: o.item_ids }),
    });
    await loadAll();
    toast(`Logged "${o.name}" as worn today!`, "success");
  } catch (e) {
    toast(e.message, "error");
  }
}

// ---------------------------------------------------------------------------
// Wardrobe CRUD & Filtering
// ---------------------------------------------------------------------------

function renderWardrobe() {
  const grid = document.getElementById("wardrobe-grid");
  const q = state.searchQuery.trim().toLowerCase();
  const filtered = state.wardrobe.filter((it) => {
    const cat = it.category === "one-piece" ? "dress" : it.category;
    if (state.wardrobeCat !== "all" && cat !== state.wardrobeCat) return false;
    if (state.filterFavs && !it.favorite) return false;
    if (state.filterLaundry && it.clean) return false;
    if (q) {
      const hay = `${it.name} ${it.primary_color} ${it.fabric} ${it.brand} ${it.category} ${it.subcategory}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">
      <div class="empty-icon">◇</div>
      <h3 class="empty-title">No matching items</h3>
      <p class="empty-desc">Try clearing a filter or add a new piece to your wardrobe.</p>
    </div>`;
    return;
  }

  grid.innerHTML = filtered.map((it) => `
    <article class="item-card ${it.clean ? "" : "dirty"}">
      <div class="item-stage">
        <div class="item-badges">
          <span class="mini-badge">${escapeHtml(titleCase(it.category))}</span>
          ${it.clean ? "" : `<span class="mini-badge laundry">Laundry</span>`}
        </div>
        <button class="fav-btn ${it.favorite ? "active" : ""}" data-fav-id="${it.id}" title="Toggle favorite">
          ${it.favorite ? "★" : "☆"}
        </button>
        ${renderGarmentVisual(it)}
      </div>
      <div class="item-body">
        <h3 class="item-name">${escapeHtml(it.name)}</h3>
        <div class="item-meta">
          <span class="color-dot" style="background:${it.color_hex}; vertical-align: middle; margin-right: 4px;"></span>
          ${escapeHtml(titleCase(it.primary_color))} · ${escapeHtml(titleCase(it.fabric))} · F${it.formality}/W${it.warmth}
        </div>
        <div class="item-tags">
          ${(it.occasions || []).slice(0, 3).map((occ) => `<span class="tiny-tag">${escapeHtml(titleCase(occ))}</span>`).join("")}
        </div>
        <div class="item-footer">
          <span>Worn ${it.wear_count || 0}×</span>
          <div class="item-actions">
            <button class="btn btn-ghost btn-sm" data-laundry-id="${it.id}" title="Toggle clean/laundry">
              ${it.clean ? "Clean" : "Wash"}
            </button>
            <button class="btn btn-ghost btn-sm" data-edit-id="${it.id}" title="Edit item">Edit</button>
            <button class="btn btn-ghost btn-danger-ghost btn-sm" data-del-id="${it.id}" title="Delete item">Del</button>
          </div>
        </div>
      </div>
    </article>
  `).join("");

  grid.querySelectorAll("[data-fav-id]").forEach((b) =>
    b.addEventListener("click", async () => {
      const it = state.wardrobe.find((x) => x.id === b.dataset.favId);
      if (!it) return;
      await api(`/api/wardrobe/${it.id}`, { method: "PUT", body: JSON.stringify({ favorite: !it.favorite }) });
      await loadAll();
    })
  );
  grid.querySelectorAll("[data-laundry-id]").forEach((b) =>
    b.addEventListener("click", async () => {
      const it = state.wardrobe.find((x) => x.id === b.dataset.laundryId);
      if (!it) return;
      await api(`/api/wardrobe/${it.id}`, { method: "PUT", body: JSON.stringify({ clean: !it.clean }) });
      await loadAll();
      toast(it.clean ? `Moved "${it.name}" to laundry.` : `"${it.name}" is clean & ready!`);
    })
  );
  grid.querySelectorAll("[data-edit-id]").forEach((b) =>
    b.addEventListener("click", () => {
      const it = state.wardrobe.find((x) => x.id === b.dataset.editId);
      if (it) openItemModal(it);
    })
  );
  grid.querySelectorAll("[data-del-id]").forEach((b) =>
    b.addEventListener("click", async () => {
      const it = state.wardrobe.find((x) => x.id === b.dataset.delId);
      if (!it || !confirm(`Remove "${it.name}" from your wardrobe?`)) return;
      await api(`/api/wardrobe/${it.id}`, { method: "DELETE" });
      state.lockedIds = state.lockedIds.filter((x) => x !== it.id);
      await loadAll();
      toast(`Deleted "${it.name}".`);
    })
  );
}

function buildModalTagChips() {
  const occEl = document.getElementById("modal-occasions");
  occEl.innerHTML = OCCASIONS.map((o) => `<button type="button" class="chip" data-val="${o}">${titleCase(o)}</button>`).join("");
  occEl.querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => c.classList.toggle("active")));

  const wxEl = document.getElementById("modal-weather");
  wxEl.innerHTML = WEATHER_TAGS.map((w) => `<button type="button" class="chip" data-val="${w}">${titleCase(w)}</button>`).join("");
  wxEl.querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => c.classList.toggle("active")));
}

function openItemModal(item = null, isParsedPrefill = false) {
  document.getElementById("modal-title").textContent = item && !isParsedPrefill ? "Edit Wardrobe Item" : "Add Wardrobe Item";
  document.getElementById("item-id").value = item && !isParsedPrefill ? item.id : "";
  document.getElementById("item-name").value = item?.name || "";
  document.getElementById("item-category").value = item?.category || "top";
  document.getElementById("item-subcategory").value = item?.subcategory || "shirt";
  document.getElementById("item-color").value = item?.primary_color || "navy";
  document.getElementById("item-hex").value = item?.color_hex || "#24344D";
  document.getElementById("item-fabric").value = item?.fabric || "cotton";
  document.getElementById("item-pattern").value = item?.pattern || "solid";
  document.getElementById("item-formality").value = item?.formality || 3;
  document.getElementById("item-formality-val").textContent = `${item?.formality || 3}/5`;
  document.getElementById("item-warmth").value = item?.warmth || 2;
  document.getElementById("item-warmth-val").textContent = `${item?.warmth || 2}/5`;
  document.getElementById("item-brand").value = item?.brand || "";
  document.getElementById("item-notes").value = item?.notes || "";
  document.getElementById("item-clean").checked = item ? item.clean !== false : true;
  document.getElementById("item-favorite").checked = Boolean(item?.favorite);
  document.getElementById("item-photo").value = "";
  state.modalPhotoData = item?.image_data || "";

  const occSet = new Set(item?.occasions || ["casual", "work"]);
  document.querySelectorAll("#modal-occasions .chip").forEach((c) => c.classList.toggle("active", occSet.has(c.dataset.val)));
  const wxSet = new Set(item?.weather_tags || ["mild", "sunny", "cloudy"]);
  document.querySelectorAll("#modal-weather .chip").forEach((c) => c.classList.toggle("active", wxSet.has(c.dataset.val)));

  document.getElementById("item-modal").classList.add("open");
}

function closeItemModal() {
  document.getElementById("item-modal").classList.remove("open");
}

async function handleQuickAdd() {
  const input = document.getElementById("quick-add-input");
  const text = input.value.trim();
  if (!text) return;
  try {
    const res = await api("/api/wardrobe/parse", {
      method: "POST",
      body: JSON.stringify({ text }),
    });
    input.value = "";
    openItemModal(res.parsed, true);
    toast("Wardrobe Agent parsed your description — review & save!", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function handleItemFormSubmit(e) {
  e.preventDefault();
  const id = document.getElementById("item-id").value;
  const occasions = [...document.querySelectorAll("#modal-occasions .chip.active")].map((c) => c.dataset.val);
  const weatherTags = [...document.querySelectorAll("#modal-weather .chip.active")].map((c) => c.dataset.val);

  const payload = {
    name: document.getElementById("item-name").value.trim(),
    category: document.getElementById("item-category").value,
    subcategory: document.getElementById("item-subcategory").value,
    primary_color: document.getElementById("item-color").value.trim() || "black",
    color_hex: document.getElementById("item-hex").value,
    fabric: document.getElementById("item-fabric").value,
    pattern: document.getElementById("item-pattern").value,
    formality: Number(document.getElementById("item-formality").value),
    warmth: Number(document.getElementById("item-warmth").value),
    occasions,
    weather_tags: weatherTags,
    brand: document.getElementById("item-brand").value.trim(),
    notes: document.getElementById("item-notes").value.trim(),
    clean: document.getElementById("item-clean").checked,
    favorite: document.getElementById("item-favorite").checked,
    image_data: state.modalPhotoData,
  };

  try {
    if (id) {
      await api(`/api/wardrobe/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast(`Updated "${payload.name}".`, "success");
    } else {
      await api("/api/wardrobe", { method: "POST", body: JSON.stringify(payload) });
      toast(`Added "${payload.name}" to your wardrobe!`, "success");
    }
    closeItemModal();
    await loadAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------------------------------------------------------------------------
// Saved Outfits & Agent Logs
// ---------------------------------------------------------------------------

function renderSavedOutfits() {
  const el = document.getElementById("saved-outfits-list");
  const list = state.savedFavOnly ? state.savedOutfits.filter((o) => o.is_favorite) : state.savedOutfits;
  if (!list.length) {
    el.innerHTML = `<div style="color: var(--ink-muted); font-size: 13px; padding: 18px 0;">No saved outfits yet. Generate outfits in the Studio and click "Save to Lookbook".</div>`;
    return;
  }
  el.innerHTML = list.map((o) => `
    <div class="saved-card">
      <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">
        <div>
          <strong style="font-family:var(--font-serif); font-size:17px;">${escapeHtml(o.name)}</strong>
          <div style="font-size:12px; color:var(--ink-muted);">
            ${escapeHtml(titleCase(o.occasion))} · ${formatTemp(o.temperature_c)} ${escapeHtml(o.weather_condition)} · Score ${Math.round(o.total_score)} · Worn ${o.worn_count}×
          </div>
        </div>
        <button class="btn btn-ghost btn-sm" data-sfav="${o.id}" style="font-size:16px; color:${o.is_favorite ? "var(--accent)" : "var(--ink-faint)"};">
          ${o.is_favorite ? "★" : "☆"}
        </button>
      </div>
      <div class="saved-items-strip">
        ${(o.items || []).map((it) => `<div class="strip-thumb" title="${escapeHtml(it.name)}">${renderGarmentVisual(it)}</div>`).join("")}
      </div>
      <div style="font-size:12.5px; color:var(--ink-muted); margin-bottom:10px;">${escapeHtml(o.reasoning)}</div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button class="btn btn-secondary btn-sm" data-swear="${o.id}">Wear Today</button>
        <button class="btn btn-ghost btn-danger-ghost btn-sm" data-sdel="${o.id}">Delete</button>
      </div>
    </div>
  `).join("");

  el.querySelectorAll("[data-sfav]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api(`/api/outfits/${b.dataset.sfav}/favorite`, { method: "POST" });
      await loadLookbookAndLogs();
    })
  );
  el.querySelectorAll("[data-swear]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api(`/api/outfits/${b.dataset.swear}/wear`, { method: "POST" });
      await loadAll();
      toast("Marked outfit & pieces as worn today!", "success");
    })
  );
  el.querySelectorAll("[data-sdel]").forEach((b) =>
    b.addEventListener("click", async () => {
      if (!confirm("Delete this saved outfit?")) return;
      await api(`/api/outfits/${b.dataset.sdel}`, { method: "DELETE" });
      await loadLookbookAndLogs();
      toast("Deleted saved outfit.");
    })
  );
}

function renderLogs() {
  const el = document.getElementById("agent-logs-list");
  if (!state.logs.length) {
    el.innerHTML = `<div style="color: var(--ink-muted); font-size: 13px;">Run the styling agents in Outfit Studio to inspect execution logs.</div>`;
    return;
  }
  el.innerHTML = state.logs.map((log) => `
    <div class="log-card">
      <div class="log-top">
        <span>${escapeHtml(titleCase(log.occasion))} · ${formatTemp(log.temperature_c)} ${escapeHtml(log.weather_condition)}</span>
        <span style="color:var(--sage);">Top ${Math.round(log.top_score || 0)}</span>
      </div>
      <div class="log-meta">
        ${log.candidates_evaluated} evaluated${log.revisions ? ` · ${log.revisions} revision` : ""} · ${escapeHtml((log.created_at || "").replace("T", " ").slice(0, 16))}
      </div>
      ${log.user_prompt ? `<div style="font-size:12px; margin-top:4px; font-style:italic;">"${escapeHtml(log.user_prompt)}"</div>` : ""}
    </div>
  `).join("");
}

// ---------------------------------------------------------------------------
// Style Profile & Wardrobe Health Analysis
// ---------------------------------------------------------------------------

function populatePreferencesForm() {
  const p = state.preferences;
  document.getElementById("pref-name").value = p.display_name || "";
  document.getElementById("pref-city").value = p.default_city || "";
  document.getElementById("pref-style").value = p.style_profile || "smart-casual";
  document.getElementById("pref-fit").value = p.fit_preference || "tailored";
  document.getElementById("pref-comfort").value = p.comfort_priority || 3;
  document.getElementById("comfort-val").textContent = `${p.comfort_priority || 3}/5`;
  document.getElementById("pref-unit").value = p.temperature_unit || "C";
  document.getElementById("pref-rules").value = p.custom_rules || "";

  state.prefColors = [...(p.preferred_colors || [])];
  state.avoidColors = [...(p.avoided_colors || [])];
  renderColorSwatches();
}

function renderColorSwatches() {
  const prefEl = document.getElementById("pref-colors-grid");
  prefEl.innerHTML = COLOR_OPTIONS.map((c) => `
    <button type="button" class="swatch-chip ${state.prefColors.includes(c.name) ? "active" : ""}" data-pcolor="${c.name}">
      <span class="color-dot" style="background:${c.hex};"></span>${titleCase(c.name)}
    </button>
  `).join("");
  prefEl.querySelectorAll("[data-pcolor]").forEach((b) =>
    b.addEventListener("click", () => {
      const n = b.dataset.pcolor;
      state.prefColors = state.prefColors.includes(n) ? state.prefColors.filter((x) => x !== n) : [...state.prefColors, n];
      renderColorSwatches();
    })
  );

  const avoidEl = document.getElementById("avoid-colors-grid");
  avoidEl.innerHTML = COLOR_OPTIONS.map((c) => `
    <button type="button" class="swatch-chip avoid ${state.avoidColors.includes(c.name) ? "active" : ""}" data-acolor="${c.name}">
      <span class="color-dot" style="background:${c.hex};"></span>${titleCase(c.name)}
    </button>
  `).join("");
  avoidEl.querySelectorAll("[data-acolor]").forEach((b) =>
    b.addEventListener("click", () => {
      const n = b.dataset.acolor;
      state.avoidColors = state.avoidColors.includes(n) ? state.avoidColors.filter((x) => x !== n) : [...state.avoidColors, n];
      renderColorSwatches();
    })
  );
}

async function handleSavePreferences(e) {
  e.preventDefault();
  try {
    const res = await api("/api/preferences", {
      method: "PUT",
      body: JSON.stringify({
        display_name: document.getElementById("pref-name").value.trim(),
        default_city: document.getElementById("pref-city").value.trim(),
        style_profile: document.getElementById("pref-style").value,
        fit_preference: document.getElementById("pref-fit").value,
        comfort_priority: Number(document.getElementById("pref-comfort").value),
        temperature_unit: document.getElementById("pref-unit").value,
        preferred_colors: state.prefColors,
        avoided_colors: state.avoidColors,
        custom_rules: document.getElementById("pref-rules").value.trim(),
      }),
    });
    state.preferences = res.preferences;
    document.getElementById("temp-display").textContent = formatTemp(state.temperatureC);
    toast("Style preferences saved!", "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function loadHealthAnalysis() {
  const container = document.getElementById("health-analysis-container");
  try {
    const { analysis: a } = await api("/api/wardrobe/analyze");
    const maxCat = Math.max(1, ...Object.values(a.counts_by_category || {}));
    const maxOcc = Math.max(1, ...Object.values(a.occasion_coverage || {}));

    container.innerHTML = `
      <div class="stat-row">
        <div class="stat-box"><div class="stat-val">${a.health_score}</div><div class="stat-lbl">Health Score</div></div>
        <div class="stat-box"><div class="stat-val">${a.clean_items}/${a.total_items}</div><div class="stat-lbl">Ready to Wear</div></div>
        <div class="stat-box"><div class="stat-val">${a.neutral_ratio}%</div><div class="stat-lbl">Neutrals Ratio</div></div>
      </div>

      <h3 class="card-title">Category Breakdown</h3>
      <div class="bar-list">
        ${Object.entries(a.counts_by_category).map(([cat, count]) => `
          <div class="bar-row">
            <span>${titleCase(cat)}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${(count / maxCat) * 100}%"></div></div>
            <strong style="text-align:right;">${count}</strong>
          </div>
        `).join("")}
      </div>

      <h3 class="card-title">Occasion Coverage</h3>
      <div class="bar-list">
        ${Object.entries(a.occasion_coverage).map(([occ, count]) => `
          <div class="bar-row">
            <span>${titleCase(occ)}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${(count / maxOcc) * 100}%; background: var(--accent);"></div></div>
            <strong style="text-align:right;">${count}</strong>
          </div>
        `).join("")}
      </div>

      <h3 class="card-title">Wardrobe Manager Recommendations</h3>
      ${a.gaps.length ? a.gaps.map((g) => `
        <div class="gap-item ${g.severity}">
          <div class="gap-title">${escapeHtml(g.title)}</div>
          <div class="gap-desc">${escapeHtml(g.suggestion)}</div>
        </div>
      `).join("") : `<div style="color:var(--sage); font-size:13px; margin-bottom:14px;">Well-rounded wardrobe! No critical gaps detected.</div>`}

      ${a.underworn_gems?.length ? `
        <h3 class="card-title" style="margin-top:16px;">Under-Worn Gems</h3>
        <div class="chip-group">
          ${a.underworn_gems.map((g) => `
            <span class="chip" style="cursor:default;">
              <span class="color-dot" style="background:${g.color_hex};"></span>
              ${escapeHtml(g.name)} (${g.wear_count}×)
            </span>
          `).join("")}
        </div>
      ` : ""}
    `;
  } catch (err) {
    container.innerHTML = `<div style="color:var(--danger);">${escapeHtml(err.message)}</div>`;
  }
}

// ---------------------------------------------------------------------------
// Event Binding
// ---------------------------------------------------------------------------

function bindEvents() {
  document.querySelectorAll(".nav-tab").forEach((btn) =>
    btn.addEventListener("click", () => switchTab(btn.dataset.tab))
  );

  document.querySelectorAll("#occasion-chips .chip").forEach((chip) =>
    chip.addEventListener("click", () => {
      state.occasion = chip.dataset.occasion;
      document.querySelectorAll("#occasion-chips .chip").forEach((c) => c.classList.toggle("active", c === chip));
    })
  );

  document.querySelectorAll("#condition-chips .chip").forEach((chip) =>
    chip.addEventListener("click", () => {
      state.condition = chip.dataset.condition;
      document.querySelectorAll("#condition-chips .chip").forEach((c) => c.classList.toggle("active", c === chip));
    })
  );

  document.getElementById("temp-slider").addEventListener("input", (e) => {
    state.temperatureC = Number(e.target.value);
    document.getElementById("temp-display").textContent = formatTemp(state.temperatureC);
  });

  document.getElementById("btn-fetch-weather").addEventListener("click", fetchLiveWeather);

  document.getElementById("lock-item-select").addEventListener("change", (e) => {
    const val = e.target.value;
    if (val && !state.lockedIds.includes(val)) {
      state.lockedIds.push(val);
      renderLockDropdown();
    }
    e.target.value = "";
  });

  document.getElementById("btn-recommend").addEventListener("click", runRecommendations);
  document.getElementById("btn-empty-recommend").addEventListener("click", runRecommendations);

  // Wardrobe
  document.getElementById("btn-add-item").addEventListener("click", () => openItemModal(null));
  document.getElementById("btn-quick-add").addEventListener("click", handleQuickAdd);
  document.getElementById("quick-add-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); handleQuickAdd(); }
  });

  document.querySelectorAll("#wardrobe-cat-filters .chip").forEach((chip) =>
    chip.addEventListener("click", () => {
      state.wardrobeCat = chip.dataset.cat;
      document.querySelectorAll("#wardrobe-cat-filters .chip").forEach((c) => c.classList.toggle("active", c === chip));
      renderWardrobe();
    })
  );

  document.getElementById("filter-favorites").addEventListener("click", (e) => {
    state.filterFavs = !state.filterFavs;
    e.currentTarget.classList.toggle("active", state.filterFavs);
    renderWardrobe();
  });

  document.getElementById("filter-laundry").addEventListener("click", (e) => {
    state.filterLaundry = !state.filterLaundry;
    e.currentTarget.classList.toggle("active", state.filterLaundry);
    renderWardrobe();
  });

  document.getElementById("wardrobe-search").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderWardrobe();
  });

  // Saved
  document.getElementById("saved-fav-toggle").addEventListener("click", (e) => {
    state.savedFavOnly = !state.savedFavOnly;
    e.currentTarget.classList.toggle("active", state.savedFavOnly);
    renderSavedOutfits();
  });

  // Modal
  document.getElementById("btn-close-modal").addEventListener("click", closeItemModal);
  document.getElementById("btn-cancel-modal").addEventListener("click", closeItemModal);
  document.getElementById("item-modal").addEventListener("click", (e) => {
    if (e.target.id === "item-modal") closeItemModal();
  });
  document.getElementById("item-formality").addEventListener("input", (e) => {
    document.getElementById("item-formality-val").textContent = `${e.target.value}/5`;
  });
  document.getElementById("item-warmth").addEventListener("input", (e) => {
    document.getElementById("item-warmth-val").textContent = `${e.target.value}/5`;
  });
  document.getElementById("item-photo").addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 2.5 * 1024 * 1024) {
      toast("Image must be under 2.5 MB.", "error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => { state.modalPhotoData = String(reader.result || ""); };
    reader.readAsDataURL(file);
  });
  document.getElementById("item-form").addEventListener("submit", handleItemFormSubmit);

  // Architecture Modal
  document.getElementById("btn-open-arch").addEventListener("click", openArchModal);
  document.getElementById("btn-close-arch").addEventListener("click", () => {
    document.getElementById("arch-modal").classList.remove("open");
  });
  document.getElementById("arch-modal").addEventListener("click", (e) => {
    if (e.target.id === "arch-modal") e.currentTarget.classList.remove("open");
  });

  // Preferences
  document.getElementById("pref-comfort").addEventListener("input", (e) => {
    document.getElementById("comfort-val").textContent = `${e.target.value}/5`;
  });
  document.getElementById("prefs-form").addEventListener("submit", handleSavePreferences);
}

async function openArchModal() {
  const modal = document.getElementById("arch-modal");
  const body = document.getElementById("arch-modal-body");
  modal.classList.add("open");
  body.innerHTML = `<div style="color:var(--ink-muted);">Loading architecture metadata...</div>`;
  try {
    const docs = await api("/api/docs");
    body.innerHTML = `
      <p style="margin-top:0; color:var(--ink-muted);">
        <strong>${escapeHtml(docs.name)}</strong> · v${escapeHtml(docs.version)}<br/>
        ${escapeHtml(docs.architecture)}
      </p>
      <div class="chip-group" style="margin-bottom:16px;">
        <span class="chip" style="cursor:default;">Python 3.13 + Flask</span>
        <span class="chip" style="cursor:default;">SQLite Persistence</span>
        <span class="chip" style="cursor:default;">Multi-Agent Orchestration</span>
        <span class="chip" style="cursor:default;">Open-Meteo Live Weather</span>
        <span class="chip" style="cursor:default;">Docker &amp; Gunicorn</span>
        <span class="chip" style="cursor:default;">Automated Unit Tests</span>
      </div>
      <h3 class="card-title">Specialized Agents</h3>
      <div style="display:flex; flex-direction:column; gap:8px; margin-bottom:16px;">
        ${docs.agents.map((a, i) => `
          <div class="agent-step">
            <div class="agent-name">${i + 1}. ${escapeHtml(a.name)}</div>
            <div class="agent-summary">${escapeHtml(a.responsibility)}</div>
          </div>
        `).join("")}
      </div>
      <h3 class="card-title">REST API Endpoints</h3>
      <div style="max-height:210px; overflow-y:auto; border:1px solid var(--border); border-radius:10px; padding:8px 12px; background:var(--surface-hover);">
        ${docs.endpoints.map((ep) => `
          <div style="display:grid; grid-template-columns:82px 1fr; gap:8px; padding:5px 0; border-bottom:1px solid var(--border); font-size:12px;">
            <code style="color:var(--accent); font-weight:600;">${escapeHtml(ep.method)}</code>
            <div><code>${escapeHtml(ep.path)}</code> — <span style="color:var(--ink-muted);">${escapeHtml(ep.summary)}</span></div>
          </div>
        `).join("")}
      </div>
      <div style="margin-top:12px; font-size:12px; color:var(--ink-muted); display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
        <span>Raw JSON spec: <a href="/api/docs" target="_blank" style="color:var(--accent);">/api/docs</a></span>
        <span>Health probe: <a href="/api/health" target="_blank" style="color:var(--accent);">/api/health</a></span>
      </div>
    `;
  } catch (e) {
    body.innerHTML = `<div style="color:var(--danger);">${escapeHtml(e.message)}</div>`;
  }
}

init();
