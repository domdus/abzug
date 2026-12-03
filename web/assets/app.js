/* Abzug frontend — no framework, no build step. */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const state = {
  session: null,
  selected: new Set(),
  splits: new Set(), // page ids where a new document starts
  targets: [],
  polling: null,
};

const api = {
  async call(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch { /* keep status */ }
      throw new Error(detail);
    }
    return res.status === 204 ? null : res.json();
  },
};

/* ------------------------------------------------------------------ toasts */
function toast(message, kind = "info", ms = 4200) {
  const el = document.createElement("div");
  el.className = "toast";
  el.dataset.kind = kind;
  el.textContent = message;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), ms);
}

/* ------------------------------------------------------------------ theme */
const THEMES = ["auto", "light", "dark"];
function applyTheme(name) {
  document.documentElement.dataset.theme = name;
  localStorage.setItem("abzug-theme", name);
}
applyTheme(localStorage.getItem("abzug-theme") || "auto");
$("#btn-theme").addEventListener("click", () => {
  const cur = document.documentElement.dataset.theme;
  applyTheme(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
});

$("#btn-shortcuts").addEventListener("click", () => $("#shortcuts").showModal());
$("#btn-shortcuts-2").addEventListener("click", () => $("#shortcuts").showModal());

/* ------------------------------------------------------------------ status */
function setStatus(kind, text) {
  const pill = $("#scan-status");
  pill.dataset.state = kind;
  $("#scan-status-text").textContent = text;
}

/* ------------------------------------------------------------------ load */
async function loadTargets() {
  try {
    state.targets = (await api.call("/api/targets")).targets;
  } catch {
    state.targets = [];
  }
}

async function loadHistory() {
  try {
    const { sessions } = await api.call("/api/sessions?limit=12");
    const list = $("#history");
    list.innerHTML = "";
    for (const s of sessions) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.innerHTML = `<span>${new Date(s.created * 1000).toLocaleString("de-DE", {
        day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
      })}</span><span class="count">${s.page_count} S.</span>`;
      if (state.session && state.session.id === s.id) btn.setAttribute("aria-current", "true");
      btn.addEventListener("click", () => openSession(s.id));
      li.append(btn);
      list.append(li);
    }
  } catch (err) {
    console.warn(err);
  }
}

/* ------------------------------------------------------------------ render */
function pageUrl(pid) {
  return `/api/sessions/${state.session.id}/pages/${pid}/image`;
}

function renderPages() {
  const wrap = $("#pages");
  const pages = state.session?.pages || [];
  $("#page-count").textContent = pages.length ? `${pages.length} Seite${pages.length === 1 ? "" : "n"}` : "Keine Seiten";
  $("#empty").hidden = pages.length > 0;
  wrap.hidden = pages.length === 0;
  wrap.innerHTML = "";

  pages.forEach((page, index) => {
    // split marker before this page (and after the last one handled below)
    if (index > 0 || state.splits.has(page.id)) {
      const marker = document.createElement("button");
      marker.type = "button";
      marker.className = "split-marker";
      marker.dataset.active = String(state.splits.has(page.id));
      marker.title = state.splits.has(page.id) ? "Trenner entfernen" : "Hier neues Dokument beginnen";
      marker.setAttribute("aria-label", marker.title);
      marker.innerHTML = state.splits.has(page.id) ? '<span class="split-label">Trenner</span>' : "";
      marker.addEventListener("click", (ev) => {
        ev.stopPropagation();
        toggleSplit(page.id);
      });
      wrap.append(marker);
    }

    const el = document.createElement("article");
    el.className = "page";
    el.tabIndex = 0;
    el.dataset.pid = String(page.id);
    el.setAttribute("role", "option");
    el.setAttribute("aria-selected", String(state.selected.has(page.id)));
    el.innerHTML = `
      <div class="page-thumb">
        <img src="${pageUrl(page.id)}" alt="Seite ${index + 1}" loading="lazy"
             style="transform: rotate(${page.rotation}deg)">
      </div>
      <div class="page-foot">
        <span>${String(index + 1).padStart(2, "0")}</span>
        <span class="page-tools">
          <button type="button" data-act="rotate" title="90° drehen" aria-label="Seite drehen">
            <svg class="ico" aria-hidden="true"><use href="#i-rotate-cw"/></svg>
          </button>
          <button type="button" data-act="delete" title="Seite löschen" aria-label="Seite löschen">
            <svg class="ico" aria-hidden="true"><use href="#i-trash-2"/></svg>
          </button>
        </span>
      </div>`;

    el.addEventListener("click", (ev) => {
      if (ev.target.closest("[data-act]")) return;
      toggleSelect(page.id, ev);
    });
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        toggleSelect(page.id, ev);
      }
    });
    el.querySelector('[data-act="rotate"]').addEventListener("click", () => rotatePage(page.id));
    el.querySelector('[data-act="delete"]').addEventListener("click", () => deletePage(page.id));
    wrap.append(el);
  });

  updateToolbar();
  renderDocuments();
}

function updateToolbar() {
  const count = state.selected.size;
  $("#btn-rotate").disabled = count === 0;
  $("#btn-delete").disabled = count === 0;
  $("#btn-split").disabled = (state.session?.pages?.length || 0) === 0;
  $("#btn-export").disabled = count === 0 || !$("#export-target").value;
  $("#selection-info").textContent = count ? `${count} ausgewählt` : "";
  $("#btn-retry").hidden = state.session?.status !== "error" || state.session?.busy;
}

/* ------------------------------------------------------------------ actions */
function toggleSelect(pid, ev) {
  if (ev && (ev.metaKey || ev.ctrlKey || ev.shiftKey)) {
    state.selected.has(pid) ? state.selected.delete(pid) : state.selected.add(pid);
  } else if (state.selected.size === 1 && state.selected.has(pid)) {
    state.selected.clear();
  } else {
    state.selected = new Set([pid]);
  }
  renderPages();
}

function toggleSplit(pid) {
  state.splits.has(pid) ? state.splits.delete(pid) : state.splits.add(pid);
  renderPages();
}

async function rotatePage(pid) {
  try {
    await api.call(`/api/pages/${pid}/rotate`, { method: "POST", body: JSON.stringify({ delta: 90 }) });
    const page = state.session.pages.find((p) => p.id === pid);
    if (page) page.rotation = (page.rotation + 90) % 360;
    renderPages();
  } catch (err) {
    toast(`Drehen fehlgeschlagen: ${err.message}`, "error");
  }
}

async function deletePage(pid) {
  try {
    await api.call(`/api/pages/${pid}`, { method: "DELETE" });
    state.session.pages = state.session.pages.filter((p) => p.id !== pid);
    state.selected.delete(pid);
    state.splits.delete(pid);
    renderPages();
  } catch (err) {
    toast(`Löschen fehlgeschlagen: ${err.message}`, "error");
  }
}

function groupsFromSplits(pages, splits) {
  const groups = [];
  let current = [];
  pages.forEach((page, index) => {
    if (index > 0 && splits.has(page.id)) {
      if (current.length) groups.push(current);
      current = [];
    }
    current.push(page.id);
  });
  if (current.length) groups.push(current);
  return groups;
}

async function splitDocuments() {
  const pages = state.session?.pages || [];
  if (!pages.length) return;
  const groups = groupsFromSplits(pages, state.splits);
  const payload = {
    groups: groups.map((ids, i) => ({ name: `Dokument ${i + 1}`, pages: ids })),
  };
  try {
    const { documents } = await api.call(`/api/sessions/${state.session.id}/split`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.session.documents = documents;
    renderDocuments();
    toast(`${documents.length} Dokument${documents.length === 1 ? "" : "e"} vorbereitet`, "ok");
    $("#documents").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    toast(`Aufteilen fehlgeschlagen: ${err.message}`, "error");
  }
}

/* ------------------------------------------------------------------ documents */
function renderDocuments() {
  const docs = state.session?.documents || [];
  const section = $("#documents");
  section.hidden = docs.length === 0;
  const list = $("#document-list");
  list.innerHTML = "";

  docs.forEach((doc, index) => {
    const card = document.createElement("article");
    card.className = "doc-card";
    card.innerHTML = `
      <div class="doc-head">
        <span class="doc-badge">${String(index + 1).padStart(2, "0")}</span>
        <input class="doc-name" value="${doc.name}" aria-label="Dokumentname">
      </div>
      <div class="doc-meta">${doc.page_ids.length} Seite${doc.page_ids.length === 1 ? "" : "n"} · PDF</div>
      <div class="doc-actions">
        <a class="btn btn-sm" href="/api/documents/${doc.id}/pdf" target="_blank" rel="noopener">Ansehen</a>
        <a class="btn btn-sm" href="/api/documents/${doc.id}/pdf?download=1">Herunterladen</a>
        ${state.targets.map((t) => `<button class="btn btn-sm" data-export="${t.id}">→ ${t.label}</button>`).join("")}
      </div>
      <div class="doc-state" data-state=""></div>`;

    const nameInput = card.querySelector(".doc-name");
    nameInput.addEventListener("change", async () => {
      const name = nameInput.value.trim() || doc.name;
      try {
        await api.call(`/api/documents/${doc.id}`, {
          method: "PATCH",
          body: JSON.stringify({ name }),
        });
        doc.name = name;
      } catch (err) {
        toast(`Name nicht gespeichert: ${err.message}`, "error");
      }
    });

    card.querySelectorAll("[data-export]").forEach((btn) => {
      btn.addEventListener("click", () => exportDocument(doc, btn.dataset.export, card));
    });

    const last = doc.exports?.[doc.exports.length - 1];
    if (last) showExportState(card, last.status, `${last.target}: ${last.message || last.status}`);

    list.append(card);
  });
}

function showExportState(card, status, text) {
  const el = card.querySelector(".doc-state");
  el.dataset.state = status;
  el.textContent = text;
}

async function exportDocument(doc, target, card) {
  const targetInfo = state.targets.find((t) => t.id === target);
  showExportState(card, "running", `Übertragung nach ${targetInfo?.label || target} läuft …`);
  try {
    const res = await api.call(`/api/documents/${doc.id}/export`, {
      method: "POST",
      body: JSON.stringify({ target }),
    });
    const label = targetInfo?.label || target;
    const text = `${label}: ${res.message || res.status}`;
    showExportState(card, res.status, text);
    const kind = res.status === "accepted" ? "ok" : res.status === "error" ? "error" : "info";
    toast(text, kind, 6000);
  } catch (err) {
    showExportState(card, "error", `${target}: ${err.message}`);
    toast(`Übertragung fehlgeschlagen: ${err.message}`, "error");
  }
}

/* ------------------------------------------------------------------ session */
async function openSession(sid) {
  stopPolling();
  try {
    const data = await api.call(`/api/sessions/${sid}`);
    state.session = data;
    state.selected.clear();
    state.splits.clear();
    renderPages();
    loadHistory();
    if (data.busy) {
      setStatus("running", "Scan läuft …");
      startPolling(sid);
    } else if (data.status === "error") {
      // Alte Fehlermeldung nicht als aktuellen Zustand zeigen: erst prüfen,
      // ob das Gerät inzwischen wieder frei ist.
      const live = await api.call("/api/status").catch(() => null);
      const free = live?.scanner?.reachable && live?.scanner?.state === "Idle";
      if (free) {
        setStatus("idle", "Bereit – Gerät frei");
        if (data.message) toast("Letzter Lauf fehlgeschlagen: " + data.message, "info", 8000);
      } else {
        setStatus("error", "Gerät blockiert");
        if (data.message) toast(data.message, "error", 9000);
      }
    } else {
      setStatus("idle", "Bereit");
    }
  } catch (err) {
    toast(`Sitzung nicht ladbar: ${err.message}`, "error");
  }
}

function stopPolling() {
  if (state.polling) clearInterval(state.polling);
  state.polling = null;
}

function startPolling(sid) {
  stopPolling();
  let lastCount = state.session?.pages?.length ?? 0;
  let lastDocCount = state.session?.documents?.length ?? 0;
  state.polling = setInterval(async () => {
    try {
      const data = await api.call(`/api/sessions/${sid}`);
      const pagesChanged = data.pages.length !== lastCount;
      const docsChanged = data.documents.length !== lastDocCount;
      state.session = data;
      if (data.busy && data.message) {
        // Live-Meldung der Scansteuerung ("warte 10 s", "Einzug meldet leer" …)
        setStatus("running", data.message.length > 60 ? `${data.message.slice(0, 57)}…` : data.message);
      } else if (pagesChanged) {
        setStatus("running", `${data.pages.length} Seite${data.pages.length === 1 ? "" : "n"} …`);
      }
      if (pagesChanged) {
        lastCount = data.pages.length;
      }
      if (pagesChanged || docsChanged) {
        lastDocCount = data.documents.length;
        renderPages();
      }
      if (!data.busy) {
        stopPolling();
        refreshDeviceChip();
        if (data.status === "error") {
          setStatus("error", "Scan fehlgeschlagen");
          toast(data.message || "Scan fehlgeschlagen", "error", 9000);
        } else {
          setStatus("done", `${data.pages.length} Seite${data.pages.length === 1 ? "" : "n"} gescannt`);
        }
        loadHistory();
      }
    } catch {
      stopPolling();
      setStatus("error", "Verbindung verloren");
    }
  }, 700);
}

/* ------------------------------------------------------------------ scan */
$("#scan-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = new FormData(ev.currentTarget);
  const btn = $("#btn-scan");
  btn.disabled = true;
  setStatus("running", "Scan wird gestartet …");
  try {
    const { session: sid } = await api.call("/api/scan", {
      method: "POST",
      body: JSON.stringify({
        source: form.get("source"),
        resolution: Number(form.get("resolution")),
        mode: form.get("mode"),
        max_pages: Number(form.get("max_pages")),
      }),
    });
    await openSession(sid);
  } catch (err) {
    setStatus("error", "Start fehlgeschlagen");
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
});

/* ------------------------------------------------------------------ keyboard */
document.addEventListener("keydown", (ev) => {
  const typing = /^(input|select|textarea)$/i.test(ev.target.tagName);
  if (typing) return;
  if (ev.key === "Escape") { state.selected.clear(); renderPages(); return; }
  if (ev.key === "?") { $("#shortcuts").showModal(); return; }

  const key = ev.key.toLowerCase();
  if (key === "s") { ev.preventDefault(); $("#scan-form").requestSubmit(); }
  else if (key === "a") {
    ev.preventDefault();
    (state.session?.pages || []).forEach((p) => state.selected.add(p.id));
    renderPages();
  } else if (key === "t") {
    if (!state.selected.size) return;
    const first = (state.session?.pages || []).find((p) => state.selected.has(p.id));
    if (first) toggleSplit(first.id);
  } else if (key === "e") {
    ev.preventDefault();
    exportSelection();
  } else if (key === "r") {
    [...state.selected].forEach((pid) => rotatePage(pid));
  } else if (ev.key === "Delete") {
    if (!state.selected.size) return;
    if (confirm(`${state.selected.size} Seite(n) löschen?`)) {
      [...state.selected].forEach((pid) => deletePage(pid));
    }
  }
});

$("#btn-rotate").addEventListener("click", () => [...state.selected].forEach((pid) => rotatePage(pid)));
$("#btn-delete").addEventListener("click", () => {
  if (!state.selected.size) return;
  if (confirm(`${state.selected.size} Seite(n) löschen?`)) {
    [...state.selected].forEach((pid) => deletePage(pid));
  }
});
$("#btn-split").addEventListener("click", splitDocuments);

// Ein fehlgeschlagener Lauf lässt sich mit denselben Einstellungen wiederholen.
$("#btn-retry").addEventListener("click", async () => {
  const s = state.session;
  if (!s) return;
  setStatus("running", "Scan wird erneut gestartet …");
  try {
    const { session: sid } = await api.call("/api/scan", {
      method: "POST",
      body: JSON.stringify({ source: s.source, resolution: s.resolution, mode: s.mode, max_pages: 30 }),
    });
    await openSession(sid);
  } catch (err) {
    setStatus("error", "Start fehlgeschlagen");
    toast(err.message, "error");
  }
});

/* ------------------------------------------------------------------ Vorschaugroesse */
const SIZES = ["s", "m", "l", "xl"];

function applySize(size) {
  const value = SIZES.includes(size) ? size : "m";
  $("#pages").dataset.size = value;
  $$(".size-switch button").forEach((btn) => {
    btn.setAttribute("aria-pressed", String(btn.dataset.size === value));
  });
  localStorage.setItem("abzug-size", value);
}

$$(".size-switch button").forEach((btn) => {
  btn.addEventListener("click", () => applySize(btn.dataset.size));
});
applySize(localStorage.getItem("abzug-size") || "m");

/* ------------------------------------------------------------------ Geraete-Chip */
function deviceLabel(device) {
  if (!device) return "Kein Gerät gefunden";
  const ip = (device.id.match(/(\d{1,3}(?:\.\d{1,3}){3})/) || [])[1];
  const model = (device.model || "").replace(/\s*scanner$/i, "").trim() || device.id;
  return ip ? `${model} · ${ip}` : model;
}

async function refreshDeviceChip() {
  const chip = $("#device-chip");
  try {
    // /api/status kennt das konfigurierte Gerät sofort; /api/devices (Discovery)
    // braucht ~12 s und wird nur als Zusatzinfo genutzt.
    const status = await api.call("/api/status").catch(() => null);
    const id = status?.scanner?.device || "";
    const dev = id ? { id, model: id.split(":").pop().replace(/-/g, " ") } : null;
    if (!dev) {
      $("#device-name").textContent = "Kein Gerät gefunden";
      chip.dataset.offline = "true";
      return;
    }
    $("#device-name").textContent = deviceLabel(dev);
    const reachable = status?.scanner?.reachable !== false;
    chip.dataset.offline = String(!reachable);
    chip.title = reachable
      ? `Gerät: ${dev.id} (${status?.scanner?.adf === "ScannerAdfLoaded" ? "Papier im Einzug" : "Einzug leer"})`
      : `Gerät antwortet nicht: ${dev.id}`;
  } catch {
    $("#device-name").textContent = "Gerät unbekannt";
    chip.dataset.offline = "true";
  }
}


/* ------------------------------------------------------------------ Archiv-Einstellungen */
let settingsState = { targets: [] };

function fillSettings(data) {
  settingsState = data;
  $("#pl-url").value = data.paperless_url || "";
  $("#pa-url").value = data.papra_url || "";
  $("#pa-org").value = data.papra_org_id || "";
  $("#pl-token").value = "";
  $("#pa-token").value = "";
  $("#pl-token").placeholder = data.has_paperless_token ? "Token hinterlegt – leer lassen zum Behalten" : "Token eintragen";
  $("#pa-token").placeholder = data.has_papra_token ? "Token hinterlegt – leer lassen zum Behalten" : "Token eintragen";
  $("#pl-clear").checked = false;
  $("#pa-clear").checked = false;
  renderExportTargets();
}

function renderExportTargets() {
  const select = $("#export-target");
  const targets = settingsState.targets || [];
  select.innerHTML = "";
  if (!targets.length) {
    select.append(new Option("kein Archiv eingerichtet", ""));
    select.disabled = true;
  } else {
    select.disabled = false;
    targets.forEach((t) => select.append(new Option(t.label, t.id)));
    const saved = localStorage.getItem("abzug-target");
    if (saved && targets.some((t) => t.id === saved)) select.value = saved;
  }
  updateToolbar();
}

$("#export-target").addEventListener("change", (ev) => {
  localStorage.setItem("abzug-target", ev.target.value);
  updateToolbar();
});

async function loadSettings() {
  try {
    fillSettings(await api.call("/api/settings"));
  } catch (err) {
    toast(`Einstellungen nicht ladbar: ${err.message}`, "error");
  }
}

async function saveSettings() {
  const payload = {
    paperless_url: $("#pl-url").value.trim(),
    papra_url: $("#pa-url").value.trim(),
    papra_org_id: $("#pa-org").value.trim(),
    paperless_token: $("#pl-token").value.trim(),
    papra_token: $("#pa-token").value.trim(),
    clear_paperless_token: $("#pl-clear").checked,
    clear_papra_token: $("#pa-clear").checked,
  };
  try {
    fillSettings(await api.call("/api/settings", { method: "PUT", body: JSON.stringify(payload) }));
    toast("Einstellungen gespeichert", "ok");
    $("#settings-dialog").close();
    await loadTargets();
  } catch (err) {
    toast(`Speichern fehlgeschlagen: ${err.message}`, "error");
  }
}

async function testTarget(target, stateEl) {
  stateEl.dataset.state = "running";
  stateEl.textContent = "prüfe …";
  // Die Formularwerte mitschicken: sonst wird ein noch nicht gespeicherter
  // Token ignoriert und der Test meldet faelschlich "nicht konfiguriert".
  const payload = { target };
  if (target === "paperless") {
    payload.paperless_url = $("#pl-url").value.trim();
    payload.paperless_token = $("#pl-token").value.trim();
  } else {
    payload.papra_url = $("#pa-url").value.trim();
    payload.papra_org_id = $("#pa-org").value.trim();
    payload.papra_token = $("#pa-token").value.trim();
  }
  try {
    const res = await api.call("/api/settings/test", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    stateEl.dataset.state = res.ok ? "accepted" : "error";
    stateEl.textContent = res.ok ? `erreichbar (${res.info})` : `nicht erreichbar (${res.info})`;
  } catch (err) {
    stateEl.dataset.state = "error";
    stateEl.textContent = err.message;
  }
}

$("#btn-settings").addEventListener("click", async () => {
  await loadSettings();
  $("#settings-dialog").showModal();
});
$("#settings-save").addEventListener("click", saveSettings);
$("#pl-test").addEventListener("click", () => testTarget("paperless", $("#pl-state")));
$("#pa-test").addEventListener("click", () => testTarget("papra", $("#pa-state")));

/* ------------------------------------------------------------------ Export */
async function exportSelection() {
  const ids = [...state.selected];
  if (!ids.length) {
    toast("Erst Seiten auswählen", "info");
    return;
  }
  const target = $("#export-target").value;
  if (!target) {
    toast("Kein Archiv eingerichtet – Zahnrad oben rechts", "info", 6000);
    return;
  }
  const btn = $("#btn-export");
  btn.disabled = true;
  const label = $("#export-target").selectedOptions[0]?.textContent || target;
  setStatus("running", `${ids.length} Seite(n) → ${label}`);
  try {
    const res = await api.call("/api/export/pages", {
      method: "POST",
      body: JSON.stringify({ page_ids: ids, target }),
    });
    const text = `${label}: ${res.message || res.status}`;
    toast(text, res.status === "accepted" ? "ok" : res.status === "error" ? "error" : "info", 7000);
    setStatus(res.status === "accepted" ? "done" : "error", text.slice(0, 60));
  } catch (err) {
    toast(`Export fehlgeschlagen: ${err.message}`, "error");
    setStatus("error", "Export fehlgeschlagen");
  } finally {
    btn.disabled = false;
    updateToolbar();
  }
}

$("#btn-export").addEventListener("click", exportSelection);

/* ------------------------------------------------------------------ boot */
(async function boot() {
  await loadTargets();
  await loadHistory();
  await loadSettings();
  refreshDeviceChip();
  const { sessions } = await api.call("/api/sessions?limit=1").catch(() => ({ sessions: [] }));
  if (sessions.length) await openSession(sessions[0].id);
  renderPages();
})();
