/* abzug — Oberfläche ohne Framework.
   Auswahl verhält sich wie im Datei-Explorer: Klick, Strg, Shift, Strg+Shift. */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const SIZES = ["s", "m", "l", "xl"];

const state = {
  session: null,
  sessions: [],
  pages: [],
  selected: new Set(),
  pageAnchor: null,
  pageHover: new Set(),
  sessionsSelected: new Set(),
  sessionAnchor: null,
  sessionMark: false,
  pageMark: false,
  swallowClicks: 0,
  splits: new Set(),
  targets: [],
  scanMode: 'new',
  scanning: false,
  notify: false,
  scan: { source: "adf-duplex", resolution: 300, mode: "Color" },
  exportTargets: new Set(),
  devices: [],
  activeDevice: "",
  // Quellen, die das aktive Geraet anbietet; null = unbekannt (alles anbieten).
  sources: null,
  polling: null,
  aiMode: "off",
  aiPoll: null,
};

const api = {
  async call(path, options = {}) {
    const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch { /* Status reicht */ }
      throw new Error(detail);
    }
    return res.status === 204 ? null : res.json();
  },
};

/* ------------------------------------------------------------------ Feedback */
function toast(message, kind = "info", ms = 4200) {
  const el = document.createElement("div");
  el.className = "toast";
  el.dataset.kind = kind;
  const icon = { ok: "i-check", error: "i-triangle-alert", info: "i-circle-help" }[kind] || "i-circle-help";
  el.innerHTML = `<svg class="ico toast-ico" aria-hidden="true"><use href="#${icon}"/></svg><span></span>`;
  el.querySelector("span").textContent = message;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), ms);
}

const STATUS_LABEL = { idle: "Bereit", running: "Scan läuft", done: "Fertig", error: "Fehler" };

/* Eine einzige Statusmeldung, die ihren Inhalt wechselt statt sich zu stapeln. */
let statusToastEl = null;
let statusToastTimer = null;

function statusToast(kind, text, sticky = false) {
  if (!statusToastEl) {
    statusToastEl = document.createElement("div");
    statusToastEl.className = "toast status-toast";
    statusToastEl.innerHTML = '<span class="ring" aria-hidden="true"></span>'
    + '<svg class="ico toast-ico" aria-hidden="true"><use href="#i-check"/></svg>'
    + '<span class="txt"></span><button class="toast-close" type="button" aria-label="Schließen">'
    + '<svg class="ico" aria-hidden="true"><use href="#i-x"/></svg></button>';
    $("#toasts").append(statusToastEl);
    requestAnimationFrame(() => { statusToastEl.dataset.in = "true"; });
    statusToastEl.querySelector(".toast-close").addEventListener("click", () => hideStatusToast());
  }
  // Gleiche Meldung nicht erneut einblenden: sonst startet die Animation
  // bei jedem Statusabruf neu und flackert.
  const same = statusToastEl.dataset.kind === kind
    && statusToastEl.querySelector(".txt").textContent === text
    && statusToastEl.dataset.in === "true";
  if (same && !sticky) return;
  statusToastEl.dataset.kind = kind;
  statusToastEl.querySelector(".txt").textContent = text;
  const icon = statusToastEl.querySelector("svg.toast-ico");
  icon.style.display = kind === "running" ? "none" : "";
  icon.querySelector("use").setAttribute("href",
    kind === "error" ? "#i-triangle-alert" : kind === "removed" ? "#i-trash-2" : "#i-check");
  statusToastEl.dataset.kind = kind;
  statusToastEl.querySelector(".toast-close").hidden = !sticky;
  clearTimeout(statusToastTimer);
  // Laufende Meldungen bleiben stehen, bis ein Ergebnis kommt - sonst
  // verschwindet der Hinweis, waehrend der Scan noch arbeitet.
  if (!sticky && kind !== "running") {
    statusToastTimer = setTimeout(() => hideStatusToast(), kind === "done" ? 3500 : 8000);
  }
}

function hideStatusToast() {
  if (!statusToastEl) return;
  clearTimeout(statusToastTimer);
  const el = statusToastEl;
  statusToastEl = null;
  el.dataset.in = "false";
  setTimeout(() => el.remove(), 260);
}

function setStatus(kind, text) {
  const box = $("#device-status");
  if (!box) return;
  box.dataset.state = kind;
  // Beim reinen Öffnen der Seite soll noch keine Meldung erscheinen.
  if (text && state.notify) statusToast(kind, text, kind === "error");
}

/* ------------------------------------------------------------------ Dialog */
function confirmDialogEx(title, text, okLabel = "Löschen", extra = null) {
  return new Promise((resolve) => {
    const dlg = $("#confirm-dialog");
    $("#confirm-title").textContent = title;
    $("#confirm-text").textContent = text;
    $("#confirm-ok").textContent = okLabel;
    const wrap = $("#confirm-extra");
    const box = $("#confirm-extra-box");
    if (extra) {
      wrap.hidden = false;
      $("#confirm-extra-label").textContent = extra.label;
      box.checked = extra.checked !== false;
    } else {
      wrap.hidden = true;
      box.checked = false;
    }
    const done = (value) => {
      const withExtra = box.checked;
      dlg.close();
      $("#confirm-ok").removeEventListener("click", onOk);
      $("#confirm-cancel").removeEventListener("click", onCancel);
      dlg.removeEventListener("close", onCancel);
      resolve({ ok: value, extra: value ? withExtra : false });
    };
    const onOk = () => done(true);
    const onCancel = () => done(false);
    $("#confirm-ok").addEventListener("click", onOk);
    $("#confirm-cancel").addEventListener("click", onCancel);
    dlg.addEventListener("close", onCancel);
    dlg.showModal();
    $("#confirm-ok").focus();
  });
}

async function confirmDialog(title, text, okLabel = "Löschen", extra = null) {
  const res = await confirmDialogEx(title, text, okLabel, extra);
  return res.ok;
}

/* ------------------------------------------------------------------ Theme */
const THEMES = ["auto", "light", "dark"];
function applyTheme(name) {
  document.documentElement.dataset.theme = name;
  localStorage.setItem("abzug-theme", name);
}
applyTheme(localStorage.getItem("abzug-theme") || "auto");
const themeBtn = $("#btn-theme");
if (themeBtn) {
  themeBtn.addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme;
    applyTheme(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
  });
}

const openShortcuts = () => $("#shortcuts").showModal();
const shortcutsBtn = $("#btn-shortcuts");
if (shortcutsBtn) shortcutsBtn.addEventListener("click", openShortcuts);
$("#btn-shortcuts-2").addEventListener("click", openShortcuts);

/* ------------------------------------------------------------------ Auswahl-Logik */
function applySelection(set, anchor, ids, index, mods, modeOn) {
  const id = ids[index];
  const next = new Set(set);

  if (mods.shift && anchor != null) {
    const from = ids.indexOf(anchor);
    if (from >= 0) {
      const [a, b] = from < index ? [from, index] : [index, from];
      if (!mods.ctrl) next.clear();
      for (let i = a; i <= b; i += 1) next.add(ids[i]);
      return { set: next, anchor };
    }
  }
  if (mods.ctrl) {
    next.has(id) ? next.delete(id) : next.add(id);
    return { set: next, anchor: id };
  }
  if (modeOn) {
    next.has(id) ? next.delete(id) : next.add(id);
    return { set: next, anchor: id };
  }
  return { set: new Set([id]), anchor: id };
}

/* ------------------------------------------------------------------ Vorschaugröße */
function applySize(size) {
  const value = SIZES.includes(size) ? size : "m";
  state.size = value;
  $("#pages").dataset.size = value;
  $$(".size-switch button").forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.size === value)),
  );
  localStorage.setItem("abzug-size", value);
  // Kurzform der Exporthinweise haengt an der Groesse: neu zeichnen.
  if (state.session) renderPages();
}
$$(".size-switch button").forEach((btn) => btn.addEventListener("click", () => applySize(btn.dataset.size)));
applySize(localStorage.getItem("abzug-size") || "m");

/* Strg + Mausrad ändert die Vorschaugröße statt den Browser-Zoom */
document.addEventListener("wheel", (ev) => {
  if (!(ev.ctrlKey || ev.metaKey)) return;
  // Der ganze Inhaltsbereich zählt, nicht nur die Vorschau selbst.
  if (!ev.target.closest(".workspace")) return;
  ev.preventDefault();
  const cur = SIZES.indexOf($("#pages").dataset.size);
  const dir = ev.deltaY > 0 ? -1 : 1;
  const next = Math.min(SIZES.length - 1, Math.max(0, cur + dir));
  if (next !== cur) applySize(SIZES[next]);
}, { passive: false });

/* ------------------------------------------------------------------ Vorgänge */
async function loadSessions() {
  try {
    const { sessions } = await api.call("/api/sessions?limit=200");
    state.sessions = sessions;
    renderSessions();
  } catch (err) {
    console.warn(err);
  }
}

function sessionLabel(s) {
  const locale = (window.ABZUG_I18N && window.ABZUG_I18N.lang) || "de";
  return new Date(s.created * 1000).toLocaleString(locale, {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });
}

function exportBadge(s) {
  if (!s.page_count || !s.exported_count) return "";
  const pct = Math.round((s.exported_count / s.page_count) * 100);
  const done = pct >= 100;
  return `<span class="export-badge" data-done="${done}" title="${s.exported_count} von ${s.page_count} Seiten exportiert">`
    + `<svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>${pct}%</span>`;
}

function renderSessions() {
  const list = $("#history");
  list.innerHTML = "";
  list.classList.toggle("mark-mode", state.sessionMark);
  state.sessions.forEach((s, index) => {
    const li = document.createElement("li");
    li.dataset.sid = s.id;
    li.className = "history-item";
    li.dataset.marked = String(state.sessionsSelected.has(s.id));
    if (state.session && state.session.id === s.id) li.dataset.current = "true";
    li.innerHTML = `
      <label class="check" aria-hidden="true"><input type="checkbox" tabindex="-1"
        ${state.sessionsSelected.has(s.id) ? "checked" : ""}></label>
      <span class="when">${sessionLabel(s)}</span>
      ${aiBadge(s)}${exportBadge(s)}<span class="count">${s.page_count} S.</span>`;

    li.addEventListener("click", (ev) => {
      const mods = { ctrl: ev.ctrlKey || ev.metaKey, shift: ev.shiftKey };
      const ids = state.sessions.map((x) => x.id);
      if (mods.shift && !state.sessionAnchor) {
        state.sessionAnchor = state.session ? state.session.id : ids[0];
      }
      const wantSelect = mods.ctrl || mods.shift || state.sessionMark;
      if (wantSelect) {
        const res = applySelection(state.sessionsSelected, state.sessionAnchor, ids, index, mods, state.sessionMark);
        state.sessionsSelected = res.set;
        state.sessionAnchor = res.anchor;
        state.sessionMark = res.set.size > 0;
        renderSessions();
        return;
      }
      // Einfacher Klick: nur oeffnen. Keine Markierung, keine Checkbox –
      // markiert wird mit Strg/Shift oder langem Druck.
      state.sessionsSelected.clear();
      state.sessionAnchor = s.id;
      openSession(s.id);
      if (mqMobile.matches) closeDrawer();
    });

    li.addEventListener("mouseenter", () => {
      if (!shiftHeld() || !state.sessionAnchor) return;
      const ids = state.sessions.map((x) => x.id);
      const from = ids.indexOf(state.sessionAnchor);
      if (from < 0) return;
      const [a, b] = from < index ? [from, index] : [index, from];
      const range = new Set(ids.slice(a, b + 1));
      $$("#history li").forEach((node) => {
        node.dataset.ghost = String(range.has(node.dataset.sid));
      });
    });
    li.addEventListener("mouseleave", () => {
      $$("#history li").forEach((node) => { node.dataset.ghost = "false"; });
    });

    li.addEventListener("pointerdown", (ev) => {
      if (ev.pointerType !== "touch") return;
      startLongPress(ev, () => {
        state.swallowClicks = 1;
        const ids = state.sessions.map((x) => x.id);
        if (state.sessionMark && state.sessionAnchor && state.sessionsSelected.size) {
          // Bereich ab dem Anker ergaenzen, bestehende Markierung bleibt.
          const res = applySelection(
            state.sessionsSelected, state.sessionAnchor, ids, index,
            { ctrl: true, shift: true }, true,
          );
          state.sessionsSelected = res.set;
          state.sessionAnchor = res.anchor;
        } else {
          // Noch kein Markiermodus: nur diesen Eintrag markieren.
          state.sessionsSelected = new Set([s.id]);
          state.sessionAnchor = s.id;
        }
        state.sessionMark = true;
        paintSessions();
      });
    });

    list.append(li);
  });
  updateSessionActions();
}

function startLongPress(ev, action) {
  const x0 = ev.clientX;
  const y0 = ev.clientY;
  const timer = setTimeout(() => {
    action();
    if (navigator.vibrate) navigator.vibrate(12);
  }, 400);

  const target = ev.target;
  const stop = () => {
    clearTimeout(timer);
    target.removeEventListener("pointerup", stop);
    target.removeEventListener("pointercancel", stop);
    target.removeEventListener("pointermove", moved);
  };
  // Nur echtes Ziehen bricht ab - ein paar Pixel Zittern sind normal.
  const moved = (e) => {
    if (Math.hypot(e.clientX - x0, e.clientY - y0) > 14) stop();
  };
  target.addEventListener("pointerup", stop, { once: true });
  target.addEventListener("pointercancel", stop, { once: true });
  target.addEventListener("pointermove", moved);
}

function updateSessionActions() {
  const n = state.sessionsSelected.size;
  $("#btn-session-trash").hidden = n === 0;
  $("#btn-session-mark").setAttribute("aria-pressed", String(state.sessionMark));
}

$("#btn-session-new").addEventListener("click", async () => {
  try {
    const res = await api.call("/api/sessions", {
      method: "POST",
      body: JSON.stringify({
        source: state.scan.source,
        resolution: state.scan.resolution,
        mode: state.scan.mode,
      }),
    });
    await loadSessions();
    await openSession(res.id);
    toast("Neuer Vorgang angelegt", "ok");
  } catch (err) {
    toast(`Vorgang nicht angelegt: ${err.message}`, "error");
  }
});

$("#btn-session-mark").addEventListener("click", () => {
  state.sessionMark = !state.sessionMark;
  if (!state.sessionMark) {
    state.sessionsSelected.clear();
    state.sessionAnchor = null;
  }
  renderSessions();
});

$("#btn-session-trash").addEventListener("click", () => {
  const ids = [...state.sessionsSelected];
  if (ids.length) deleteSessions(ids);
});

async function detectBlankPages() {
  if (!state.session) return;
  const sid = state.session.id;
  setStatus("running", "Leere Seiten werden geprüft");
  statusToast("running", "Leere Seiten werden geprüft …");
  try {
    const res = await api.call(`/api/sessions/${sid}/detect-blank`, { method: "POST", body: "{}" });
    const fresh = await api.call(`/api/sessions/${sid}`);
    state.session = fresh;
    state.pages = fresh.pages || [];
    renderPages();
    renderSessions();
    const n = (res.blank || []).length;
    setStatus("idle", null);
    statusToast(
      "done",
      n === 0
        ? "Keine leeren Seiten gefunden"
        : `${n} leere Seite${n === 1 ? "" : "n"} stillgelegt`,
    );
  } catch (err) {
    setStatus("error", null);
    statusToast("error", `Prüfung fehlgeschlagen: ${err.message}`, true);
  }
}

async function toggleBlank(pid, disabled) {
  const page = state.pages.find((p) => p.id === pid);
  if (page) page.disabled = disabled;
  renderPages();
  try {
    await api.call(`/api/pages/${pid}/disabled`, {
      method: "POST",
      body: JSON.stringify({ disabled }),
    });
    toast(disabled ? "Seite stillgelegt" : "Seite wieder aktiv", "ok");
  } catch (err) {
    if (page) page.disabled = !disabled;
    renderPages();
    toast(`Nicht gespeichert: ${err.message}`, "error");
  }
}

/* Trennlinien in Dialogen nur zeigen, wenn der Inhalt scrollt. */
function syncDialogScroll(dlg) {
  if (!dlg || !dlg.open) return;
  const scrolls = dlg.scrollHeight > dlg.clientHeight + 1;
  dlg.dataset.scroll = scrolls ? "true" : "false";
}

function watchDialogs() {
  document.querySelectorAll("dialog").forEach((dlg) => {
    const sync = () => setTimeout(() => syncDialogScroll(dlg), 0);
    dlg.addEventListener("toggle", sync);
    new MutationObserver(sync).observe(dlg, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["hidden", "style"],
    });
  });
  window.addEventListener("resize", () => {
    document.querySelectorAll("dialog[open]").forEach(syncDialogScroll);
  });
  // Auch nach jedem Klick nachmessen: Dialoge werden oft per showModal()
  // geoeffnet, ohne dass ein toggle-Ereignis den Inhalt schon fertig sieht.
  document.addEventListener("click", () => {
    setTimeout(() => document.querySelectorAll("dialog[open]").forEach(syncDialogScroll), 0);
  }, true);
}

function paintSessions() {
  $("#history").classList.toggle("mark-mode", state.sessionMark);
  $$("#history li").forEach((li) => {
    const marked = state.sessionsSelected.has(li.dataset.sid);
    li.dataset.marked = String(marked);
    const box = li.querySelector(".check input");
    if (box) box.checked = marked;
  });
  updateSessionActions();
}

function paintPages() {
  $$(".page").forEach((el) => {
    el.setAttribute("aria-selected", String(state.selected.has(Number(el.dataset.pid))));
    el.dataset.ghost = "false";
  });
  updateToolbar();
}

/* ------------------------------------------------------------------ Seiten */
function timeAgo(ts, short = false) {
  if (!ts) return "";
  const diff = Math.max(0, Date.now() / 1000 - ts);
  // Kurzform in allen Sprachen gleich: 3 m / 2 h / 1 d
  if (diff < 60) return short ? "<1 m" : "gerade";
  if (diff < 3600) {
    const m = Math.round(diff / 60);
    return short ? `${m} m` : `vor ${m} Min.`;
  }
  if (diff < 86400) {
    const h = Math.round(diff / 3600);
    return short ? `${h} h` : `vor ${h} Std.`;
  }
  const d = Math.round(diff / 86400);
  if (short) return `${d} d`;
  return `vor ${d} Tag${d === 1 ? "" : "en"}`;
}

/* ---------------------------------------------- Seiten mit der Maus umsortieren */
let dragState = null;

function pageNodes() {
  return [...document.querySelectorAll("#pages .page:not(.page-skeleton)")];
}

function markerBefore(el) {
  const prev = el.previousElementSibling;
  return prev && prev.classList.contains("split-marker") ? prev : null;
}

function clearDropTargets() {
  document.querySelectorAll(".split-marker.drop-target").forEach((m) => {
    m.classList.remove("drop-target");
    m.querySelector(".drop-line")?.remove();
  });
}

/** Eigene Linie im Trenner: unabhängig von aktiven Trennern immer sichtbar. */
function highlightDrop(marker) {
  if (!marker || marker.querySelector(".drop-line")) return;
  marker.classList.add("drop-target");
  const line = document.createElement("span");
  line.className = "drop-line";
  line.setAttribute("aria-hidden", "true");
  marker.append(line);
}

function startPageDrag(ev, pageEl) {
  dragState = {
    from: pageEl,
    startX: ev.clientX,
    startY: ev.clientY,
    moved: false,
    target: null,
  };
  const move = (e) => {
    if (!dragState) return;
    if (!dragState.moved) {
      if (Math.hypot(e.clientX - dragState.startX, e.clientY - dragState.startY) < 8) return;
      dragState.moved = true;
      pageEl.classList.add("is-dragging");
      document.body.classList.add("is-reordering");
    }
    e.preventDefault();
    const nodes = pageNodes();
    // Einfügeposition: erste Kachel, deren Mitte rechts/unter dem Zeiger liegt.
    let index = nodes.length;
    for (let i = 0; i < nodes.length; i += 1) {
      const r = nodes[i].getBoundingClientRect();
      const afterX = e.clientX < r.left + r.width / 2 && e.clientY < r.bottom;
      if (afterX) { index = i; break; }
    }
    clearDropTargets();
    if (index > 0 && index < nodes.length) {
      const marker = markerBefore(nodes[index]);
      if (marker) highlightDrop(marker);
    } else if (index === nodes.length && nodes.length) {
      // ans Ende
      const tail = nodes[nodes.length - 1].nextElementSibling;
      if (tail && tail.classList.contains("split-marker")) highlightDrop(tail);
    }
    dragState.target = index;
  };
  const up = async () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    clearDropTargets();
    pageEl.classList.remove("is-dragging");
    document.body.classList.remove("is-reordering");
    const state_ = dragState;
    dragState = null;
    if (!state_ || !state_.moved) return;
    state_.moved = false;
    state.swallowClicks = 1; // der Klick nach dem Ziehen soll nichts auswaehlen
    const nodes = pageNodes();
    const ids = nodes.map((n) => Number(n.dataset.pid));
    const fromIdx = ids.indexOf(Number(pageEl.dataset.pid));
    let to = state_.target ?? fromIdx;
    if (fromIdx < to) to -= 1;
    if (to === fromIdx) return;
    const next = [...ids];
    next.splice(fromIdx, 1);
    next.splice(to, 0, Number(pageEl.dataset.pid));
    try {
      await api.call(`/api/sessions/${state.session.id}/order`, {
        method: "POST",
        body: JSON.stringify({ page_ids: next }),
      });
      await openSession(state.session.id);
      loadUndoMenu();
      toast("Reihenfolge geändert", "ok");
    } catch (err) {
      toast(`Reihenfolge nicht geändert: ${err.message}`, "error");
    }
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

/** Platzhalter-Kachel, die zeigt: hier entsteht gerade eine Seite. */
function skeletonPage(number) {
  const el = document.createElement("article");
  el.className = "page page-skeleton";
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = `
    <div class="page-thumb">
      <span class="scanline"></span>
    </div>
    <div class="page-foot">
      <span class="skel-num">${String(number).padStart(2, "0")}</span>
      <span class="skel-bar"></span>
    </div>`;
  return el;
}

// Bild nicht ladbar (z. B. Neustart waehrend des Ladens): kurz spaeter
// noch zweimal mit frischer Adresse versuchen, dann erst aufgeben.
document.addEventListener("error", (ev) => {
  const img = ev.target;
  if (!(img instanceof HTMLImageElement) || !img.dataset.retry) return;
  const tries = Number(img.dataset.retry || 0);
  if (tries >= 2) return;
  img.dataset.retry = String(tries + 1);
  const base = img.src.split("&r=")[0];
  setTimeout(() => { img.src = `${base}&r=${tries + 1}`; }, 1200 * (tries + 1));
}, true);

function pageUrl(pid) {
  const page = state.pages.find((p) => p.id === pid);
  // Der Winkel steckt im Dateinamen des Servers, der Browser braucht einen
  // eigenen Schluessel - sonst zeigt er nach dem Begradigen das alte Bild.
  const key = page && page.skew ? `?s=${page.skew}` : "";
  return `/api/sessions/${state.session.id}/pages/${pid}/image${key}`;
}

function renderPages() {
  const wrap = $("#pages");
  const pages = state.session?.pages || [];
  state.pages = pages;
  renderAiBar();
  $("#page-count").textContent = pages.length
    ? `${pages.length} Seite${pages.length === 1 ? "" : "n"}`
    : (state.scanning ? "Seite wird gescannt …" : "Keine Seiten");
  wrap.hidden = false;
  wrap.innerHTML = "";

  // Waehrend des Scans eine Platzhalter-Seite, solange noch keine Seite da ist
  if (!pages.length && state.scanning) {
    wrap.append(skeletonPage(1));
    return;
  }

  const suggestions = aiSuggestionMap();
  pages.forEach((page, index) => {
    if (index > 0 || state.splits.has(page.id)) {
      const marker = document.createElement("button");
      marker.type = "button";
      marker.className = "split-marker";
      marker.dataset.pid = String(page.id);
      marker.dataset.active = String(state.splits.has(page.id));
      marker.title = state.splits.has(page.id) ? "Trenner entfernen" : "Hier neues Dokument beginnen";
      marker.innerHTML = state.splits.has(page.id) ? '<span class="split-label">Trenner</span>' : "";
      const sugg = index > 0 && !state.splits.has(page.id) ? suggestions.get(page.id) : null;
      if (sugg && aiMarkerState(sugg)) decorateAiMarker(marker, sugg);
      marker.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        if (marker.dataset.ai && marker.dataset.ai !== "stale") {
          decideSuggestion(page.id, "accept");
          return;
        }
        const active = !state.splits.has(page.id);
        active ? state.splits.add(page.id) : state.splits.delete(page.id);
        renderPages();
        try {
          const res = await api.call(`/api/sessions/${state.session.id}/splits`, {
            method: "POST", body: JSON.stringify({ page_id: page.id, active }),
          });
          state.session.splits = res.splits;
          state.splits = new Set(res.splits);
          renderPages();
          loadUndoMenu();
        } catch (err) {
          toast(`Trenner nicht gespeichert: ${err.message}`, "error");
        }
      });
      wrap.append(marker);
    }

    const el = document.createElement("article");
    el.className = "page";
    el.tabIndex = 0;
    el.dataset.pid = String(page.id);
    el.setAttribute("role", "option");
    el.setAttribute("aria-selected", String(state.selected.has(page.id)));
    el.dataset.disabled = String(Boolean(page.disabled));
    el.dataset.ghost = String(state.pageHover.has(page.id));
    el.innerHTML = `
      <div class="page-thumb">
        <img src="${pageUrl(page.id)}" alt="Seite ${index + 1}" loading="lazy"
             data-retry="0"
             style="transform: rotate(${page.rotation}deg)">
      </div>
      <div class="page-foot">
        <span>${String(index + 1).padStart(2, "0")}</span>
        ${page.skew ? `<span class="page-skew" title="Begradigt um ${page.skew > 0 ? "+" : ""}${page.skew.toFixed(1).replace(".", ",")}°">${page.skew > 0 ? "+" : ""}${page.skew.toFixed(1).replace(".", ",")}°</span>` : ""}
        <span class="page-tools">
          <button type="button" data-act="skew" title="Begradigen" aria-label="Seite begradigen">
            <svg class="ico" aria-hidden="true"><use href="#i-ruler"/></svg>
          </button>
          <button type="button" data-act="rotate" title="90° drehen" aria-label="Seite drehen">
            <svg class="ico" aria-hidden="true"><use href="#i-rotate-cw"/></svg>
          </button>
          <button type="button" data-act="delete" title="Seite löschen" aria-label="Seite löschen">
            <svg class="ico" aria-hidden="true"><use href="#i-trash-2"/></svg>
          </button>
        </span>
        ${page.exported ? `<span class="page-exported" title="Bereits exportiert – ${timeAgo(page.exported_at)}"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg><span class="rel">${timeAgo(page.exported_at, mqMobile.matches && (state.size === "s" || state.size === "m"))}</span></span>` : ""}
        ${page.blank ? `<button type="button" class="page-blank" data-act="blank"
            title="${page.disabled ? "Leere Seite wieder verwenden" : "Leere Seite stilllegen"}"
            aria-label="${page.disabled ? "Leere Seite wieder verwenden" : "Leere Seite stilllegen"}"
            ><svg class="ico" aria-hidden="true"><use href="#i-file-text"/></svg>${page.disabled ? "leer" : "leer?"}</button>` : ""}
        
      </div>`;

    el.addEventListener("click", (ev) => {
      if (ev.target.closest("[data-act]")) return;
      const mods = { ctrl: ev.ctrlKey || ev.metaKey, shift: ev.shiftKey };
      const ids = state.pages.map((p) => p.id);
      const res = applySelection(state.selected, state.pageAnchor, ids, index, mods, state.pageMark);
      state.selected = res.set;
      state.pageAnchor = res.anchor;
      state.pageMark = true;
      state.pageHover.clear();
      renderPages();
    });

    el.addEventListener("pointerdown", (ev) => {
      // Maus: Ziehen sortiert um (langer Druck bleibt der Touch-Geste vorbehalten).
      if (ev.pointerType === "mouse" && ev.button === 0
          && !ev.target.closest("[data-act]") && !ev.target.closest("button")) {
        startPageDrag(ev, el);
      }
      if (ev.pointerType !== "touch") return;
      startLongPress(ev, () => {
        state.swallowClicks = 1;
        const ids = state.pages.map((p) => p.id);
        if (state.pageMark && state.pageAnchor && state.selected.size) {
          const res = applySelection(
            state.selected, state.pageAnchor, ids, index,
            { ctrl: true, shift: true }, true,
          );
          state.selected = res.set;
          state.pageAnchor = res.anchor;
        } else {
          state.selected = new Set([page.id]);
          state.pageAnchor = page.id;
        }
        state.pageMark = true;
        state.pageHover.clear();
        paintPages();
      });
    });

    // Langes Tippen soll nicht das Browser-Menue (Bild speichern/neuer Tab) oeffnen
    el.addEventListener("contextmenu", (ev) => ev.preventDefault());

    el.addEventListener("mouseenter", () => {
      if (!shiftHeld() || state.pageAnchor == null) return;
      const from = ids.indexOf(state.pageAnchor);
      if (from < 0) return;
      const [a, b] = from < index ? [from, index] : [index, from];
      state.pageHover = new Set(ids.slice(a, b + 1));
      $$(".page", wrap).forEach((node) => {
        node.dataset.ghost = String(state.pageHover.has(Number(node.dataset.pid)));
      });
    });
    el.addEventListener("mouseleave", () => {
      state.pageHover.clear();
      $$(".page", wrap).forEach((node) => { node.dataset.ghost = "false"; });
    });

    const blankBtn = el.querySelector('[data-act="blank"]');
    if (blankBtn) blankBtn.addEventListener("click", () => toggleBlank(page.id, !page.disabled));

    el.querySelector('[data-act="skew"]').addEventListener("click", () => openSkewDialog(page));
    el.querySelector('[data-act="rotate"]').addEventListener("click", () => rotatePage(page.id));
    el.querySelector('[data-act="delete"]').addEventListener("click", () => deletePages([page.id]));
    wrap.append(el);
  });

  if (state.scanning) {
    // Platz fuer den Trenner freihalten, damit die animierte Seite exakt im
    // selben Raster steht wie die fertigen Seiten.
    const ghost = document.createElement("span");
    ghost.className = "split-marker split-ghost";
    ghost.setAttribute("aria-hidden", "true");
    const skel = skeletonPage(pages.length + 1);
    wrap.append(ghost, skel);
    // Höhe von einer fertigen Seite übernehmen: je nach Vorschaugröße bricht
    // deren Fuß unterschiedlich um.
    const ref = [...wrap.querySelectorAll(".page:not(.page-skeleton)")].pop();
    if (ref) skel.style.minHeight = `${Math.round(ref.getBoundingClientRect().height)}px`;
  }

  const ids = pages.map((p) => p.id);
  updateToolbar();
  renderDocuments();
  return ids;
}

function shiftHeld() { return state.shift; }

window.addEventListener("keydown", (ev) => { if (ev.key === "Shift") state.shift = true; });
window.addEventListener("keyup", (ev) => { if (ev.key === "Shift") { state.shift = false; state.pageHover.clear(); } });

async function mergeSelection() {
  const ids = [...state.selected];
  if (!ids.length) { toast("Erst Seiten auswählen", "info"); return; }
  const order = state.pages.map((p) => p.id);
  const positions = ids.map((id) => order.indexOf(id)).sort((a, b) => a - b);
  const contiguous = positions[positions.length - 1] - positions[0] + 1 === positions.length;
  // Eine einzelne Seite braucht keine Rueckfrage: sie wird nur eingefasst.
  if (ids.length === 1) {
    try {
      await api.call("/api/pages/merge", { method: "POST", body: JSON.stringify({ ids }) });
      await openSession(state.session.id);
      loadUndoMenu();
      toast("Seite als eigenes Dokument abgetrennt", "ok");
    } catch (err) {
      toast(`Zusammenfügen fehlgeschlagen: ${err.message}`, "error");
    }
    return;
  }
  if (!contiguous) {
    const ok = await confirmDialog(
      "Reihenfolge ändern?",
      "Die markierten Seiten liegen nicht direkt hintereinander. Sie werden zusammengeschoben; die übrigen Seiten behalten ihre Reihenfolge.",
      "Zusammenfügen",
    );
    if (!ok) return;
  }
  try {
    await api.call("/api/pages/merge", { method: "POST", body: JSON.stringify({ ids }) });
    const keep = state.session.id;
    await openSession(keep);
    loadUndoMenu();
    toast(`${ids.length} Seiten zu einem Dokument verbunden`, "ok");
  } catch (err) {
    toast(`Zusammenfügen fehlgeschlagen: ${err.message}`, "error");
  }
}

function updateToolbar() {
  const n = state.selected.size;
  if (n === 0 && state.pageMark) {
    state.pageMark = false;
    state.pageAnchor = null;
  }
  const total = state.pages.length;
  $("#btn-rotate").disabled = n === 0;
  $("#btn-delete").disabled = n === 0;
  const splitBtn = $("#btn-split");
  if (splitBtn) splitBtn.disabled = total === 0;
  // Ohne Auswahl gilt der ganze Vorgang - so sind Download und Export nie blockiert.
  $("#btn-download").disabled = total === 0;
  $("#btn-export").disabled = total === 0 || state.exportTargets.size === 0;
  const caret = $("#btn-export-menu");
  if (caret) caret.disabled = (settingsState.targets || []).length === 0;
  const merge = $("#btn-merge");
  if (merge) merge.disabled = n < 2;
  const sort = $("#btn-sort");
  if (sort) sort.disabled = total < 2 || total % 2 !== 0;
  $("#selection-info").textContent = n ? `${n} ausgewählt` : (total ? "alle Seiten" : "");
  $("#btn-download span").textContent = n ? `Download (${n})` : "Download";
  const exportLabel = $("#btn-export span");
  if (exportLabel) exportLabel.textContent = n ? `Exportieren (${n})` : "Exportieren";
  $("#btn-retry").hidden = state.session?.status !== "error" || state.session?.busy;
}

$("#btn-mark").addEventListener("click", (ev) => {
  ev.stopPropagation();
  const menu = $("#mark-menu-list");
  menu.hidden = !menu.hidden;
  $("#btn-mark").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) { pushLayer(closeAllMenus); placeMenu(menu); requestAnimationFrame(() => placeMenu(menu)); }
});

$$("#mark-menu-list .menu-item").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.mark === "all") {
      state.selected = new Set(state.pages.map((p) => p.id));
      state.pageMark = true;
    } else {
      state.selected.clear();
      state.pageAnchor = null;
      state.pageMark = false;
    }
    $("#mark-menu-list").hidden = true;
    $("#btn-mark").setAttribute("aria-expanded", "false");
    renderPages();
  });
});

document.addEventListener("click", (ev) => {
  if (!ev.target.closest("#mark-menu")) {
    $("#mark-menu-list").hidden = true;
    $("#btn-mark").setAttribute("aria-expanded", "false");
  }
});

function currentPageIds() {
  return state.selected.size ? [...state.selected] : state.pages.map((p) => p.id);
}

$("#btn-download").addEventListener("click", () => {
  const ids = currentPageIds();
  if (!ids.length) return;
  window.location.href = `/api/pages/pdf?ids=${ids.join(",")}`;
});

/* ------------------------------------------------------------ Begradigen */
const skewDialog = $("#skew-dialog");
let skewPage = null;
let skewBase = 0;

function paintSkew() {
  const angle = Number($("#skew-range").value);
  // Vorschau relativ zum gespeicherten Bild: der Server liefert die Seite
  // bereits mit dem alten Winkel.
  $("#skew-preview").style.transform = `rotate(${(angle - skewBase).toFixed(2)}deg)`;
  const shown = `${angle > 0 ? "+" : ""}${angle.toFixed(1).replace(".", ",")}°`;
  $("#skew-value").textContent = shown;
}

function openSkewDialog(page) {
  skewPage = page;
  skewBase = Number(page.skew || 0);
  const img = $("#skew-preview");
  img.src = pageUrl(page.id);
  img.style.transform = "none";
  $("#skew-range").value = skewBase;
  paintSkew();
  skewDialog.showModal();
}

$("#skew-range").addEventListener("input", paintSkew);
$("#skew-reset").addEventListener("click", () => {
  $("#skew-range").value = 0;
  paintSkew();
});
$("#skew-cancel").addEventListener("click", () => skewDialog.close());
$("#skew-auto").addEventListener("click", async () => {
  if (!skewPage) return;
  const btn = $("#skew-auto");
  btn.disabled = true;
  btn.classList.add("is-busy");
  try {
    // Nur messen: gespeichert wird erst mit "Übernehmen".
    const res = await api.call(`/api/pages/${skewPage.id}/skew-estimate`, { method: "POST" });
    $("#skew-range").value = res.skew;
    skewBase = Number(skewPage.skew || 0);
    paintSkew();
  } catch (err) {
    toast(`Erkennung fehlgeschlagen: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.classList.remove("is-busy");
  }
});
$("#skew-ok").addEventListener("click", async () => {
  if (!skewPage) return;
  const angle = Number($("#skew-range").value);
  try {
    const res = await api.call(`/api/pages/${skewPage.id}/skew`, {
      method: "POST", body: JSON.stringify({ angle }),
    });
    skewPage.skew = res.skew;
    skewDialog.close();
    renderPages();
    statusToast("done", Math.abs(res.skew) < 0.05 ? "Seite gerade" : "Seite begradigt");
  } catch (err) {
    toast(`Nicht gespeichert: ${err.message}`, "error");
  }
});

async function orientPage(pid) {
  try {
    const res = await api.call(`/api/pages/${pid}/orient`, { method: "POST" });
    if (!res.delta) {
      statusToast("info", "Keine klare Ausrichtung erkannt");
      return;
    }
    const page = state.pages.find((p) => p.id === pid);
    if (page) page.rotation = Number(res.rotation ?? res.delta) % 360;
    aiLocalStale();
    renderPages();
    statusToast("done", "Seite ausgerichtet");
  } catch (err) {
    toast(`Ausrichten fehlgeschlagen: ${err.message}`, "error");
  }
}

async function rotatePage(pid) {
  try {
    await api.call(`/api/pages/${pid}/rotate`, { method: "POST", body: JSON.stringify({ delta: 90 }) });
    const page = state.pages.find((p) => p.id === pid);
    if (page) page.rotation = (page.rotation + 90) % 360;
    aiLocalStale();
    renderPages();
  } catch (err) {
    toast(`Drehen fehlgeschlagen: ${err.message}`, "error");
  }
}

async function deletePages(ids) {
  if (!ids.length || !state.session) return;
  // Ohne Rückfrage: die Meldung unten rechts bestätigt, Rückgängig holt zurück.
  const all = state.pages.length > 0 && ids.length >= state.pages.length;
  if (all) { await deleteSessions([state.session.id]); return; }
  ids.forEach((pid) => {
    const el = $(`.page[data-pid="${pid}"]`);
    if (el) el.classList.add("leaving");
  });
  await new Promise((r) => setTimeout(r, 200));
  try {
    for (const pid of ids) await api.call(`/api/pages/${pid}`, { method: "DELETE" });
    state.session.pages = (state.session.pages || []).filter((p) => !ids.includes(p.id));
    ids.forEach((pid) => { state.selected.delete(pid); state.splits.delete(pid); });
    aiLocalStale();
    renderPages();
    await loadSessions();
    loadUndoMenu();
    statusToast("removed", ids.length === 1 ? "Seite gelöscht" : "Seiten gelöscht");
  } catch (err) {
    statusToast("error", `Löschen fehlgeschlagen: ${err.message}`, true);
  }
}

/* ------------------------------------------------------------ Kontextmenü */
const ctxMenu = $("#ctx-menu");

function closeCtx() {
  if (ctxMenu) ctxMenu.hidden = true;
}

function openCtx(ev, items) {
  if (!ctxMenu) return;
  closeCtx();
  ctxMenu.innerHTML = "";
  items.forEach((it) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "menu-item";
    if (it.danger) b.dataset.danger = "true";
    const span = document.createElement("span");
    span.textContent = it.label;
    b.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#${it.icon}"/></svg>`;
    b.append(span);
    if (it.count > 1) {
      const n = document.createElement("em");
      n.className = "ctx-count";
      n.textContent = `(${it.count})`;
      b.append(n);
    }
    b.addEventListener("click", () => { closeCtx(); it.run(); });
    ctxMenu.append(b);
  });
  ctxMenu.hidden = false;
  const r = ctxMenu.getBoundingClientRect();
  ctxMenu.style.left = `${Math.max(8, Math.min(ev.clientX, window.innerWidth - r.width - 8))}px`;
  ctxMenu.style.top = `${Math.max(8, Math.min(ev.clientY, window.innerHeight - r.height - 8))}px`;
}

document.addEventListener("click", (ev) => {
  // Der Klick, der einen Langdruck beendet, ist kein Klick: sonst schlösse
  // er das gerade per Langdruck geöffnete Menü (KI-Vorschlag am Handy).
  if (state.swallowClicks > 0) return;
  if (ctxMenu && !ctxMenu.hidden && !ctxMenu.contains(ev.target)) closeCtx();
}, true);
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") closeCtx(); });
window.addEventListener("resize", closeCtx);

// Seiten: Drehen und Löschen, bei Mehrfachauswahl mit Anzahl
$("#pages").addEventListener("contextmenu", (ev) => {
  const card = ev.target.closest(".page[data-pid]");
  if (!card) return;
  ev.preventDefault();
  const pid = Number(card.dataset.pid);
  const sel = state.selected.has(pid) ? [...state.selected] : [pid];
  const many = sel.length > 1;
  const skewTarget = sel.length === 1 ? state.pages.find((p) => p.id === sel[0]) : null;
  openCtx(ev, [
    ...(skewTarget ? [{
      icon: "i-ruler",
      label: "Begradigen",
      run: () => openSkewDialog(skewTarget),
    }, {
      icon: "i-refresh-cw",
      label: "Ausrichten",
      run: () => orientPage(skewTarget.id),
    }] : []),
    {
      icon: "i-rotate-cw",
      label: many ? "Ausgewählte drehen" : "Drehen",
      count: sel.length,
      run: () => sel.forEach((id) => rotatePage(id)),
    },
    {
      icon: "i-trash-2",
      label: many ? "Ausgewählte löschen" : "Löschen",
      count: sel.length,
      danger: true,
      run: () => deletePages(sel),
    },
  ]);
});

// Vorgänge: nur Löschen
$("#history").addEventListener("contextmenu", (ev) => {
  const li = ev.target.closest("li[data-sid]");
  if (!li) return;
  ev.preventDefault();
  const sid = li.dataset.sid;
  const sel = state.sessionsSelected.has(sid) ? [...state.sessionsSelected] : [sid];
  const many = sel.length > 1;
  openCtx(ev, [{
    icon: "i-trash-2",
    label: many ? "Ausgewählte löschen" : "Löschen",
    count: sel.length,
    danger: true,
    run: () => deleteSessions(sel),
  }]);
});

async function deleteSessions(ids) {
  if (!ids.length) return;
  ids.forEach((sid) => {
    const li = $(`#history li[data-sid="${sid}"]`);
    if (li) li.classList.add("leaving");
  });
  await new Promise((r) => setTimeout(r, 220));
  try {
    await api.call("/api/sessions", { method: "DELETE", body: JSON.stringify({ ids }) });
    if (state.session && ids.includes(state.session.id)) {
      closeSessionView();
      setUrlSession(null, "replace");
    }
    state.sessionsSelected.clear();
    state.sessionAnchor = null;
    state.sessionMark = false;
    await loadSessions();
    renderSessions();
    loadUndoMenu();
    statusToast("removed", ids.length === 1 ? "Vorgang gelöscht" : "Vorgänge gelöscht");
  } catch (err) {
    statusToast("error", `Löschen fehlgeschlagen: ${err.message}`, true);
    await loadSessions();
  }
}

$("#btn-delete").addEventListener("click", () => deletePages([...state.selected]));
$("#btn-rotate").addEventListener("click", () => [...state.selected].forEach((pid) => rotatePage(pid)));

/* ------------------------------------------------------------------ Dokumente + Export */
function renderDocuments() {
  if (!$("#document-list")) return;
  const docs = state.session?.documents || [];
  $("#documents").hidden = docs.length === 0;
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
        await api.call(`/api/documents/${doc.id}`, { method: "PATCH", body: JSON.stringify({ name }) });
        doc.name = name;
      } catch (err) {
        toast(`Name nicht gespeichert: ${err.message}`, "error");
      }
    });
    card.querySelectorAll("[data-export]").forEach((b) =>
      b.addEventListener("click", () => exportDocument(doc, b.dataset.export, card)));
    const last = doc.exports?.[doc.exports.length - 1];
    if (last) showExportState(card, last.status, `${last.target}: ${last.message || last.status}`);
    list.append(card);
  });
}

function showExportState(card, status, text) {
  const el = card.querySelector(".doc-state");
  if (!el) return;
  el.dataset.state = status;
  el.textContent = text;
}

async function exportDocument(doc, target, card) {
  const label = state.targets.find((t) => t.id === target)?.label || target;
  showExportState(card, "running", `Übertragung nach ${label} läuft …`);
  try {
    const res = await api.call(`/api/documents/${doc.id}/export`, {
      method: "POST", body: JSON.stringify({ target }),
    });
    showExportState(card, res.status, `${label}: ${res.message || res.status}`);
    toast(`${label}: ${res.message || res.status}`, res.status === "accepted" ? "ok" : "error", 6000);
  } catch (err) {
    showExportState(card, "error", `${label}: ${err.message}`);
    toast(`Übertragung fehlgeschlagen: ${err.message}`, "error");
  }
}

async function exportSelection() {
  const ids = currentPageIds();
  if (!ids.length) { toast("Keine Seiten im Vorgang", "info"); return; }
  const targets = [...state.exportTargets];
  if (!targets.length) { toast("Kein Archiv eingerichtet – Einstellungen", "info", 6000); return; }
  const btn = $("#btn-export");
  btn.disabled = true;
  btn.classList.add("is-busy");
  // Fortschritt sichtbar machen: eine Meldung mit Ladeschleife.
  setStatus("running", "Export läuft");
  statusToast("running", `Export nach ${targets.length === 1 ? "Archiv" : "Archive"} läuft …`);
  const done = [];
  const failed = [];
  for (const target of targets) {
    const label = (settingsState.targets || []).find((t) => t.id === target)?.label || target;
    try {
      const res = await api.call("/api/export/pages", {
        method: "POST", body: JSON.stringify({ page_ids: ids, target }),
      });
      if (res.status === "accepted") done.push(label);
      else failed.push(`${label}: ${res.message || res.status}`);
    } catch (err) {
      failed.push(`${label}: ${err.message}`);
    }
  }
  if (done.length) {
    ids.forEach((pid) => {
      const page = state.pages.find((p) => p.id === pid);
      if (page) page.exported = 1;
    });
    renderPages();
  }
  btn.disabled = false;
  btn.classList.remove("is-busy");
  if (failed.length) {
    setStatus("error", null);
    statusToast("error", failed.join(" · "), true);
  } else {
    setStatus("idle", null);
    statusToast(
      "done",
      `${ids.length} Seite${ids.length === 1 ? "" : "n"} nach ${done.join(", ")} übertragen`,
    );
  }
  updateToolbar();
}
$("#btn-export").addEventListener("click", exportSelection);

async function splitDocumentsUnused() {
  const pages = state.pages;
  if (!pages.length) return;
  const groups = [];
  let current = [];
  pages.forEach((page, index) => {
    if (index > 0 && state.splits.has(page.id)) {
      if (current.length) groups.push(current);
      current = [];
    }
    current.push(page.id);
  });
  if (current.length) groups.push(current);
  try {
    const { documents } = await api.call(`/api/sessions/${state.session.id}/split`, {
      method: "POST",
      body: JSON.stringify({ groups: groups.map((ids, i) => ({ name: `Dokument ${i + 1}`, pages: ids })) }),
    });
    state.session.documents = documents;
    renderDocuments();
    toast(`${documents.length} Dokument${documents.length === 1 ? "" : "e"} vorbereitet`, "ok");
    $("#documents").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    toast(`Aufteilen fehlgeschlagen: ${err.message}`, "error");
  }
}

$("#btn-merge").addEventListener("click", mergeSelection);
const sortBtn = $("#btn-sort");
if (sortBtn) sortBtn.addEventListener("click", sortPages);

/* ------------------------------------------------------------------ Sitzung laden */
function sessionFromUrl() {
  return new URL(location.href).searchParams.get("vorgang") || null;
}

/** Hält die Adresse mit dem offenen Vorgang synchron. */
function setUrlSession(sid, mode = "push") {
  if (mode === "none") return;
  const url = new URL(location.href);
  if (sid) url.searchParams.set("vorgang", sid);
  else url.searchParams.delete("vorgang");
  const next = url.pathname + url.search;
  const cur = location.pathname + location.search;
  const data = { abzug: sid ? "session" : "root", sid: sid || null };
  if (next === cur) {
    history.replaceState(data, "");
  } else if (mode === "replace") {
    history.replaceState(data, "", next);
  } else {
    history.pushState(data, "", next);
  }
}

function closeSessionView() {
  stopPolling();
  state.session = null;
  state.selected.clear();
  state.splits.clear();
  state.pages = [];
  renderPages();
  renderSessions();
  setStatus("idle", "Bereit");
}

async function openSession(sid, opts = {}) {
  const mode = opts.history || "push";
  stopPolling();
  try {
    const data = await api.call(`/api/sessions/${sid}`);
    state.session = data;
    state.selected.clear();
    state.pageAnchor = null;
    state.splits = new Set(data.splits || []);
    setUrlSession(sid, mode);
    renderSessions();
    renderPages();
    renderAiBar();
    if (data.ai?.state === "running") watchAi(sid);
    if (data.busy) {
      // Nach einem Neuladen muss der Knopf wieder die Stopptaste sein.
      state.notify = true;
      setScanBusy(true);
      state.lastScanMessage = data.message || "Scan läuft …";
      setStatus("running", state.lastScanMessage);
      startPolling(sid);
    } else if (data.status === "error") {
      const live = await api.call("/api/status").catch(() => null);
      if (live?.scanner?.reachable && live?.scanner?.state === "Idle") {
        setStatus("idle", "Bereit – Gerät frei");
      } else {
        setStatus("error", "Gerät blockiert");
        if (data.message) toast(data.message, "error", 9000);
      }
    } else {
      setStatus("idle", "Bereit");
    }
  } catch (err) {
    if (/nicht gefunden|not found/i.test(err.message)) {
      // Scan ohne Seiten: der leere Vorgang wurde verworfen.
      state.session = null;
      setUrlSession(null, "replace");
      renderPages();
      toast("Vorgang nicht gefunden", "info");
      await loadSessions();
      renderSessions();
      return;
    }
    toast(`Vorgang nicht ladbar: ${err.message}`, "error");
  }
}

function stopPolling() {
  if (state.polling) clearInterval(state.polling);
  state.polling = null;
}

function startPolling(sid) {
  stopPolling();
  let lastCount = state.session?.pages?.length ?? 0;
  state.polling = setInterval(async () => {
    try {
      const data = await api.call(`/api/sessions/${sid}`);
      const changed = data.pages.length !== lastCount;
      state.session = data;
      if (changed) {
        lastCount = data.pages.length;
        renderPages();
      }
      if (data.busy && data.message && data.message !== state.lastScanMessage) {
        state.lastScanMessage = data.message;
        setStatus("running", data.message.slice(0, 120));
      }
      else if (changed) setStatus("running", `${data.pages.length} Seite(n) …`);
      if (!data.busy) {
        stopPolling();
        refreshDevicePill();
        setScanBusy(false);
        const aborted = /^Abgebrochen/i.test(data.message || "");
        if (aborted) {
          state.aborting = false;
          setStatus("idle", null);
          statusToast("info", data.message || "Scan abgebrochen");
          loadSessions();
          loadUndoMenu();
          return;
        }
        if (data.status === "error") {
          setStatus("error", null);
          statusToast("error", data.message || "Scan fehlgeschlagen", true);
        } else if (!data.pages.length) {
          // Kein Blatt erwischt: das ist kein Ergebnis, sondern eine Info.
          setStatus("idle", null);
          statusToast("info", "Kein Papier im Einzug");
        } else {
          setStatus("idle", null);
          const blanks = (data.pages || []).filter((p) => p.blank).length;
          const count = `Scan fertig – ${data.pages.length} Seite${data.pages.length === 1 ? "" : "n"}`;
          statusToast("done", blanks ? `${count}, ${blanks} leer` : count);
          // Die KI-Trennung startet erst, wenn der Scanner frei ist: kurz
          // auf ihren Lauf warten, dann bis zum Ende mitzeichnen.
          if (state.aiMode !== "off") watchAi(sid, 6000);
        }
        renderPages();
        loadSessions();
        loadUndoMenu();
      }
    } catch (err) {
      stopPolling();
      const wasStopped = state.aborting === true;
      setScanBusy(false);
      state.aborting = false;
      if (/nicht gefunden|not found/i.test(err?.message || "")) {
        // Der Lauf hat keine Seite erwischt (oder wurde abgebrochen und der
        // leere Vorgang verworfen).
        state.session = null;
        setUrlSession(null, "replace");
        renderPages();
        setStatus("idle", null);
        statusToast("info", wasStopped ? "Scan abgebrochen" : "Kein Papier im Einzug");
        loadSessions();
        return;
      }
      setStatus("error", "Verbindung verloren");
    }
  }, 700);
}

/* ------------------------------------------------------------------ Scan starten */
$("#scan-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (state.scanning) { stopScan(); return; }
  if (!state.activeDevice) {
    toast("Zuerst einen Scanner auswählen", "info", 6000);
    openDeviceDialog();
    return;
  }
  state.notify = true;
  state.lastScanMessage = "Scan wird gestartet …";
  setScanBusy(true);
  setStatus("running", "Scan wird gestartet …");
  try {
    const payload = {
      source: state.scan.source,
      resolution: state.scan.resolution,
      mode: state.scan.mode,
    };
    if (state.scanMode === "append" && state.session) payload.session_id = state.session.id;
    const { session: sid } = await api.call("/api/scan", {
      method: "POST", body: JSON.stringify(payload),
    });
    await loadSessions();
    await openSession(sid);
  } catch (err) {
    setStatus("error", err.message);
    setScanBusy(false);
  }
});

/* ------------------------------------------------------------------ Scan-Einstellungen */
const RESOLUTIONS = [
  { value: 150, label: "150 dpi · Entwurf" },
  { value: 200, label: "200 dpi · schnell" },
  { value: 300, label: "300 dpi · Standard" },
  { value: 600, label: "600 dpi · fein" },
];
const MODES = [
  { value: "Color", label: "Farbe" },
  { value: "Gray", label: "Graustufen" },
];

function buildChoiceMenu(menuId, buttonId, labelId, items, current, onPick) {
  const menu = $(`#${menuId}`);
  const btn = $(`#${buttonId}`);
  menu.innerHTML = "";
  items.forEach((item) => {
    const el = document.createElement("button");
    el.type = "button";
    el.className = "menu-item";
    el.dataset.active = String(item.value === current);
    el.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#i-check"/></svg><span>${item.label}</span>`;
    el.addEventListener("click", () => {
      $(`#${labelId}`).textContent = item.label;
      $$(`#${menuId} .menu-item`).forEach((m) => { m.dataset.active = String(m === el); });
      menu.hidden = true;
      btn.setAttribute("aria-expanded", "false");
      onPick(item.value);
    });
    menu.append(el);
  });
  if (btn.dataset.bound !== "1") {
    btn.dataset.bound = "1";
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      menu.hidden = !menu.hidden;
      btn.setAttribute("aria-expanded", String(!menu.hidden));
      if (!menu.hidden) {
        pushLayer(closeAllMenus);
        placeMenu(menu);
        requestAnimationFrame(() => placeMenu(menu));
      }
    });
    document.addEventListener("click", (ev) => {
      if (!ev.target.closest(`#${menuId}`) && !ev.target.closest(`#${buttonId}`)) {
        menu.hidden = true;
        btn.setAttribute("aria-expanded", "false");
      }
    });
  }
}

/* Sprache: Liste der verfügbaren Sprachen, Auswahl wirkt sofort. */
function initLanguageMenu() {
  const i18n = window.ABZUG_I18N;
  if (!i18n) return;
  const items = i18n.SUPPORTED.map((code) => ({
    value: code,
    label: `${i18n.flag(code)}<span>${i18n.labels[code]}</span>`,
  }));
  $("#lang-label").innerHTML = `${i18n.flag(i18n.lang)}<span>${i18n.labels[i18n.lang]}</span>`;
  buildChoiceMenu("lang-menu-list", "btn-lang", "lang-label", items, i18n.lang, (value) => {
    i18n.setLang(value);
    initLanguageMenu();
  });
  if (!document.__langBound) {
    document.__langBound = true;
    document.addEventListener("abzug:lang", () => {
      const api = window.ABZUG_I18N;
      $("#lang-label").innerHTML = `${api.flag(api.lang)}<span>${api.labels[api.lang]}</span>`;
    });
  }
}

let scanSaveTimer = null;

/** Scaneinstellungen liegen auf dem Server: Rechner und Handy teilen sie. */
function saveScanSettings() {
  clearTimeout(scanSaveTimer);
  scanSaveTimer = setTimeout(async () => {
    try {
      await api.call("/api/settings", {
        method: "PUT", body: JSON.stringify({ scan: state.scan }),
      });
    } catch (err) {
      toast(`Einstellung nicht gespeichert: ${err.message}`, "error");
    }
  }, 250);
}

/** Werte vom Server uebernehmen (nach dem Laden der Einstellungen). */
function setScanSettings(scan) {
  if (!scan) return;
  if (SCAN_SOURCES.includes(scan.source)) state.scan.source = scan.source;
  if (Number(scan.resolution)) state.scan.resolution = Number(scan.resolution);
  if (typeof scan.mode === "string") state.scan.mode = scan.mode;
  renderScanControls();
}

const SCAN_SOURCES = ["adf-duplex", "adf", "flatbed"];

const SOURCE_LABELS = { flatbed: "Flachbett", adf: "Einzug", "adf-duplex": "Duplex" };

/**
 * Nicht angebotene Quellen sperren. Steht die gespeicherte Quelle darauf,
 * wird auf den Einzug (sonst die erste angebotene) gewechselt - nie still:
 * eine Meldung sagt, was passiert ist.
 */
function applySourceCaps() {
  const caps = Array.isArray(state.sources) ? state.sources : null;
  $$('input[name="source"]').forEach((input) => {
    const ok = !caps || caps.includes(input.value);
    input.disabled = !ok;
    const seg = input.closest(".seg");
    if (seg) {
      seg.classList.toggle("is-unsupported", !ok);
      if (ok) seg.removeAttribute("title");
      else seg.title = "Von diesem Scanner nicht unterstützt";
    }
  });
  if (!caps || caps.includes(state.scan.source)) return;
  const before = state.scan.source;
  const next = caps.includes("adf") ? "adf" : caps[0];
  state.scan.source = next;
  const radio = $(`input[name="source"][value="${next}"]`);
  if (radio) radio.checked = true;
  toast(
    `„${SOURCE_LABELS[before] || before}“ wird von diesem Scanner nicht unterstützt – „${SOURCE_LABELS[next] || next}“ gewählt`,
    "info",
    8000,
  );
  saveScanSettings();
}

function renderScanControls() {
  const radio = $(`input[name="source"][value="${state.scan.source}"]`);
  if (radio) radio.checked = true;
  applySourceCaps();

  const res = RESOLUTIONS.find((r) => r.value === Number(state.scan.resolution)) || RESOLUTIONS[2];
  $("#res-label").textContent = res.label;
  buildChoiceMenu("res-menu-list", "btn-res", "res-label", RESOLUTIONS, res.value, (value) => {
    state.scan.resolution = value;
    saveScanSettings();
  });
  const mode = MODES.find((m) => m.value === state.scan.mode) || MODES[0];
  $("#mode-label").textContent = mode.label;
  buildChoiceMenu("mode-menu-list", "btn-mode", "mode-label", MODES, mode.value, (value) => {
    state.scan.mode = value;
    saveScanSettings();
  });
}

function applyScanSettings() {
  renderScanControls();

  $$('input[name="source"]').forEach((input) => {
    input.addEventListener("change", () => {
      state.scan.source = input.value;
      saveScanSettings();
    });
  });
}

function setScanBusy(busy) {
  state.scanning = busy;
  const btn = $("#btn-scan");
  btn.classList.toggle("is-busy", busy);
  // Im Lauf bleibt der Knopf bedienbar: er wird zur Stopptaste.
  btn.disabled = false;
  const icon = btn.querySelector(".scan-ico");
  const spin = btn.querySelector(".spinner");
  const stopIco = btn.querySelector(".stop-ico");
  const label = btn.querySelector(".scan-label");
  const kbd = $("#scan-kbd");
  const modeBtn = $("#btn-scan-mode");
  if (busy) {
    icon.setAttribute("hidden", "");
    spin.setAttribute("hidden", "");
    if (stopIco) stopIco.removeAttribute("hidden");
    if (label) label.textContent = "Stoppen";
    if (kbd) kbd.hidden = true;
    // Direkt am Element: die Kaskade der Knopf-Varianten hat hier sonst
    // Vorrang und der Knopf bliebe blau.
    btn.style.background = "#ba4a4c";
    btn.style.borderColor = "#ba4a4c";
    btn.style.color = "#fff";
    if (modeBtn) {
      modeBtn.style.background = "#ba4a4c";
      modeBtn.style.borderColor = "#ba4a4c";
      modeBtn.style.color = "#fff";
    }
  } else {
    btn.style.removeProperty("background");
    btn.style.removeProperty("border-color");
    btn.style.removeProperty("color");
    if (modeBtn) {
      modeBtn.style.removeProperty("background");
      modeBtn.style.removeProperty("border-color");
      modeBtn.style.removeProperty("color");
    }
    icon.removeAttribute("hidden");
    spin.setAttribute("hidden", "");
    if (stopIco) stopIco.setAttribute("hidden", "");
    if (label) label.textContent = state.scanMode === "append" ? "Anhängen" : "Scannen";
    if (kbd) kbd.hidden = false;
  }
  if (modeBtn) modeBtn.disabled = busy;
  $("#scan-split").classList.toggle("is-busy", busy);
  if (state.session) renderPages();
}

let foreignWatch = null;

/** Ein Scan laeuft in einem anderen Vorgang: Knopf trotzdem als Stopptaste zeigen. */
async function watchForeignScan() {
  if (state.scanning || foreignWatch) return;
  let st;
  try { st = await api.call("/api/status"); } catch { return; }
  if (!st || !st.busy || st.session === state.session?.id) return;
  state.notify = true;
  setScanBusy(true);
  setStatus("running", "Scan läuft …");
  clearInterval(foreignWatch);
  foreignWatch = setInterval(async () => {
    let busy = false;
    try { busy = Boolean((await api.call("/api/status")).busy); } catch { /* egal */ }
    if (busy) return;
    clearInterval(foreignWatch);
    foreignWatch = null;
    setScanBusy(false);
    setStatus("idle", null);
    statusToast("done", "Scan fertig");
    await loadSessions();
    renderSessions();
    loadUndoMenu();
  }, 2000);
}

async function stopScan() {
  const btn = $("#btn-scan");
  btn.disabled = true;
  state.aborting = true;
  try {
    await api.call("/api/scan/stop", { method: "POST" });
    statusToast("info", "Scan wird abgebrochen …");
  } catch (err) {
    toast(`Abbruch fehlgeschlagen: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
  }
}

/* ------------------------------------------------------------------ Geräte */
async function loadDevices() {
  try {
    const data = await api.call("/api/devices");
    state.devices = data.devices || [];
    state.activeDevice = data.active || "";
    renderDevicePill();
    renderDeviceList();
  } catch (err) {
    console.warn(err);
  }
  // Nicht abwarten: ein schlafender Drucker antwortet erst nach Sekunden.
  loadSources();
}

/** Quellen des aktiven Geraets holen und die Auswahl daran anpassen. */
async function loadSources() {
  const asked = state.activeDevice;
  let sources = null;
  try {
    const res = await api.call("/api/devices/active/sources");
    sources = Array.isArray(res.sources) && res.sources.length ? res.sources : null;
  } catch (err) {
    console.warn(err);
  }
  // Inzwischen umgeschaltet: diese Antwort gilt nicht mehr.
  if (asked !== state.activeDevice) return;
  state.sources = sources;
  applySourceCaps();
}

function activeDevice() {
  return state.devices.find((d) => d.id === state.activeDevice) || null;
}

function renderDevicePill() {
  const dev = activeDevice();
  $("#device-name").textContent = dev ? dev.name : "Kein Gerät gewählt";
  $("#device-pill").dataset.offline = String(!dev);
  // SVG-Elemente kennen die .hidden-Eigenschaft nicht -> Attribut setzen
  if (state.devices.length < 2) $("#device-chevron").setAttribute("hidden", "");
  else $("#device-chevron").removeAttribute("hidden");
  renderDeviceMenu();
}

function renderDeviceMenu() {
  const menu = $("#device-menu");
  menu.innerHTML = "";
  if (!state.devices.length) {
    menu.innerHTML = '<p class="menu-empty">Noch kein Scanner eingerichtet</p>';
    return;
  }
  state.devices.forEach((dev) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "menu-item";
    b.dataset.active = String(dev.id === state.activeDevice);
    b.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#i-check"/></svg><span>${dev.name}</span>`;
    b.addEventListener("click", () => selectDevice(dev.id));
    menu.append(b);
  });
}

async function selectDevice(id) {
  try {
    await api.call("/api/devices/active", { method: "PUT", body: JSON.stringify({ id }) });
    state.activeDevice = id;
    state.sources = null;
    applySourceCaps();
    loadSources();
    renderDevicePill();
    $("#device-menu").hidden = true;
    $("#btn-device-menu").setAttribute("aria-expanded", "false");
    toast(`Scanner: ${activeDevice()?.name || id}`, "ok", 2500);
  } catch (err) {
    toast(`Auswahl fehlgeschlagen: ${err.message}`, "error");
  }
}

function renderDeviceList() {
  const list = $("#device-list");
  list.innerHTML = "";
  if (!state.devices.length) {
    list.innerHTML = '<p class="muted">Noch kein Scanner hinterlegt.</p>';
    return;
  }
  state.devices.forEach((dev) => {
    const row = document.createElement("div");
    row.className = "device-row";
    row.dataset.active = String(dev.id === state.activeDevice);
    row.innerHTML = `
      <button class="device-pick" type="button">
        <svg class="ico" aria-hidden="true"><use href="${dev.id === state.activeDevice ? "#i-check" : "#i-printer"}"/></svg>
        <span class="device-text"><strong>${dev.name}</strong><small>${dev.url}</small></span>
      </button>
      <button class="icon-btn" type="button" title="Scanner bearbeiten" aria-label="Scanner bearbeiten">
        <svg class="ico" aria-hidden="true"><use href="#i-pencil"/></svg>
      </button>
      <button class="icon-btn" type="button" title="Scanner entfernen" aria-label="Scanner entfernen">
        <svg class="ico" aria-hidden="true"><use href="#i-trash-2"/></svg>
      </button>`;
    row.querySelector(".device-pick").addEventListener("click", async () => {
      await selectDevice(dev.id);
      renderDeviceList();
    });
    row.querySelectorAll(".icon-btn")[0].addEventListener("click", () => startEditDevice(dev));
    row.querySelectorAll(".icon-btn")[1].addEventListener("click", async () => {
      const ok = await confirmDialog(
        "Scanner entfernen?",
        `„${dev.name}“ wird aus der Liste entfernt. Gescannte Seiten bleiben erhalten.`,
        "Entfernen",
      );
      if (!ok) return;
      await api.call(`/api/devices/${dev.id}`, { method: "DELETE" });
      await loadDevices();
    });
    list.append(row);
  });
}

$("#btn-device-menu").addEventListener("click", (ev) => {
  ev.stopPropagation();
  if (state.devices.length < 2) { openDeviceDialog(); return; }
  const menu = $("#device-menu");
  menu.hidden = !menu.hidden;
  $("#btn-device-menu").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) { pushLayer(closeAllMenus); placeMenu(menu); requestAnimationFrame(() => placeMenu(menu)); }
});
$("#btn-device-edit").addEventListener("click", openDeviceDialog);

document.addEventListener("click", (ev) => {
  if (!ev.target.closest(".device-pill")) {
    $("#device-menu").hidden = true;
    $("#btn-device-menu").setAttribute("aria-expanded", "false");
  }
});

function openDeviceDialog() {
  renderDeviceList();
  stopEditDevice();
  $("#device-dialog").showModal();
}

$("#dev-discover").addEventListener("click", async () => {
  const out = $("#dev-found");
  out.hidden = false;
  out.innerHTML = '<p class="muted">Suche läuft … das dauert ein paar Sekunden.</p>';
  try {
    const { discovered } = await api.call("/api/devices?discover=1");
    const seen = new Set();
    const known = new Set(state.devices.map((d) => (d.url.match(/\/\/([^/:]+)/) || [])[1]));
    const rows = (discovered || []).filter((d) => {
      if (!d.id.startsWith("airscan:")) return false;
      const ip = (d.model.match(/ip=([0-9a-f.:]+)/i) || [])[1];
      if (!ip || seen.has(ip)) return false;
      seen.add(ip);
      return true;
    });
    if (!rows.length) {
      out.innerHTML = '<p class="muted">Kein Gerät gefunden. Adresse von Hand eintragen.</p>';
      return;
    }
    out.innerHTML = "";
    rows.forEach((d) => {
      const ip = d.model.match(/ip=([0-9a-f.:]+)/i)[1];
      const name = d.model.replace(/\s*ip=.*/i, "").replace(/^eSCL\s*/i, "").trim();
      const already = known.has(ip);
      const row = document.createElement("div");
      row.className = "device-row";
      row.dataset.active = String(already);
      row.innerHTML = `<button class="device-pick" type="button" ${already ? "disabled" : ""}>
        <svg class="ico" aria-hidden="true"><use href="#i-printer"/></svg>
        <span class="device-text"><strong>${name || ip}</strong><small>${ip}</small></span>
        ${already ? '<small class="already">bereits hinzugefügt</small>' : ""}
      </button>`;
      if (!already) {
        row.querySelector("button").addEventListener("click", async () => {
          $("#dev-name").value = name || ip;
          $("#dev-url").value = `https://${ip}/eSCL/`;
          out.hidden = true;
          $("#dev-add").click();
        });
      }
      out.append(row);
    });
  } catch (err) {
    out.innerHTML = `<p class="muted">Suche fehlgeschlagen: ${err.message}</p>`;
  }
});

$("#dev-test").addEventListener("click", async () => {
  const url = $("#dev-url").value.trim();
  const out = $("#dev-state");
  out.dataset.state = "running";
  out.textContent = "prüfe …";
  try {
    const res = await api.call("/api/devices/test", { method: "POST", body: JSON.stringify({ url }) });
    out.dataset.state = res.ok ? "accepted" : "error";
    out.textContent = res.info;
  } catch (err) {
    out.dataset.state = "error";
    out.textContent = err.message;
  }
});

let editingDevice = null;

function startEditDevice(dev) {
  editingDevice = dev;
  $("#dev-name").value = dev.name;
  $("#dev-url").value = dev.url;
  $("#dev-add").textContent = "Speichern";
  $("#dev-cancel").hidden = false;
  $("#dev-state").textContent = `„${dev.name}“ wird bearbeitet`;
  $("#dev-name").focus();
}

function stopEditDevice() {
  editingDevice = null;
  $("#dev-name").value = "";
  $("#dev-url").value = "";
  $("#dev-add").textContent = "Hinzufügen";
  $("#dev-cancel").hidden = true;
  $("#dev-state").textContent = "";
}

$("#dev-cancel").addEventListener("click", stopEditDevice);

$("#dev-add").addEventListener("click", async () => {
  const name = $("#dev-name").value.trim();
  const url = $("#dev-url").value.trim();
  if (!name || !url) {
    toast("Name und Adresse eintragen", "info");
    return;
  }
  try {
    const res = editingDevice
      ? await api.call(`/api/devices/${editingDevice.id}`, { method: "PUT", body: JSON.stringify({ name, url }) })
      : await api.call("/api/devices", { method: "POST", body: JSON.stringify({ name, url }) });
    state.devices = res.devices;
    state.activeDevice = res.active;
    renderDevicePill();
    renderDeviceList();
    loadSources();
    stopEditDevice();
    toast(`Scanner „${name}“ gespeichert`, "ok");
    if (res.warn) toast(`Hinweis: ${res.warn}`, "error", 8000);
  } catch (err) {
    toast(`Speichern fehlgeschlagen: ${err.message}`, "error");
  }
});

/* ------------------------------------------------------------------ Archiv-Einstellungen */
let settingsState = { targets: [] };

function syncThemeRadios() {
  const cur = document.documentElement.dataset.theme || "auto";
  $$(".theme-switch input").forEach((r) => { r.checked = r.value === cur; });
}

$$(".theme-switch input").forEach((radio) => {
  radio.addEventListener("change", () => {
    applyTheme(radio.value);
    syncThemeRadios();
  });
});

function fillSettings(data) {
  settingsState = data;
  syncThemeRadios();
  $("#pl-url").value = data.paperless_url || "";
  $("#pa-url").value = data.papra_url || "";
  $("#pa-org").value = data.papra_org_id || "";
  $("#pl-token").value = "";
  $("#pa-token").value = "";
  $("#pl-token").placeholder = data.has_paperless_token ? "Token hinterlegt – leer lassen zum Behalten" : "Token eintragen";
  $("#pa-token").placeholder = data.has_papra_token ? "Token hinterlegt – leer lassen zum Behalten" : "Token eintragen";
  $("#pl-clear").disabled = !data.has_paperless_token;
  $("#pa-clear").disabled = !data.has_papra_token;
  const level = Number(data.blank_level) || 5;
  $("#blank-level").value = String(level);
  $("#blank-level-value").textContent = String(level);
  $("#blank-auto").checked = data.blank_auto !== false;
  const deskewBox = $("#deskew-auto");
  if (deskewBox) deskewBox.checked = Boolean(data.deskew_auto);
  const orientBox = $("#orient-auto");
  if (orientBox) orientBox.checked = Boolean(data.orient_auto);
  // Einzug, Auflösung und Farbe gelten für alle Geräte.
  setScanSettings(data.scan);
  const apiState = $("#api-state");
  if (apiState) {
    apiState.dataset.state = data.has_api_key ? "accepted" : "";
    apiState.textContent = data.has_api_key ? "Schlüssel hinterlegt" : "kein Schlüssel";
  }
  $("#btn-api-delete").disabled = !data.has_api_key;
  $("#api-reveal").hidden = true;
  fillAiSettings(data);
  renderExportTargets();
}

function renderExportTargets() {
  const targets = settingsState.targets || [];
  const menu = $("#export-menu");
  const caret = $("#btn-export-menu");
  if (!menu || !caret) return;
  menu.innerHTML = "";

  const saved = JSON.parse(localStorage.getItem("abzug-targets") || "[]");
  state.exportTargets = new Set(
    Array.isArray(saved) ? saved.filter((id) => targets.some((t) => t.id === id)) : [],
  );
  if (!state.exportTargets.size) targets.slice(0, 1).forEach((t) => state.exportTargets.add(t.id));

  caret.disabled = targets.length === 0;
  if (!targets.length) {
    const empty = document.createElement("p");
    empty.className = "menu-empty";
    empty.textContent = "Kein Archiv eingerichtet";
    menu.append(empty);
    updateToolbar();
    return;
  }

  targets.forEach((t) => {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "menu-item";
    item.dataset.active = String(state.exportTargets.has(t.id));
    item.innerHTML = `<span class="menu-switch" aria-hidden="true"></span><span>${t.label}</span>`;
    item.addEventListener("click", () => {
      // Mehrfachauswahl: das Menue bleibt offen.
      if (state.exportTargets.has(t.id)) state.exportTargets.delete(t.id);
      else state.exportTargets.add(t.id);
      item.dataset.active = String(state.exportTargets.has(t.id));
      localStorage.setItem("abzug-targets", JSON.stringify([...state.exportTargets]));
      updateToolbar();
    });
    menu.append(item);
  });
  updateToolbar();
}

$("#btn-export-menu").addEventListener("click", (ev) => {
  ev.stopPropagation();
  const menu = $("#export-menu");
  if ($("#btn-export-menu").disabled) return;
  menu.hidden = !menu.hidden;
  $("#btn-export-menu").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) {
    pushLayer(closeAllMenus);
    placeMenu(menu);
    requestAnimationFrame(() => placeMenu(menu));
  }
});

document.addEventListener("click", (ev) => {
  if (!ev.target.closest("#export-split")) {
    const m = $("#export-menu");
    if (m) m.hidden = true;
    const c = $("#btn-export-menu");
    if (c) c.setAttribute("aria-expanded", "false");
  }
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
    blank_level: Number($("#blank-level").value) || 5,
    blank_auto: $("#blank-auto").checked,
    deskew_auto: $("#deskew-auto")?.checked || false,
    orient_auto: $("#orient-auto")?.checked || false,
    ...aiSettingsPayload(),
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
    const res = await api.call("/api/settings/test", { method: "POST", body: JSON.stringify(payload) });
    stateEl.dataset.state = res.ok ? "accepted" : "error";
    stateEl.textContent = res.ok ? `erreichbar (${res.info})` : `nicht erreichbar – ${res.info}`;
  } catch (err) {
    stateEl.dataset.state = "error";
    stateEl.textContent = err.message;
  }
}

async function loadTargets() {
  try {
    state.targets = (await api.call("/api/targets")).targets;
  } catch {
    state.targets = [];
  }
}

$("#btn-settings").addEventListener("click", async () => {
  await loadSettings();
  $("#settings-dialog").showModal();
});
$("#settings-save").addEventListener("click", saveSettings);
async function clearToken(target) {
  const label = target === "paperless" ? "Paperless-ngx" : "Papra";
  try {
    const payload = target === "paperless"
      ? { clear_paperless_token: true }
      : { clear_papra_token: true };
    const res = await api.call("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
    fillSettings(res);
    toast(`Token für ${label} gelöscht`, "ok");
  } catch (err) {
    toast(`Token nicht gelöscht: ${err.message}`, "error");
  }
}

$("#pl-clear").addEventListener("click", () => clearToken("paperless"));
$("#pa-clear").addEventListener("click", () => clearToken("papra"));

$("#blank-level").addEventListener("input", (ev) => {
  $("#blank-level-value").textContent = ev.target.value;
});

$("#btn-api-create").addEventListener("click", async () => {
  try {
    const res = await api.call("/api/settings/api-key", { method: "POST", body: "{}" });
    $("#api-key-value").textContent = res.api_key;
    $("#api-reveal").hidden = false;
    $("#api-state").dataset.state = "accepted";
    $("#api-state").textContent = "Schlüssel hinterlegt";
    $("#btn-api-delete").disabled = false;
    toast("API-Schlüssel erzeugt", "ok");
  } catch (err) {
    toast(`Nicht erzeugt: ${err.message}`, "error");
  }
});

$("#btn-api-delete").addEventListener("click", async () => {
  try {
    await api.call("/api/settings/api-key", { method: "DELETE" });
    $("#api-reveal").hidden = true;
    $("#api-state").dataset.state = "";
    $("#api-state").textContent = "kein Schlüssel";
    $("#btn-api-delete").disabled = true;
    toast("API-Schlüssel gelöscht", "ok");
  } catch (err) {
    toast(`Nicht gelöscht: ${err.message}`, "error");
  }
});

$("#btn-api-copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("#api-key-value").textContent);
    toast("Kopiert", "ok");
  } catch {
    toast("Kopieren nicht erlaubt – bitte von Hand markieren", "info");
  }
});

$("#pl-test").addEventListener("click", () => testTarget("paperless", $("#pl-state")));
$("#pa-test").addEventListener("click", () => testTarget("papra", $("#pa-state")));

async function refreshDevicePill() {
  try {
    const data = await api.call("/api/status");
    const reachable = data?.scanner?.reachable !== false;
    $("#device-pill").dataset.offline = String(!activeDevice() || !reachable);
    $("#device-pill").dataset.state = reachable ? "ready" : "offline";
  } catch {
    $("#device-pill").dataset.offline = "true";
    $("#device-pill").dataset.state = "offline";
  }
}

/* ------------------------------------------------------------------ Tastatur */
const TEXT_INPUTS = new Set([
  "text", "search", "url", "email", "password", "tel", "number", "date", "time", "datetime-local",
]);

document.addEventListener("keydown", (ev) => {
  // Tastenkürzel gelten überall - nur echte Textfelder fangen die Taste ab.
  // Ein fokussierter Radio-/Checkbox-Knopf darf S und A nicht blockieren.
  const el = ev.target;
  const tag = (el.tagName || "").toUpperCase();
  const type = (el.getAttribute?.("type") || "text").toLowerCase();
  const typing =
    (tag === "INPUT" && TEXT_INPUTS.has(type)) || tag === "TEXTAREA" || el.isContentEditable;
  if (typing) return;
  if (ev.key === "Escape") {
    state.selected.clear();
    state.sessionsSelected.clear();
    state.pageMark = false;
    state.sessionMark = false;
    renderPages();
    renderSessions();
    return;
  }
  if (ev.key === "?") { openShortcuts(); return; }
  const key = ev.key.toLowerCase();
  if (key === "a" && (ev.ctrlKey || ev.metaKey)) {
    ev.preventDefault();
    state.selected = new Set(state.pages.map((p) => p.id));
    state.pageMark = true;
    renderPages();
    return;
  }
  if (key === "a") {
    // A: anderen Scan-Modus waehlen und direkt losscannen
    ev.preventDefault();
    applyScanMode(state.scanMode === "append" ? "new" : "append");
    $("#scan-form").requestSubmit();
    return;
  }
  if (key === "s") { ev.preventDefault(); $("#scan-form").requestSubmit(); }
  else if (key === "e") { ev.preventDefault(); exportSelection(); }
  else if (key === "d") { ev.preventDefault(); $("#btn-download").click(); }
  else if (key === "r") { [...state.selected].forEach((pid) => rotatePage(pid)); }
  else if (key === "u") { ev.preventDefault(); mergeSelection(); }
  else if (ev.key === "Delete") {
    ev.preventDefault();
    // Markierte Vorgaenge zuerst: eine Vorgangsauswahl ist die klarere Absicht.
    if (state.sessionsSelected.size) deleteSessions([...state.sessionsSelected]);
    else if (state.selected.size) deletePages([...state.selected]);
    else if (state.session) deleteSessions([state.session.id]);
  }
});

/* ------------------------------------------------------------------ Scan-Ziel */
function applyScanMode(mode) {
  state.scanMode = mode === "append" ? "append" : "new";
  localStorage.setItem("abzug-scan-mode", state.scanMode);
  const label = $(".scan-label");
  if (label) label.textContent = state.scanMode === "append" ? "Anhängen" : "Scannen";
  const kbd = $("#scan-kbd");
  if (kbd) kbd.textContent = state.scanMode === "append" ? "A" : "S";
  $$("#scan-mode-menu .menu-item").forEach((item) => {
    item.dataset.active = String(item.dataset.mode === state.scanMode);
  });
}

$("#btn-scan-mode").addEventListener("click", (ev) => {
  ev.stopPropagation();
  const menu = $("#scan-mode-menu");
  menu.hidden = !menu.hidden;
  $("#btn-scan-mode").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) {
    pushLayer(closeAllMenus);
    placeMenu(menu);
    requestAnimationFrame(() => placeMenu(menu));
  }
});

$$("#scan-mode-menu .menu-item").forEach((item) => {
  item.addEventListener("click", () => {
    applyScanMode(item.dataset.mode);
    $("#scan-mode-menu").hidden = true;
    $("#btn-scan-mode").setAttribute("aria-expanded", "false");
  });
});

document.addEventListener("click", (ev) => {
  if (!ev.target.closest("#scan-split")) {
    $("#scan-mode-menu").hidden = true;
    $("#btn-scan-mode").setAttribute("aria-expanded", "false");
  }
});

/* ------------------------------------------------------------------ Sortieren */
async function sortPages() {
  if (!state.session) return;
  const count = state.pages.length;
  if (count < 2 || count % 2) {
    toast("Sortieren braucht eine gerade Anzahl Seiten", "info", 6000);
    return;
  }
  const ok = await confirmDialog(
    "Seiten sortieren?",
    `Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten – bei ${count} Seiten also ${count / 2} Blätter.`,
    "Sortieren",
  );
  if (!ok) return;
  try {
    await api.call(`/api/sessions/${state.session.id}/sort`, { method: "POST", body: "{}" });
    await openSession(state.session.id);
    loadUndoMenu();
    toast("Seiten sortiert", "ok");
  } catch (err) {
    toast(`Sortieren fehlgeschlagen: ${err.message}`, "error");
  }
}

/* ------------------------------------------------------------------ Rückgängig */
async function loadUndoMenu() {
  try {
    const { items } = await api.call("/api/history");
    const menu = $("#undo-menu-list");
    menu.innerHTML = "";
    $("#btn-undo").disabled = items.length === 0;
    if (!items.length) {
      menu.innerHTML = '<p class="menu-empty">Keine Änderungen</p>';
      return;
    }
    items.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "menu-item";
      btn.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#i-rotate-ccw"/></svg>`
        + `<span>${item.label}<small>${timeAgo(item.ts)}</small></span>`;
      btn.addEventListener("click", async () => {
        menu.hidden = true;
        try {
          await api.call(`/api/history/${item.id}/undo`, { method: "POST", body: "{}" });
          await loadSessions();
          if (state.session) await openSession(state.session.id);
          await loadUndoMenu();
          toast("Rückgängig gemacht", "ok");
        } catch (err) {
          toast(`Rückgängig fehlgeschlagen: ${err.message}`, "error");
        }
      });
      menu.append(btn);
    });
  } catch (err) {
    console.warn(err);
  }
}

$("#btn-undo").addEventListener("click", async (ev) => {
  ev.stopPropagation();
  const menu = $("#undo-menu-list");
  menu.hidden = !menu.hidden;
  $("#btn-undo").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) {
    pushLayer(closeAllMenus);
    placeMenu(menu);
    requestAnimationFrame(() => placeMenu(menu));
  }
});

document.addEventListener("click", (ev) => {
  if (!ev.target.closest("#undo-menu")) {
    $("#undo-menu-list").hidden = true;
    $("#btn-undo").setAttribute("aria-expanded", "false");
  }
});

/* ------------------------------------------------------------------ Mobil */
const mqMobile = window.matchMedia("(max-width: 820px)");
const NODES = {
  sizes: { el: $(".size-switch"), home: null, before: null },
  pill: { el: $("#device-pill"), home: null, before: null },
  settings: { el: $("#btn-settings"), home: null, before: null },
  list: { el: $(".session-list"), home: null, before: null },
};
Object.values(NODES).forEach((n) => {
  n.home = n.el.parentElement;
  n.before = n.el.nextElementSibling;
});

function applyLayout() {
  const mobile = mqMobile.matches;
  const tools = $("#drawer-tools");
  const top = $("#drawer-top");
  if (mobile) {
    tools.append(NODES.pill.el, NODES.settings.el);
    top.append(NODES.list.el);
    $("#more-menu-list").prepend(NODES.sizes.el);
  } else {
    Object.values(NODES).forEach((n) => {
      if (n.before && n.before.parentElement === n.home) n.home.insertBefore(n.el, n.before);
      else n.home.append(n.el);
    });
    closeDrawer();
  }
}

let dimFrame = null;

/** Mattglas-Stärke für den Inhalt: 0 = klar, 1 = volle Wirkung. */
function paintContentDim(t) {
  const v = Math.max(0, Math.min(1, t));
  const value = v < 0.02
    ? ""
    : `brightness(${(1 - 0.5 * v).toFixed(3)}) blur(${(1.55 * v).toFixed(2)}px)`;
  // Scanbereich (.panel) und Seitenbereich (.workspace) sind Geschwister:
  // beide muessen gedimmt werden, sonst bleibt die Seite klar.
  document.querySelectorAll(".panel, .workspace").forEach((el) => {
    el.style.filter = value;
  });
}

function animateContentDim(from, to, ms = 260) {
  if (dimFrame) cancelAnimationFrame(dimFrame);
  const start = performance.now();
  const step = (now) => {
    const p = Math.min(1, (now - start) / ms);
    paintContentDim(from + (to - from) * p);
    if (p < 1) dimFrame = requestAnimationFrame(step); else dimFrame = null;
  };
  dimFrame = requestAnimationFrame(step);
}

function openDrawer(from) {
  const drawerEl = $("#drawer");
  if (!mqMobile.matches) return;
  drawerEl.hidden = false;
  drawerEl.dataset.open = "false";
  $("#drawer-backdrop").hidden = false;
  // Erst anzeigen, Layout rechnen lassen, dann schieben - sonst springt es.
  void drawerEl.offsetWidth;
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      drawerEl.dataset.open = "true";
      $("#drawer-backdrop").dataset.open = "true";
    });
  });
  $("#btn-burger").setAttribute("aria-expanded", "true");
  document.body.classList.add("drawer-open");
  const start = Number.isFinite(from) ? from : 0;
  animateContentDim(start, 1);
  pushLayer(closeDrawer);
}

function closeDrawer(from) {
  const drawer = $("#drawer");
  drawer.dataset.open = "false";
  $("#drawer-backdrop").dataset.open = "false";
  $("#btn-burger").setAttribute("aria-expanded", "false");
  document.body.classList.remove("drawer-open");
  const start = Number.isFinite(from) ? from : 1;
  animateContentDim(start, 0);
  setTimeout(() => {
    if (drawer.dataset.open !== "true") {
      drawer.hidden = true;
      $("#drawer-backdrop").hidden = true;
    }
  }, 260);
}

const drawerWidth = () => Math.min(window.innerWidth * 0.78, 320);
let drag = null;

document.addEventListener("touchstart", (ev) => {
  if (!mqMobile.matches) return;
  const open = $("#drawer").dataset.open === "true";
  const x = ev.touches[0].clientX;
  if (!open && x > 28) return;              // nur vom linken Rand aus
  drag = { x0: x, y0: ev.touches[0].clientY, open, moved: false, axis: null };
}, { passive: true });

document.addEventListener("touchmove", (ev) => {
  if (!drag) return;
  const dx = ev.touches[0].clientX - drag.x0;
  const dy = ev.touches[0].clientY - drag.y0;
  if (!drag.axis && Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy) * 1.4) drag.axis = "x";
  if (!drag.axis && Math.abs(dy) > 8) { drag = null; return; }  // scrollen, nicht wischen
  if (drag.axis !== "x") return;
  drag.moved = true;
  const width = drawerWidth();
  const base = drag.open ? width : 0;
  const offset = Math.max(0, Math.min(width, base + dx));
  drag.offset = offset;
  const drawer = $("#drawer");
  drawer.hidden = false;
  drawer.style.transition = "none";
  $(".topbar").style.transition = "none";
  $(".layout").style.transition = "none";
  paintContentDim(offset / width);
  drawer.style.transform = `translateX(${offset - width}px)`;
  $(".topbar").style.transform = `translateX(${offset}px)`;
  $(".layout").style.transform = `translateX(${offset}px)`;
  ev.preventDefault();
}, { passive: false });

document.addEventListener("touchend", () => {
  if (!drag) return;
  const drawer = $("#drawer");
  const offset = drag.offset ?? (drag.open ? drawerWidth() : 0);
  drawer.style.transition = "";
  drawer.style.transform = "";
  $(".topbar").style.transition = "";
  $(".topbar").style.transform = "";
  $(".layout").style.transition = "";
  $(".layout").style.transform = "";
  // Auf: ab einem Drittel. Zu: schon nach einem Viertel Weg, das fuehlt
  // sich auf dem Geraet direkter an.
  // Auf: ab einem Drittel der Leiste. Zu: nach rund 60 px, höchstens
  // ein Fünftel der Breite - so muss man nicht weit ziehen.
  const threshold = drag.open
    ? Math.min(drawerWidth() * 0.85, drawerWidth() - 55)
    : drawerWidth() * 0.3;
  const shouldOpen = offset > threshold;
  // Aktuellen Dim-Wert mitnehmen: sonst springt der Effekt beim Loslassen
  // kurz auf 0 und wird neu eingeblendet (Aufblitzen).
  const current = Math.max(0, Math.min(1, offset / Math.max(1, drawerWidth())));
  if (drag.moved) {
    if (shouldOpen) openDrawer(current); else closeDrawer(current);
  }
  drag = null;
}, { passive: true });

$("#btn-burger").addEventListener("click", () => {
  const open = $("#drawer").dataset.open === "true";
  if (open) closeDrawer(); else openDrawer();
});
const drawerCloseBtn = $("#btn-drawer-close");
if (drawerCloseBtn) drawerCloseBtn.addEventListener("click", closeDrawer);
$("#drawer-backdrop").addEventListener("click", closeDrawer);
mqMobile.addEventListener("change", applyLayout);

document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape" && $("#drawer").dataset.open === "true") closeDrawer();
});

/* Scan-Bereich aufklappen (nur mobil sichtbar) */
function scanBlindHeight(open) {
  const form = $("#scan-form");
  if (!mqMobile.matches) { form.style.maxHeight = ""; return; }
  const btn = $("#btn-scan");
  // Erst ohne Begrenzung messen: ein beschnittenes Flex-Element meldet sich
  // selbst als scrollHeight und wuerde nie aufklappen.
  const prev = form.style.maxHeight;
  form.style.maxHeight = "none";
  const full = form.offsetHeight;
  form.style.maxHeight = prev || `${btn.offsetHeight}px`;
  void form.offsetHeight;                    // Neubrechnung erzwingen
  form.style.maxHeight = open ? `${full}px` : `${btn.offsetHeight}px`;
}

let blindDrag = null;

$("#btn-scan-toggle").addEventListener("pointerdown", (ev) => {
  if (!mqMobile.matches) return;
  state.blindJustDragged = false;
  const form = $("#scan-form");
  const prev = form.style.maxHeight;
  form.style.maxHeight = "none";
  const full = form.offsetHeight;
  form.style.maxHeight = prev || `${full}px`;
  form.style.transition = "none";
  blindDrag = {
    y0: ev.clientY,
    h0: form.offsetHeight,
    min: $("#btn-scan").offsetHeight,
    max: full,
    moved: false,
  };
  try { $("#btn-scan-toggle").setPointerCapture(ev.pointerId); } catch { /* synthetisch */ }
});

$("#btn-scan-toggle").addEventListener("pointermove", (ev) => {
  if (!blindDrag) return;
  const dy = ev.clientY - blindDrag.y0;
  if (Math.abs(dy) > 6) blindDrag.moved = true;
  const h = Math.max(blindDrag.min, Math.min(blindDrag.max, blindDrag.h0 + dy));
  blindDrag.h = h;
  $("#scan-form").style.maxHeight = `${h}px`;
});

function endBlindDrag() {
  if (!blindDrag) return;
  const form = $("#scan-form");
  form.style.transition = "";
  const mid = (blindDrag.min + blindDrag.max) / 2;
  const h = blindDrag.h ?? form.offsetHeight;
  if (!blindDrag.moved) {
    // Reiner Tipp: Zustand unveraendert lassen, das erledigt der Klick.
    blindDrag = null;
    form.style.transition = "";
    scanBlindHeight($(".panel").dataset.expanded === "true");
    return;
  }
  const open = h > mid;
  $(".panel").dataset.expanded = String(open);
  $("#btn-scan-toggle").setAttribute("aria-expanded", String(open));
  state.blindJustDragged = true;
  blindDrag = null;
  scanBlindHeight(open);
}

$("#btn-scan-toggle").addEventListener("pointerup", endBlindDrag);
$("#btn-scan-toggle").addEventListener("pointercancel", endBlindDrag);

$("#btn-scan-toggle").addEventListener("click", () => {
  if (!mqMobile.matches) return;
  if (state.blindJustDragged) { state.blindJustDragged = false; return; }
  const panel = $(".panel");
  const open = panel.dataset.expanded !== "true";
  panel.dataset.expanded = String(open);
  $("#btn-scan-toggle").setAttribute("aria-expanded", String(open));
  scanBlindHeight(open);
});

/* Startzustand: zugeklappt, nur der Scannen-Knopf ist sichtbar */
window.addEventListener("load", () => scanBlindHeight(false));
mqMobile.addEventListener("change", () => {
  const form = $("#scan-form");
  if (!mqMobile.matches) form.style.maxHeight = "";
  else scanBlindHeight($(".panel").dataset.expanded === "true");
});

/* Drei-Punkte-Menue der Werkzeugleiste */
$("#btn-more").addEventListener("click", (ev) => {
  ev.stopPropagation();
  const menu = $("#more-menu-list");
  menu.hidden = !menu.hidden;
  $("#btn-more").setAttribute("aria-expanded", String(!menu.hidden));
  if (!menu.hidden) { pushLayer(closeAllMenus); placeMenu(menu); requestAnimationFrame(() => placeMenu(menu)); }
});

$$("#more-menu-list .menu-item").forEach((item) => {
  item.addEventListener("click", () => {
    $("#more-menu-list").hidden = true;
    $("#btn-more").setAttribute("aria-expanded", "false");
    const action = item.dataset.more;
    if (action === "merge") mergeSelection();
    else if (action === "blank") detectBlankPages();
    else if (action === "skew") {
      const targets = state.selected.size ? [...state.selected] : state.pages.map((p) => p.id);
      const page = state.pages.find((p) => p.id === targets[0]);
      if (page) openSkewDialog(page);
    }
    else if (action === "rotate") $("#btn-rotate").click();
    else if (action === "ai-split") startAiSplit();
    else if (action === "ai-accept-all") acceptAllSuggestions();
    else if (action === "delete") $("#btn-delete").click();
  });
});

document.addEventListener("click", (ev) => {
  if (!ev.target.closest("#more-menu")) {
    $("#more-menu-list").hidden = true;
    $("#btn-more").setAttribute("aria-expanded", "false");
  }
});

/* ------------------------------------------------------------------ Menues */
function placeMenu(menu) {
  if (menu.id === "scan-mode-menu") {
    const split = menu.parentElement.getBoundingClientRect();
    menu.style.position = "fixed";
    menu.style.left = `${Math.round(split.left)}px`;
    menu.style.top = `${Math.round(split.bottom + 4)}px`;
    menu.style.right = "auto";
    menu.style.bottom = "auto";
    menu.style.width = `${Math.round(split.width)}px`;
    menu.style.minWidth = `${Math.round(split.width)}px`;
    return;
  }
  // Am Knopf ausrichten, nicht am (mitgestreckten) Wrapper.
  const trigger = menu.parentElement.querySelector("[aria-haspopup='menu']") || menu.parentElement;
  const anchor = trigger.getBoundingClientRect();
  const vw = document.documentElement.clientWidth;
  const vh = document.documentElement.clientHeight;
  menu.style.position = "fixed";
  menu.style.right = "auto";
  menu.style.bottom = "auto";
  const mw = Math.min(menu.offsetWidth || 220, vw - 16);
  const mh = menu.offsetHeight || 200;
  const left = Math.min(Math.max(8, anchor.left), Math.max(8, vw - mw - 8));
  let top = anchor.bottom + 6;
  if (top + mh > vh - 8) top = Math.max(8, anchor.top - mh - 6);
  const field = menu.parentElement.classList.contains("field-menu");
  if (field) {
    // Auswahlfeld: direkt unter dem Knopf, mindestens dessen Breite,
    // breiter nur wenn ein Eintrag sonst umbrechen würde.
    // Breite erst freigeben, damit die Einträge ihre natürliche Breite zeigen.
    menu.style.width = "max-content";
    menu.style.minWidth = "0px";
    const natural = Math.ceil(menu.getBoundingClientRect().width);
    const need = Math.max(Math.round(anchor.width), natural);
    menu.style.left = `${Math.round(anchor.left)}px`;
    menu.style.top = `${Math.round(anchor.bottom + 4)}px`;
    menu.style.width = `${need}px`;
    menu.style.minWidth = `${need}px`;
  } else {
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
    menu.style.width = "";
  }
  menu.style.minWidth = `${Math.round(field ? anchor.width : Math.min(220, mw))}px`;
}

function showMenu(menu) {
  menu.hidden = false;
  requestAnimationFrame(() => placeMenu(menu));
}

function closeAllMenus() {
  $$(".device-menu").forEach((m) => { m.hidden = true; });
  $$("[aria-haspopup='menu']").forEach((b) => b.setAttribute("aria-expanded", "false"));
}

// Ein Klick direkt nach einem Langdruck darf nichts mehr auswaehlen. Das muss
// global in der Capture-Phase passieren: nach dem Neuzeichnen haengt der
// Handler sonst an einem frisch erzeugten Element ohne Gedaechtnis.
document.addEventListener("click", (ev) => {
  if (state.swallowClicks > 0) {
    state.swallowClicks -= 1;
    ev.stopPropagation();
    ev.preventDefault();
  }
}, true);

// Jede neue Beruehrung setzt den Zaehler zurueck, damit ein abgebrochener
// Langdruck nicht spaeter einen echten Klick verschluckt.
document.addEventListener("pointerdown", () => { state.swallowClicks = 0; }, true);

document.addEventListener("pointerdown", (ev) => {
  const open = [...document.querySelectorAll(".device-menu")].find((m) => !m.hidden);
  if (!open) return;
  if (open.contains(ev.target) || ev.target.closest("[aria-haspopup='menu']")) return;
  ev.preventDefault();
  ev.stopPropagation();
  closeAllMenus();
}, true);

/* ------------------------------------------------------------------ Zurueck-Taste */
const layers = [];
let lastBack = 0;

function pushLayer(closeFn) {
  layers.push(closeFn);
  history.pushState({ abzug: layers.length }, "");
}

function dropLayer() {
  const fn = layers.pop();
  if (fn) closeFn_(fn);
}

function closeFn_(fn) {
  try { fn(); } catch { /* Layer war schon zu */ }
}

window.addEventListener("popstate", (ev) => {
  // Zurück/Vorwärts wechselt den Vorgang, wenn die Adresse einen nennt.
  const target = (ev.state && ev.state.sid) || sessionFromUrl();
  const current = state.session?.id || null;
  if (target !== current) {
    if (target) openSession(target, { history: "none" });
    else closeSessionView();
    return;
  }
  if (layers.length) { dropLayer(); return; }
  if (Date.now() - lastBack < 2500) {
    lastBack = 0;
    history.back();
    return;
  }
  lastBack = Date.now();
  toast("Nochmal zurück, um abzug zu verlassen", "info", 2500);
  history.pushState({ abzug: 0 }, "");
});

/* Klick neben ein Dialogfenster schliesst es */
$$("dialog").forEach((dlg) => {
  dlg.addEventListener("click", (ev) => {
    if (ev.target === dlg) dlg.close();
  });
});

/* ------------------------------------------------------------------ KI-Trennung */
/* Vorschläge liegen am Vorgang (suggestions), der Laufstatus unter ai.
   Ein Vorschlag erscheint am Trenner vor seiner Seite: Klick bestätigt,
   Rechtsklick (oder langer Druck) bietet Verwerfen und Verschieben. */
const AI_SOURCE = { rule: "Regel", llm: "Sprachmodell", vision: "Bildmodell", none: "–" };

function aiT(text) {
  return window.ABZUG_I18N ? window.ABZUG_I18N.t(text) : text;
}

function aiSuggestionMap() {
  return new Map((state.session?.suggestions || []).map((s) => [s.page_id, s]));
}

/** Welche Marke zeigt ein Vorschlag? null = keine (nichts zu entscheiden). */
function aiMarkerState(s) {
  if (s.state !== "pending" && s.state !== "stale") return null;
  const relevant = s.boundary === true || s.needs_review || s.conflict;
  if (!relevant) return null;
  if (s.state === "stale") return "stale";
  if (s.conflict) return "conflict";
  if (s.needs_review || s.boundary !== true) return "review";
  return "suggested";
}

function aiPercent(s) {
  return `${Math.round((Number(s.confidence) || 0) * 100)} %`;
}

function decorateAiMarker(marker, s) {
  const kind = aiMarkerState(s);
  marker.dataset.ai = kind;
  const label = {
    suggested: aiPercent(s),
    review: "prüfen",
    conflict: "Widerspruch",
    stale: "veraltet",
  }[kind];
  const what = s.boundary === true ? "neues Dokument"
    : s.boundary === false ? "zusammenlassen" : "unklar";
  const lines = [
    kind === "stale"
      ? "Vorschlag veraltet – Seiten wurden geändert. „Neu berechnen“ aktualisiert ihn."
      : `Vorschlag: ${what}${s.source !== "rule" && s.source !== "none" ? ` (${aiPercent(s)})` : ""}`,
    s.reason ? `Begründung: ${s.reason}` : "",
    `Quelle: ${AI_SOURCE[s.source] || s.source}`,
    kind === "stale" ? "" : "Klick = bestätigen · Rechtsklick = weitere Aktionen",
  ].filter(Boolean);
  // Zeile für Zeile übersetzen: der Tooltip ist mehrzeilig, die Übersetzung
  // arbeitet auf ganzen Sätzen.
  marker.title = lines.map(aiT).join("\n");
  marker.innerHTML = `<span class="split-label ai-label">${label}</span>`;
  if (kind === "stale") return;
  const menu = (x, y) => openCtx({ clientX: x, clientY: y }, [
    { icon: "i-check", label: "Bestätigen", run: () => decideSuggestion(s.page_id, "accept") },
    { icon: "i-x", label: "Verwerfen", run: () => decideSuggestion(s.page_id, "reject") },
    { icon: "i-arrow-left", label: "Eine Seite früher", run: () => decideSuggestion(s.page_id, "move", -1) },
    { icon: "i-arrow-right", label: "Eine Seite später", run: () => decideSuggestion(s.page_id, "move", 1) },
  ]);
  marker.addEventListener("contextmenu", (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
    menu(ev.clientX, ev.clientY);
  });
  marker.addEventListener("pointerdown", (ev) => {
    if (ev.pointerType !== "touch") return;
    const { clientX, clientY } = ev;
    startLongPress(ev, () => {
      state.swallowClicks = 1;
      menu(clientX, clientY);
    });
  });
}

function aiBadge(s) {
  if (s.ai_state === "running") {
    return '<span class="ai-badge" data-state="running" title="KI-Trennung läuft">'
      + '<svg class="ico" aria-hidden="true"><use href="#i-sparkles"/></svg>KI</span>';
  }
  if (!s.ai_review) return "";
  return `<span class="ai-badge" title="KI-Trennung: ${s.ai_review} Stelle(n) prüfen">`
    + '<svg class="ico" aria-hidden="true"><use href="#i-sparkles"/></svg>prüfen</span>';
}

/** Nach Drehen/Löschen: der Server hat die Vorschläge schon verworfen. */
function aiLocalStale() {
  const sess = state.session;
  if (!sess?.suggestions?.length) return;
  sess.suggestions.forEach((s) => { if (s.state === "pending") s.state = "stale"; });
  if (sess.ai) { sess.ai.stale = true; sess.ai.review = false; }
  renderAiBar();
}

function renderAiBar() {
  const bar = $("#ai-bar");
  if (!bar) return;
  const ai = state.session?.ai;
  const show = ai && (ai.state === "running" || ai.review || ai.stale || ai.hint
    || ai.state === "error" || ai.state === "cancelled" || ai.auto_applied > 0);
  bar.hidden = !show;
  if (!show) return;
  const running = ai.state === "running";
  bar.dataset.state = running ? "running" : ai.state;
  let text = ai.message || "";
  if (running) {
    const step = ai.total ? ` ${ai.progress}/${ai.total}` : "";
    text = `${ai.phase === "ocr" ? "Texterkennung" : "Trennstellen werden gesucht"}${step}`;
  } else if (ai.stale) {
    text = "Vorschläge veraltet – Seiten wurden geändert";
  }
  $("#ai-bar-text").textContent = text;
  const prog = $("#ai-bar-progress");
  prog.hidden = !running;
  if (running) {
    prog.max = Math.max(1, ai.total || 1);
    prog.value = Math.min(ai.progress || 0, prog.max);
  }
  $("#ai-bar-hint").textContent = (ai.hint || "").split(" · ").filter(Boolean).map(aiT).join(" · ");
  $("#ai-bar-cancel").hidden = !running;
  $("#ai-bar-accept").hidden = running || ai.stale || !ai.review;
  $("#ai-bar-rerun").hidden = running || state.aiMode === "off"
    || !(ai.stale || ai.state === "error" || ai.state === "cancelled");
}

function applyAiResponse(res) {
  if (!state.session) return;
  if (res.splits) { state.session.splits = res.splits; state.splits = new Set(res.splits); }
  if (res.suggestions) state.session.suggestions = res.suggestions;
  if (res.pages) state.session.pages = res.pages;
  if ("ai" in res) state.session.ai = res.ai;
  renderPages();
  renderAiBar();
}

async function decideSuggestion(pid, action, delta) {
  if (!state.session) return;
  const sid = state.session.id;
  try {
    const body = { action };
    if (delta) body.delta = delta;
    const res = await api.call(`/api/sessions/${sid}/suggestions/${pid}`, {
      method: "POST", body: JSON.stringify(body),
    });
    applyAiResponse(res);
    loadUndoMenu();
    loadSessions();
    toast({
      accept: "Vorschlag übernommen",
      reject: "Vorschlag verworfen",
      move: "Trenner verschoben",
    }[action], "ok");
  } catch (err) {
    toast(`Vorschlag nicht übernommen: ${err.message}`, "error");
    openSession(sid, { history: "none" });
  }
}

async function acceptAllSuggestions() {
  if (!state.session) return;
  const sid = state.session.id;
  try {
    const res = await api.call(`/api/sessions/${sid}/suggestions/accept-all`, { method: "POST", body: "{}" });
    applyAiResponse(res);
    loadUndoMenu();
    loadSessions();
    toast(res.applied === 1 ? "1 Trenner übernommen" : `${res.applied} Trenner übernommen`, "ok");
  } catch (err) {
    toast(`Vorschlag nicht übernommen: ${err.message}`, "error");
  }
}

async function startAiSplit() {
  if (!state.session) return;
  const sid = state.session.id;
  try {
    const res = await api.call(`/api/sessions/${sid}/ai-split`, { method: "POST", body: "{}" });
    state.session.ai = res.ai;
    renderAiBar();
    watchAi(sid);
  } catch (err) {
    toast(`Analyse nicht gestartet: ${err.message}`, "error");
  }
}

async function cancelAiSplit() {
  if (!state.session) return;
  try {
    await api.call(`/api/sessions/${state.session.id}/ai-split/cancel`, { method: "POST", body: "{}" });
  } catch (err) {
    toast(`Abbrechen fehlgeschlagen: ${err.message}`, "error");
  }
}

/* Laufende Analyse mitzeichnen. grace: so lange auch ohne laufende Analyse
   weiterfragen (nach dem Scan startet sie einen Augenblick später). */
function stopAiPoll() {
  if (state.aiPoll) clearInterval(state.aiPoll);
  state.aiPoll = null;
}

function watchAi(sid, grace = 0) {
  stopAiPoll();
  const until = Date.now() + grace;
  const sigOf = (d) => JSON.stringify([
    d.ai, d.suggestions, d.splits, (d.pages || []).map((p) => [p.id, p.disabled, p.exported]),
  ]);
  let last = state.session ? sigOf(state.session) : "";
  let changed = false;
  let seenRunning = state.session?.ai?.state === "running";
  state.aiPoll = setInterval(async () => {
    if (!state.session || state.session.id !== sid) { stopAiPoll(); return; }
    if (state.polling) return; // der Scan zeichnet gerade selbst
    try {
      const data = await api.call(`/api/sessions/${sid}`);
      if (!state.session || state.session.id !== sid) return;
      const ai = data.ai;
      const running = ai?.state === "running";
      if (running) seenRunning = true;
      const sig = sigOf(data);
      if (sig !== last) {
        changed = true;
        last = sig;
        state.session = data;
        state.splits = new Set(data.splits || []);
        renderPages();
        renderAiBar();
      }
      if (!running && (seenRunning || Date.now() > until)) {
        stopAiPoll();
        if (seenRunning || changed) {
          loadSessions();
          loadUndoMenu();
          if (ai?.state === "done" && ai.auto_applied > 0) statusToast("done", ai.message);
        }
      }
    } catch {
      stopAiPoll();
    }
  }, 1000);
}

$("#ai-bar-cancel").addEventListener("click", cancelAiSplit);
$("#ai-bar-accept").addEventListener("click", acceptAllSuggestions);
$("#ai-bar-rerun").addEventListener("click", startAiSplit);

/* Einstellungen */
function syncAiMenu() {
  $$("#more-menu-list .ai-only").forEach((el) => { el.hidden = state.aiMode === "off"; });
  renderAiBar();
}

function fillAiSettings(data) {
  if (!("ai_split_mode" in data)) return;
  state.aiMode = data.ai_split_mode || "off";
  $$('input[name="ai-mode"]').forEach((r) => { r.checked = r.value === state.aiMode; });
  $("#ai-url").value = data.ai_url || "";
  $("#ai-model").value = data.ai_model || "";
  $("#ai-vision-model").value = data.ai_vision_model || "";
  const pct = Math.round((Number(data.ai_threshold) || 0.9) * 100);
  $("#ai-threshold").value = String(pct);
  $("#ai-threshold-value").textContent = `${pct} %`;
  $("#ai-auto-export").checked = data.ai_auto_export !== false;
  $$('input[name="ai-target"]').forEach((r) => { r.checked = r.value === (data.ai_export_target || ""); });
  $("#ai-ocr-hint").hidden = data.ocr_available !== false;
  $("#ai-state").textContent = "";
  $("#ai-state").dataset.state = "";
  syncAiBlock();
  syncAiMenu();
}

function syncAiBlock() {
  const mode = $('input[name="ai-mode"]:checked')?.value || "off";
  $(".ai-block").dataset.mode = mode;
}

function aiSettingsPayload() {
  return {
    ai_split_mode: $('input[name="ai-mode"]:checked')?.value || "off",
    ai_url: $("#ai-url").value.trim(),
    ai_model: $("#ai-model").value.trim(),
    ai_vision_model: $("#ai-vision-model").value.trim(),
    ai_threshold: (Number($("#ai-threshold").value) || 90) / 100,
    ai_auto_export: $("#ai-auto-export").checked,
    ai_export_target: $('input[name="ai-target"]:checked')?.value || "",
  };
}

$$('input[name="ai-mode"]').forEach((r) => r.addEventListener("change", syncAiBlock));
$("#ai-threshold").addEventListener("input", (ev) => {
  $("#ai-threshold-value").textContent = `${ev.target.value} %`;
});
$("#ai-test").addEventListener("click", async () => {
  const el = $("#ai-state");
  el.dataset.state = "running";
  el.textContent = "prüfe …";
  const { ai_url, ai_model, ai_vision_model } = aiSettingsPayload();
  try {
    const res = await api.call("/api/ai/test", {
      method: "POST", body: JSON.stringify({ ai_url, ai_model, ai_vision_model }),
    });
    el.dataset.state = res.ok ? "accepted" : "error";
    el.textContent = res.ok ? `erreichbar (${res.info})` : `nicht erreichbar – ${res.info}`;
  } catch (err) {
    el.dataset.state = "error";
    el.textContent = err.message;
  }
});

/* ------------------------------------------------------------------ Start */
(async function boot() {
  applyLayout();
  watchDialogs();
  applyScanSettings();
  initLanguageMenu();
  applyScanMode(localStorage.getItem("abzug-scan-mode") || "new");
  loadUndoMenu();
  // Ein Wachposten im Verlauf: damit die Zurueck-Taste zuerst hier landet
  // und wir sie abfangen koennen, statt die Seite zu verlassen.
  const fromUrl = sessionFromUrl();
  if (!history.state || history.state.abzug === undefined) {
    history.replaceState({ abzug: fromUrl ? "session" : "root", sid: fromUrl }, "");
  }
  await loadTargets();
  await loadSettings();
  await loadDevices();
  await loadSessions();
  const wanted = fromUrl || state.sessions[0]?.id || null;
  if (wanted) await openSession(wanted, { history: "replace" });
  // Laeuft ein Scan in einem anderen Vorgang, muss der Knopf auch dort
  // die Stopptaste sein (z. B. nach dem Oeffnen auf einem zweiten Geraet).
  await watchForeignScan();
  // Auch waehrend die Seite offen ist: startet ein Scan auf einem anderen
  // Geraet, wird der Knopf hier ebenfalls zur Stopptaste.
  setInterval(() => {
    if (!state.scanning && !state.polling) watchForeignScan();
  }, 3000);
  renderPages();
  refreshDevicePill();
})();
