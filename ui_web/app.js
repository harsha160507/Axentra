/* Axentra analyst desk: plain JS over the FastAPI endpoints (same origin). */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function api(path, opts) {
  const r = await fetch(path, opts);
  let body = null;
  try { body = await r.json(); } catch { body = null; }
  if (!r.ok) { const e = new Error((body && body.detail) || r.statusText); e.status = r.status; throw e; }
  return body;
}
const post = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

/* Indian number words: lakh and crore */
function inr(x) {
  if (x == null || isNaN(x)) return "-";
  const a = Math.abs(x);
  if (a >= 1e7) return `Rs ${(x / 1e7).toFixed(2)} crore`;
  if (a >= 1e5) return `Rs ${(x / 1e5).toFixed(1)} lakh`;
  return `Rs ${Math.round(x).toLocaleString("en-IN")}`;
}
const pct = (x, d = 1) => (x == null || isNaN(x) ? "-" : `${(100 * x).toFixed(d)}%`);
const short = (t) => (t || "").slice(0, 6);

const CODE_TEXT = {
  FAST_FORWARD: "Money leaves fast",
  MANY_IN_FEW_OUT: "Many payers, few payees",
  PASS_THROUGH: "Money passes straight through",
  DORMANT_BURST: "Woke up from dormancy",
  EXIT_DIVERSITY: "Cashes out many ways",
  CASH_CRYPTO_EXIT: "Leaves as cash or crypto",
  HISTORY_CHANGE: "Unlike its own past",
  SHARED_FINGERPRINT: "Shares a phone or device",
  YOUNG_IN_COHORT: "New account in an opening cohort",
  YOUNG_SHARED_ID: "New account on a shared device",
  SYNC_TIMING: "Moves in lockstep with others",
  CROSS_BANK_LINK: "Tied to a flagged account at the other bank",
  NONRETAIL_MERCHANT: "Pays unusual merchants",
};
const CHECK_TEXT = {
  billing_pattern: "Business billing pattern",
  repeat_counterparties: "Regular, repeat customers",
  payroll_regular: "Regular salary coming in",
  passport: "Merchant passport from its bank",
  steady_history: "Steady takings week to week",
  retail_billing_pattern: "Retail receipts pattern",
};
const LINK = {
  common_exit: { c: "var(--l-exit)", name: "Same cash-out point" },
  common_source: { c: "var(--l-source)", name: "Same victims" },
  shared_fingerprint: { c: "var(--l-fp)", name: "Same phone or device" },
  opening_cohort: { c: "var(--l-cohort)", name: "Opened together" },
  sync_timing: { c: "var(--l-sync)", name: "Move in lockstep" },
};

const state = { bank: "A", queue: [], token: null, caseId: null, ring: "FR0077", linksOn: false };

/* ---------------- navigation ---------------- */
function go(page) {
  $$(".nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.page === page ? "page" : "false"));
  $$(".page").forEach((p) => p.classList.toggle("on", p.id === `page-${page}`));
  if (page === "ring") loadRing(state.ring);
  if (page === "attacker") loadAttacker();
  if (page === "privacy") loadPrivacy();
  if (page === "cases") renderCase();
  window.scrollTo({ top: 0 });
}
$$(".nav button").forEach((b) => b.addEventListener("click", () => go(b.dataset.page)));
$$("[data-goto]").forEach((a) => a.addEventListener("click", () => go(a.dataset.goto)));

/* ---------------- alerts ---------------- */
async function loadQueue(bank) {
  state.bank = bank;
  $$("[data-bank]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.bank === bank));
  $("#who-bank").textContent = `Bank ${bank} fraud desk`;
  const rows = await api(`/queue?bank=${bank}&limit=40`);
  state.queue = rows;
  $("#q-count").textContent = `top ${rows.length} at freeze or escalate`;
  $("#queue").innerHTML = rows.map((r, i) => `
    <li role="option" data-i="${i}" aria-selected="false" tabindex="0">
      <span class="bar ${r.band}"></span>
      <div><div class="t">${short(r.token)} <span style="font-weight:400;color:var(--muted)">in ring ${esc(r.ring_id || "none")}</span></div>
        <div class="s">${r.band === "escalate" ? "Escalate" : "Freeze"}, score ${r.score_joined.toFixed(2)}${r.score_joined > r.score_alone + 1e-6 ? `, raised by the other bank from ${r.score_alone.toFixed(2)}` : ""}</div></div>
      <div class="m"><b>${inr(r.money_reachable)}</b><span>reachable in ring</span></div>
    </li>`).join("") || `<li class="empty">No alerts for Bank ${bank}</li>`;
  $$("#queue li[data-i]").forEach((li) => {
    const pick = () => selectAlert(+li.dataset.i);
    li.addEventListener("click", pick);
    li.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
  });
  if (rows.length) { await selectAlert(0); await hero(rows[0]); }
}

async function hero(top) {
  $("#h-crumb").textContent = `Bank ${state.bank} / ring ${top.ring_id || "none"}`;
  if (!top.ring_id) { $("#h-title").textContent = `Account ${short(top.token)} is the top alert`; return; }
  $("#h-text").textContent = `Reading ring ${top.ring_id}...`;
  const r = await api(`/ring/${top.ring_id}?view=joined&links=on`);
  const s = r.stats, banks = s.banks.length > 1 ? "two banks" : `Bank ${s.banks[0]}`;
  $("#h-title").textContent = `Ring ${r.ring_id}: ${s.size} accounts across ${banks}`;
  const exits = s.exit_types.map((x) => ({ bank_transfer: "transfers", cash: "cash", merchant_qr: "QR shops", wallet: "wallets", crypto: "crypto" }[x] || x));
  $("#h-text").textContent = `${inr(s.total_volume)} has moved through these accounts since ${new Date(s.first_inflow_ts).toLocaleDateString("en-IN", { day: "numeric", month: "long" })}. ${Math.round(100 * s.forwarded_share)}% of what comes in is passed on, out through ${exits.join(", ")}. Neither bank can see the whole ring alone.`;
  $("#h-pills").innerHTML = `
    <span class="pill red">${top.band === "escalate" ? "Escalate" : "Freeze"}: money moving</span>
    <span class="pill">Ring score ${s.ring_score.toFixed(2)}</span>
    <span class="pill blue">${r.edges.filter((e) => e.kind !== "money").length} link edges</span>
    ${s.banks.length > 1 ? '<span class="pill amber">Crosses the bank boundary</span>' : ""}`;
  $("#h-reach").textContent = inr(s.money_reachable);
  $("#h-reach-sub").textContent = `across ${s.size} accounts, not frozen yet`;
}

async function selectAlert(i) {
  $$("#queue li").forEach((li) => li.setAttribute("aria-selected", li.dataset.i == i));
  const row = state.queue[i];
  state.token = row.token;
  const a = await api(`/account/${row.token}`);
  const reasons = a.reasons || [];
  $("#evidence").innerHTML = `
    <div class="score">
      <div><small>Own bank's score</small><b>${a.score_alone.toFixed(2)}</b><div class="meter"><i style="width:${100 * a.score_alone}%"></i></div></div>
      <div><small>With the other bank</small><b>${a.score_joined.toFixed(2)}</b><div class="meter"><i style="width:${100 * a.score_joined}%"></i></div></div>
      <div><small>Ring</small><b>${esc(a.ring_id || "none")}</b></div>
    </div>
    ${reasons.map((r) => `
      <details class="reason">
        <summary><div><b>${esc(CODE_TEXT[r.code] || r.code)}</b><span class="why">${esc(r.text.replace(" (below threshold)", ""))}</span></div>
          <span class="str ${r.fired ? "" : "weak"}">${r.fired ? "fired" : "weak"} ${r.strength.toFixed(2)}</span></summary>
        <div class="txns">${(r.txn_ids || []).map((t) => `<span class="chip">${esc(t)}</span>`).join("")}</div>
      </details>`).join("")}`;
  $("#counter").innerHTML = (a.counter_evidence || []).map((c) => `
    <li><span class="ic ${c.fired ? "yes" : ""}">${c.fired ? "✓" : "✗"}</span>
      <div><b>${esc(CHECK_TEXT[c.check] || c.check)}</b>: <span>${c.fired ? "" : "not seen. "}${esc(c.detail)}</span></div></li>`).join("");
}

async function loadLookalike() {
  try {
    const l = await api("/lookalike");
    $("#look-score").textContent = `score ${l.score_joined.toFixed(2)}, stays clear`;
    $("#lookalike").innerHTML = `
      <p class="callout" style="margin:0 0 12px">Merchant ${short(l.token)} at Bank ${l.bank} ${esc(l.why)}.</p>
      <ul class="checks">${l.counter_evidence.map((c) => `
        <li><span class="ic ${c.fired ? "yes" : ""}">${c.fired ? "✓" : "✗"}</span>
        <div><b>${esc(CHECK_TEXT[c.check] || c.check)}</b>: <span>${esc(c.detail)}</span></div></li>`).join("")}</ul>`;
  } catch { $("#lookalike").innerHTML = '<div class="empty">No lookalike to show</div>'; }
}

$$("[data-bank]").forEach((b) => b.addEventListener("click", () => loadQueue(b.dataset.bank)));
$("#open-case").addEventListener("click", async () => {
  if (!state.token) return;
  try {
    const c = await post("/case", { token: state.token, user: "analyst1" });
    state.caseId = c.case_id;
    go("cases");
  } catch (e) { alert(e.message); }
});

/* ---------------- ring view ---------------- */
const NODE_W = 96, NODE_H = 40;
const ring = { data: null, pos: {}, from: {}, to: {}, raf: 0, hover: null };

const BIG = 16;
function layouts(nodes, W, H) {
  const big = nodes.length > BIG;
  const groups = {};
  // big rings: each bank's own view; small rings: each links-off ring
  nodes.forEach((n) => { const g = big ? `Bank ${n.bank}` : (n.ring_links_off || "none"); (groups[g] = groups[g] || []).push(n); });
  const keys = Object.keys(groups).sort((a, b) => (a === "none") - (b === "none") || a.localeCompare(b));
  const off = {}, clusters = [];
  if (big) {
    const cw = W / keys.length;
    keys.forEach((k, gi) => {
      const g = groups[k], cx = cw * (gi + 0.5), cy = H / 2;
      const R = Math.min(cw / 2 - 48, H / 2 - 50) * Math.min(1, Math.sqrt(g.length / 24) + 0.25);
      g.forEach((n, j) => { const a = (2 * Math.PI * j) / g.length - Math.PI / 2; off[n.token] = { x: cx + R * Math.cos(a), y: cy + R * Math.sin(a) }; });
      clusters.push({ k: `${k} sees ${g.length}`, x: cx, y: cy, rx: R + 24, ry: R + 24 });
    });
  } else {
    const cellW = 2 * (NODE_W + 18) + 36, cols = Math.max(1, Math.min(keys.length, Math.floor(W / cellW)));
    const rows = Math.ceil(keys.length / cols), cw = W / cols, ch = Math.min(150, H / rows);
    const top = (H - ch * rows) / 2;
    keys.forEach((k, gi) => {
      const cx = cw * (gi % cols + 0.5), cy = top + ch * (Math.floor(gi / cols) + 0.5);
      const g = groups[k], m = g.length;
      g.forEach((n, j) => { off[n.token] = { x: cx + (j - (m - 1) / 2) * (NODE_W + 18), y: cy }; });
      clusters.push({ k: k === "none" ? "in no ring" : `ring ${k} alone`, x: cx, y: cy, rx: m * (NODE_W + 18) / 2 + 12, ry: NODE_H / 2 + 20 });
    });
  }
  // links on: one ring; pairs (or each bank) kept side by side
  const order = keys.flatMap((k) => groups[k]);
  const on = {}, m = order.length;
  const pad = big ? 30 : NODE_W / 2 + 16;
  const Rx = W / 2 - pad, Ry = H / 2 - (big ? 30 : NODE_H / 2 + 16);
  order.forEach((n, j) => { const a = (2 * Math.PI * j) / m - Math.PI / 2; on[n.token] = { x: W / 2 + Rx * Math.cos(a), y: H / 2 + Ry * Math.sin(a) }; });
  return { off, on, clusters, single: keys.length === 1, big, groups };
}

function edgeColor(e) { return e.kind === "money" ? "var(--money)" : (LINK[e.type] || { c: "var(--muted)" }).c; }

async function loadRing(id) {
  state.ring = id;
  $$("#r-ids button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.ring === id));
  const d = await api(`/ring/${id}?view=joined&links=on`);
  const svg = $("#ring-svg");
  const W = svg.clientWidth || 900, H = svg.clientHeight || 640;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const L = layouts(d.nodes, W, H);
  // merge both directions of a money edge, keep each link edge
  const money = {}, links = [];
  d.edges.forEach((e) => {
    if (e.kind === "money") {
      const k = [e.source, e.target].sort().join("|");
      money[k] = money[k] || { ...e, weight: 0, evidence: [] };
      money[k].weight += e.weight; money[k].evidence.push(...e.evidence);
    } else links.push(e);
  });
  const edges = [...Object.values(money), ...links];
  const maxW = Math.max(1, ...Object.values(money).map((e) => e.weight));
  ring.data = { d, L, edges, W, H };
  const bankOf = Object.fromEntries(d.nodes.map((n) => [n.token, n.bank]));
  const s = d.stats;
  svg.innerHTML = `
    <g id="g-cl">${L.clusters.map((c) => `
      <ellipse class="cluster" cx="${c.x}" cy="${c.y}" rx="${c.rx}" ry="${c.ry}"/>
      <text class="cluster-lbl" x="${c.x}" y="${c.y - c.ry - 6}" text-anchor="middle">${esc(c.k)}</text>`).join("")}</g>
    <g id="g-e">${edges.map((e, i) => `<line class="e ${e.kind === "money" ? "money" : "link"}${bankOf[e.source] !== bankOf[e.target] ? " cross" : ""}" data-i="${i}" stroke="${edgeColor(e)}"
        stroke-width="${e.kind === "money" ? 1.5 + 3 * e.weight / maxW : 1.4}"/>`).join("")}</g>
    <g id="g-n">${L.big ? d.nodes.map((n) => `
      <g class="node dot ${n.band}" data-t="${n.token}" tabindex="0" aria-label="Account ${short(n.token)}, Bank ${n.bank}">
        <circle r="${7 + 5 * n.p}" fill="${n.bank === "A" ? "var(--ink)" : "var(--blue)"}"/>
      </g>`).join("") : d.nodes.map((n) => `
      <g class="node ${n.band}" data-t="${n.token}" tabindex="0" aria-label="Account ${short(n.token)}">
        <rect class="card" x="${-NODE_W / 2}" y="${-NODE_H / 2}" width="${NODE_W}" height="${NODE_H}" rx="8"/>
        <rect class="edge" x="${-NODE_W / 2}" y="${-NODE_H / 2}" width="5" height="${NODE_H}" rx="2" fill="${n.band === "escalate" ? "var(--red)" : n.band === "freeze" ? "var(--amber)" : "var(--muted)"}"/>
        <text class="lbl" x="${-NODE_W / 2 + 13}" y="-3">${short(n.token)}</text>
        <text class="sub" x="${-NODE_W / 2 + 13}" y="12">Bank ${n.bank}, p ${n.p.toFixed(2)}</text>
      </g>`).join("")}</g>
    <g id="g-tip" class="tip" visibility="hidden"><rect rx="6" height="40"/><text class="t1" y="17"></text><text class="t2" y="32"></text></g>`;
  svg.classList.toggle("big", L.big);
  ring.pos = { ...(state.linksOn ? L.on : L.off) };
  draw();
  bindRing();
  // copy per ring
  if (L.big) {
    $("#r-title").textContent = `One ring, cut in two by the bank boundary`;
    $("#r-text").textContent = `Bank A and Bank B each see only their own accounts. Shared victims, cash-out points and phones, matched as keyed tokens, show it is one operator's ring.`;
    $("#r-joins-h").textContent = "What joins the two sides";
    $("#r-off").textContent = "Money only: each bank's view";
    $("#r-banks").hidden = false;
  } else {
    $("#r-title").textContent = "One operator, split into pairs";
    $("#r-text").textContent = "Each pair looks harmless on its own and never pays the others. The traces one operator leaves (shared victims, exits and phones) join them back into one ring.";
    $("#r-joins-h").textContent = "What joins the pairs";
    $("#r-off").textContent = "Money only: separate pairs";
    $("#r-banks").hidden = true;
  }
  // side panel
  $("#r-reach").textContent = inr(s.money_reachable);
  $("#r-reach-sub").textContent = `${s.size} accounts, ${s.banks.length > 1 ? "Banks A and B" : `all at Bank ${s.banks[0]}`}`;
  $("#r-band").textContent = `ring score ${s.ring_score.toFixed(2)}, ${s.band}`;
  $("#r-facts").innerHTML = `
    <div><small>Accounts</small><b>${s.size}</b></div>
    <div><small>Money moved</small><b>${inr(s.total_volume)}</b></div>
    <div><small>Passed straight on</small><b>${pct(s.forwarded_share, 0)}</b></div>
    <div><small>Average account score</small><b>${s.mean_p.toFixed(2)}</b></div>`;
  const byType = {};
  links.forEach((e) => { (byType[e.type] = byType[e.type] || []).push(e); });
  $("#r-joins").innerHTML = Object.entries(byType).sort((a, b) => b[1].length - a[1].length).map(([t, es]) => `
    <li style="--c:${(LINK[t] || {}).c || "var(--muted)"}"><div class="row"><span class="type">${(LINK[t] || {}).name || t}</span><span class="count">${es.length} links</span></div>
      <p>${esc(describe(es[0]))}</p></li>`).join("") || '<li class="empty">No link edges in this ring</li>';
  setLinks(state.linksOn, true);
}

function describe(e) {
  const ev = (e.evidence || []).filter(Boolean);
  const head = ev[0] ? String(ev[0]) : "";
  const n = Math.max(0, ev.length - 1);
  switch (e.type) {
    case "common_exit": return `Both paid out at ${head}${n ? `, ${n} matching payments` : ""}.`;
    case "common_source": return `The same victim ${head} paid both${n ? `, ${n} payments` : ""}.`;
    case "shared_fingerprint": return `Signed in from the same ${head.startsWith("ip") ? "network" : "device"}: ${ev.join(", ")}.`;
    case "opening_cohort": return `Opened together: ${ev.join(", ")}.`;
    case "sync_timing": return `Hour-by-hour activity moves together: ${ev.join(", ")}.`;
    default: return ev.join(", ");
  }
}

function draw() {
  const { d, edges } = ring.data;
  $$("#g-n .node").forEach((g) => { const p = ring.pos[g.dataset.t]; g.setAttribute("transform", `translate(${p.x},${p.y})`); });
  $$("#g-e line").forEach((l) => {
    const e = edges[+l.dataset.i], a = ring.pos[e.source], b = ring.pos[e.target];
    if (!a || !b) return;
    l.setAttribute("x1", a.x); l.setAttribute("y1", a.y); l.setAttribute("x2", b.x); l.setAttribute("y2", b.y);
  });
}

function setLinks(on, instant = false) {
  state.linksOn = on;
  $("#r-on").setAttribute("aria-pressed", on); $("#r-off").setAttribute("aria-pressed", !on);
  const { L, d, edges } = ring.data;
  const s = d.stats;
  $$("#g-e line.link").forEach((l) => l.classList.toggle("hidden", !on));
  $$("#g-cl *").forEach((c) => (c.style.opacity = on ? 0 : 1));
  const nLinks = edges.filter((e) => e.kind !== "money").length;
  if (on) {
    $("#r-verdict").innerHTML = `<b>One ring.</b> ${s.size} accounts${L.big ? " across both banks" : ""}, joined by ${nLinks} link edges: the traces one operator left behind.${L.big ? ` The bold lines are the ${$$("#g-e line.link.cross").length} shared traces that cross the bank boundary. Point at any dot to see all of its ties.` : ""}`;
  } else if (L.big) {
    const sides = Object.entries(L.groups).map(([k, g]) => `${k} sees ${g.length}`).join(", ");
    $("#r-verdict").innerHTML = `<b>Each bank sees only its side.</b> ${sides} accounts. Switch link edges on to see the ${nLinks} shared traces that make it one ring.`;
  } else if (L.single) {
    $("#r-verdict").innerHTML = `<b>Already one ring by money alone.</b> Switch link edges on to see the ${nLinks} shared traces that tie its accounts together.`;
  } else {
    $("#r-verdict").innerHTML = `<b>${s.rings_links_off.length} separate pairs${s.accounts_in_no_ring_links_off ? ` and ${s.accounts_in_no_ring_links_off} lone account` : ""}.</b> No money crosses between them, so each looks like a small, unrelated alert.`;
  }
  const target = on ? L.on : L.off;
  cancelAnimationFrame(ring.raf);
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (instant || reduce) { ring.pos = { ...target }; draw(); return; }
  const from = { ...ring.pos }, t0 = performance.now(), dur = 1100;
  const ease = (t) => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const step = (now) => {
    const k = ease(Math.min(1, (now - t0) / dur));
    for (const t in target) { const a = from[t] || target[t], b = target[t]; ring.pos[t] = { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k }; }
    draw();
    if (k < 1) ring.raf = requestAnimationFrame(step);
  };
  ring.raf = requestAnimationFrame(step);
}

// one floating label, drawn above every dot and line, kept inside the canvas
function tip(tok) {
  const t = $("#g-tip"), { d, W, H, L } = ring.data;
  if (!t) return;
  const n = tok && L.big && d.nodes.find((x) => x.token === tok);
  if (!n) { t.setAttribute("visibility", "hidden"); return; }
  const p = ring.pos[tok];
  $(".t1", t).textContent = `Account ${short(tok)}`;
  $(".t2", t).textContent = `Bank ${n.bank}, score ${n.p.toFixed(2)}`;
  t.setAttribute("visibility", "visible");
  const w = Math.max($(".t1", t).getComputedTextLength(), $(".t2", t).getComputedTextLength()) + 20;
  $("rect", t).setAttribute("width", w);
  $$("text", t).forEach((x) => x.setAttribute("x", 10));
  const r = 7 + 5 * n.p + 8;
  let x = p.x + r;
  if (x + w > W - 4) x = p.x - r - w;
  const y = Math.max(4, Math.min(H - 44, p.y - 20));
  t.setAttribute("transform", `translate(${x},${y})`);
}

function bindRing() {
  const { edges } = ring.data;
  const hot = (tok) => {
    $$("#g-n .node").forEach((g) => { g.classList.toggle("hot", g.dataset.t === tok); });
    const tied = new Set([tok]);
    $$("#g-e line").forEach((l) => {
      const e = edges[+l.dataset.i], on = tok && (e.source === tok || e.target === tok);
      if (on) { tied.add(e.source); tied.add(e.target); }
      l.classList.toggle("dim", !!tok && !on); l.classList.toggle("hot", !!on);
    });
    $$("#g-n .node").forEach((g) => g.classList.toggle("dim", !!tok && !tied.has(g.dataset.t)));
    tip(tok);
    if (!tok) return;
    const mine = edges.filter((e) => (e.source === tok || e.target === tok) && (state.linksOn || e.kind === "money"));
    const count = {};
    mine.forEach((e) => { const k = e.kind === "money" ? "money" : e.type; count[k] = (count[k] || 0) + 1; });
    const parts = Object.entries(count).map(([k, n]) => `${n} ${k === "money" ? "by money" : (LINK[k] || {}).name.toLowerCase()}`);
    $("#r-ev").innerHTML = `<b>Account ${short(tok)}</b> is tied to ${tied.size - 1} others: ${parts.join(", ") || "none"}.`;
  };
  $$("#g-n .node").forEach((g) => {
    g.addEventListener("mouseenter", () => hot(g.dataset.t));
    g.addEventListener("focus", () => hot(g.dataset.t));
    g.addEventListener("mouseleave", () => hot(null));
  });
  $$("#g-e line").forEach((l) => l.addEventListener("click", () => {
    const e = edges[+l.dataset.i];
    const what = e.kind === "money" ? "Money" : (LINK[e.type] || {}).name;
    $("#r-ev").innerHTML = `<b>${what}</b> between ${short(e.source)} and ${short(e.target)}${e.kind === "money" ? `: ${inr(e.weight)} in total.` : `, strength ${(+e.weight).toFixed(2)}. ${esc(describe(e))}`}`;
  }));
}
$("#r-on").addEventListener("click", () => setLinks(true));
$("#r-off").addEventListener("click", () => setLinks(false));
$$("#r-ids button").forEach((b) => b.addEventListener("click", () => { state.linksOn = false; loadRing(b.dataset.ring); }));
window.addEventListener("resize", () => { if ($("#page-ring").classList.contains("on")) loadRing(state.ring); });

/* ---------------- attacker ---------------- */
const SC = {
  plain: ["Plain rings", "reference: no evasion"],
  split_shared: ["Split into pairs", "pairs share victims or exits"],
  split_clean: ["Split, nothing shared", "held out from training"],
  two_banks: ["Spread over two banks", ""],
  multi_exit: ["Cash out many ways", "QR, cash, crypto, wallets"],
  slow_days: ["Slowed to days", ""], slow_weeks: ["Slowed to weeks", ""], slow_months: ["Slowed to months", ""],
  size_3_5: ["3 to 5 accounts", ""], size_6_20: ["6 to 20 accounts", ""], size_50_100: ["50 to 100 accounts", ""],
  held_out_trading_wash: ["Trading business front", "type never seen in training"],
  all_evasions: ["All evasions at once", "split, two banks, many exits, slowed"],
  merchant_hub_passports_off: ["Busy honest shops", "passports off: frozen by mistake"],
  merchant_hub_passports_on: ["Busy honest shops", "passports on: frozen by mistake"],
};
const GROUPS = [
  ["Reference", ["plain"]],
  ["Change the shape", ["split_shared", "split_clean", "two_banks", "multi_exit", "all_evasions"]],
  ["Slow down", ["slow_days", "slow_weeks", "slow_months"]],
  ["Any size, any type", ["size_3_5", "size_6_20", "size_50_100", "held_out_trading_wash"]],
  ["Honest lookalikes (lower is better)", ["merchant_hub_passports_off", "merchant_hub_passports_on"]],
];
let attackerLoaded = false;
async function loadAttacker() {
  if (attackerLoaded) return;
  const [rows, frames] = await Promise.all([api("/results/attacker"), api("/attacker/animation").catch(() => null)]);
  attackerLoaded = true;
  const by = Object.fromEntries(rows.map((r) => [r.scenario, r]));
  const all = by.all_evasions;
  $("#a-all").textContent = pct(all.ring_detection_rate);
  $("#a-all-sub").textContent = `${all.detected} of ${all.n_rings} rings caught; plain rings ${pct(by.plain.ring_detection_rate)}`;
  $("#a-bars").innerHTML = GROUPS.map(([g, list]) => `<li class="group">${g}</li>` + list.filter((s) => by[s]).map((s) => {
    const r = by[s], [nm, sub] = SC[s] || [s, ""], count = r.kind === "count";
    const hub = s.startsWith("merchant_hub");
    const fill = count ? 100 * r.detected / r.n_rings : 100 * r.ring_detection_rate;
    return `<li><div class="nm">${nm}${sub ? `<small>${sub}</small>` : ""}</div>
      <div class="track" title="${r.detected} of ${r.n_rings}"><span class="fill ${s === "plain" ? "ref" : hub ? "cost" : ""}" style="width:${Math.max(fill, hub ? 0.6 : 0)}%"></span>
        ${count || hub ? "" : `<span class="ci" style="left:${100 * r.lo}%;width:${100 * (r.hi - r.lo)}%"></span>`}</div>
      <div class="val">${count ? `${r.detected} of ${r.n_rings}` : hub ? `${r.detected} of ${r.n_rings}` : pct(r.ring_detection_rate)}<small>${hub ? "shops frozen" : count ? "too few for a rate" : `${r.detected} of ${r.n_rings} rings`}</small></div></li>`;
  }).join("")).join("");
  if (frames) { sliderPanel("speed", frames.speed, ["Normal pace", "Days", "Weeks", "Months"]); sliderPanel("size", frames.size, ["3 to 5", "6 to 20", "50 to 100"]); }
}

function sliderPanel(key, list, labels) {
  const seg = $(`#a-${key}`);
  seg.innerHTML = list.map((f, i) => `<button data-i="${i}" aria-pressed="${i === 0}">${labels[i] || f.scenario}</button>`).join("");
  const show = (i) => {
    $$("button", seg).forEach((b) => b.setAttribute("aria-pressed", +b.dataset.i === i));
    const f = list[i], count = f.kind === "count";
    $(`#a-${key}-k`).innerHTML = `
      <div><small>Rings caught</small><b>${count ? `${f.detected} of ${f.n_rings}` : pct(f.ring_detection_rate)}</b><span>${count ? "too few for a rate" : `95%: ${pct(f.lo, 0)} to ${pct(f.hi, 0)}`}</span></div>
      <div><small>Flags that were mules</small><b>${f.precision != null ? f.precision.toFixed(2) : "-"}</b><span>precision</span></div>
      <div><small>Time to catch</small><b>${f.time_to_catch_hours != null ? `${Math.round(f.time_to_catch_hours)} h` : "-"}</b><span>${f.caught_before_inflow ? `${f.caught_before_inflow} flagged before any money` : "median after first money in"}</span></div>`;
    spark($(`#a-${key}-s`), f.timeline, f.n_rings);
  };
  $$("button", seg).forEach((b) => b.addEventListener("click", () => show(+b.dataset.i)));
  show(0);
}

function spark(svg, tl, n) {
  const W = svg.clientWidth || 500, H = svg.clientHeight || 150, P = 28;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const x = (i) => P + (W - 2 * P) * i / Math.max(1, tl.length - 1), y = (v) => H - P - (H - 2 * P) * v / n;
  const pts = tl.map((p, i) => `${x(i)},${y(p.caught)}`).join(" ");
  svg.innerHTML = `
    <line x1="${P}" x2="${W - P}" y1="${y(n)}" y2="${y(n)}" stroke="var(--line)" stroke-dasharray="3 3"/>
    <text x="${P}" y="${y(n) - 6}" font-size="11" fill="var(--muted)">all ${n} rings</text>
    <polygon points="${P},${H - P} ${pts} ${W - P},${H - P}" fill="var(--blue-soft)"/>
    <polyline points="${pts}" fill="none" stroke="var(--blue)" stroke-width="2"/>
    <text x="${P}" y="${H - 8}" font-size="11" fill="var(--muted)">1 May</text>
    <text x="${W - P}" y="${H - 8}" font-size="11" fill="var(--muted)" text-anchor="end">30 Jun: ${tl[tl.length - 1].caught} caught</text>`;
}

/* ---------------- privacy and results ---------------- */
let privacyLoaded = false;
async function loadPrivacy() {
  if (privacyLoaded) return;
  const [curve, cross, metrics, loose] = await Promise.all([
    api("/results/disclosure"), api("/results/crossbank"), api("/results/metrics"),
    api("/results/disclosure_loose").catch(() => null)]);
  privacyLoaded = true;
  const op = curve[0];
  $("#p-disc").textContent = `${op.pct_customers_disclosed.toFixed(1)}%`;
  $("#p-disc-sub").textContent = `catching ${pct(op.ring_detection_rate)} of rings, ${op.false_positives_added} honest accounts added`;
  const alone = cross.find((r) => r.row === "joined_passports_off");
  drawCurve($("#p-curve"), curve, loose, alone ? alone.ring_detection_rate : null);
  const NAME = { bank_a_alone: "Bank A alone", bank_b_alone: "Bank B alone", joined_passports_off: "Joined, passports off", joined_passports_on: "Joined, passports on" };
  $("#p-cross").innerHTML = `<tr><th>View</th><th class="n">Rings caught</th><th class="n">Flags that were mules</th><th class="n">Honest added</th><th class="n">Disclosed</th></tr>` +
    cross.map((r) => `<tr><td>${NAME[r.row] || r.row}</td><td class="n">${pct(r.ring_detection_rate)}</td><td class="n">${r.precision.toFixed(2)}</td><td class="n">${r.false_positives_added}</td><td class="n">${(+r.pct_customers_disclosed).toFixed(1)}%</td></tr>`).join("");
  const MN = {
    precision_freeze: ["Flags that were mules", (v) => pct(v)], ring_detection_rate: ["Rings caught", (v) => pct(v)],
    account_recall: ["Mule accounts caught", (v) => pct(v)], false_positive_rate: ["Honest accounts flagged (monitor or above)", (v) => pct(v)],
    genuine_touched_per_10k: ["Honest accounts frozen, per 10,000", (v) => Math.round(v)], time_to_catch_hours: ["Median time to catch", (v) => `${v.toFixed(1)} h`],
    money_not_recovered_per_1k: ["Money not recovered, per 1,000 accounts", inr], victims_still_paying: ["Victims still paying at the end", (v) => Math.round(v)],
    analyst_hours_saved: ["Analyst hours saved", (v) => `${v.toFixed(0)} h`], baseline_gap: ["Lead over the simple baseline, same alert budget", (v) => `+${(100 * v).toFixed(1)} points`],
  };
  $("#p-metrics").innerHTML = `<tr><th>Measure</th><th class="n">Result</th><th class="n">95% interval</th><th class="n">Target</th><th class="n">Met</th></tr>` +
    metrics.map((m) => { const [nm, f] = MN[m.metric] || [m.metric, (v) => v]; const met = String(m.met);
      return `<tr><td>${nm}</td><td class="n"><b>${f(+m.value)}</b></td><td class="n">${m.lo != null && m.lo !== "" && !isNaN(m.lo) ? `${pct(+m.lo)} to ${pct(+m.hi)}` : ""}</td>
        <td class="n">${target(m)}</td>
        <td class="n">${met === "true" || met === "True" ? '<span class="ok">Met</span>' : met === "false" || met === "False" ? '<span class="miss">Missed</span>' : ""}</td></tr>`; }).join("");
}

function target(m) {
  if (m.target === "reported") return "reported";
  const [op, v] = String(m.target).split(" ");
  const word = { ">=": "at least", "<=": "at most", ">": "above" }[op] || op;
  const val = m.metric === "genuine_touched_per_10k" ? v : m.metric === "baseline_gap" ? "0 points" : pct(+v, 0);
  return `${word} ${val}`;
}

function drawCurve(svg, curve, loose, alone) {
  const W = svg.clientWidth || 700, H = svg.clientHeight || 360, L = 52, R = 20, T = 20, B = 40;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const all = [...curve, ...(loose || [])];
  const xmax = Math.ceil(Math.max(...all.map((r) => r.pct_customers_disclosed)) / 5) * 5;
  const ys = all.map((r) => 100 * r.ring_detection_rate);
  const ymin = Math.floor(Math.min(...ys) - 1), ymax = Math.ceil(Math.max(...ys) + 1);
  const x = (v) => L + (W - L - R) * v / xmax, y = (v) => T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin));
  const path = (rows) => rows.map((r) => `${x(r.pct_customers_disclosed)},${y(100 * r.ring_detection_rate)}`).join(" ");
  let g = "";
  for (let v = ymin; v <= ymax; v++) g += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line-2)"/><text x="${L - 8}" y="${y(v) + 4}" font-size="11" fill="var(--muted)" text-anchor="end">${v}%</text>`;
  for (let v = 0; v <= xmax; v += 5) g += `<text x="${x(v)}" y="${H - B + 18}" font-size="11" fill="var(--muted)" text-anchor="middle">${v}%</text>`;
  g += `<text x="${(L + W - R) / 2}" y="${H - 6}" font-size="12" fill="var(--ink-2)" text-anchor="middle">customers disclosed to the other bank</text>`;
  if (alone != null) g += `<line x1="${L}" x2="${W - R}" y1="${y(100 * alone)}" y2="${y(100 * alone)}" stroke="var(--muted)" stroke-dasharray="4 4"/>`;
  if (loose) {
    g += `<polyline points="${path(loose)}" fill="none" stroke="var(--red)" stroke-width="2" stroke-dasharray="5 4"/>`;
    loose.forEach((r) => { g += `<circle cx="${x(r.pct_customers_disclosed)}" cy="${y(100 * r.ring_detection_rate)}" r="3.5" fill="var(--red)"/>
      ${r.false_positives_added ? `<text x="${x(r.pct_customers_disclosed)}" y="${y(100 * r.ring_detection_rate) - 9}" font-size="11" fill="var(--red)" text-anchor="middle">+${r.false_positives_added.toLocaleString("en-IN")}</text>` : ""}`; });
  }
  g += `<polyline points="${path(curve)}" fill="none" stroke="var(--blue)" stroke-width="2.5"/>`;
  curve.forEach((r, i) => { g += `<circle cx="${x(r.pct_customers_disclosed)}" cy="${y(100 * r.ring_detection_rate)}" r="${i === 0 ? 7 : 4}" fill="${i === 0 ? "#fff" : "var(--blue)"}" stroke="var(--blue)" stroke-width="2.5"/>`; });
  const op = curve[0];
  g += `<text x="${x(op.pct_customers_disclosed) + 12}" y="${y(100 * op.ring_detection_rate) + 22}" font-size="12" fill="var(--ink)" font-weight="600">we ship this: ${op.pct_customers_disclosed.toFixed(1)}% disclosed, ${pct(op.ring_detection_rate)} caught</text>`;
  svg.innerHTML = g;
}

/* ---------------- cases ---------------- */
const STEPS = [["flagged", "Flagged"], ["hold_requested", "Hold requested"], ["held", "Held"], ["challenged", "Customer challenged"], ["reversed", "Reversed or upheld"]];
let lastRescore = null;
async function renderCase(msg) {
  const dash = await api("/dashboard");
  $("#c-rev").textContent = dash.reversals_per_100_flags.toFixed(0);
  $("#c-rev-sub").textContent = `${dash.reversals} reversed of ${dash.flags} holds; ${dash.analyst_minutes_per_case.toFixed(0)} analyst minutes per case`;
  const notices = await api("/notices");
  $("#c-notices").innerHTML = notices.length
    ? `<tr><th>Case</th><th>From</th><th>To</th><th>Account token</th></tr>` + notices.map((n) => `<tr><td>${esc(n.case_id)}</td><td>Bank ${esc(n.from_bank)}</td><td>Bank ${esc(n.to_bank)}</td><td>${short(n.token)}</td></tr>`).join("")
    : `<tr><td class="empty">No reversals sent yet</td></tr>`;
  try {
    const cross = await api("/results/crossbank");
    const off = cross.find((r) => r.row === "joined_passports_off"), on = cross.find((r) => r.row === "joined_passports_on");
    $("#c-cost").innerHTML = `<tr><th>Rule</th><th class="n">Honest accounts frozen by the join</th></tr>
      <tr><td>Strict rule, passports off</td><td class="n">${off.false_positives_added}</td></tr>
      <tr><td>Strict rule, passports on</td><td class="n">${on.false_positives_added}</td></tr>
      <tr><td>Loose rule (every trace counts), 10.4% disclosed</td><td class="n miss">1,230</td></tr>`;
  } catch { /* results not written */ }
  if (!state.caseId) return;
  const c = await api(`/case/${state.caseId}`);
  $("#c-title").textContent = `Case ${c.case_id}: account ${short(c.token)}`;
  $("#c-state").textContent = `Bank ${c.bank}, ${c.band}`;
  const idx = c.state === "upheld" ? 4 : STEPS.findIndex(([k]) => k === c.state);
  $("#c-body").innerHTML = `
    <ol class="steps">${STEPS.map(([k, l], i) => `<li class="${i < idx ? "done" : i === idx ? "now" : ""}">${i === 4 && c.state === "upheld" ? "Upheld" : l}</li>`).join("")}</ol>
    <p style="margin:0 0 12px;color:var(--ink-2)">Requested by <b>${esc(c.requested_by)}</b>${c.approved_by ? `, approved by <b>${esc(c.approved_by)}</b>` : ""}. Reasons: ${c.reason_codes.map((r) => CODE_TEXT[r] || r).join(", ")}.</p>
    <div class="actions">
      <label for="c-user" style="font-size:13px;color:var(--muted)">Acting as</label>
      <input id="c-user" value="${c.state === "hold_requested" ? "analyst1" : "analyst2"}">
      <button class="btn dark" data-act="approve" ${c.state !== "hold_requested" ? "disabled" : ""}>Approve hold</button>
      <button class="btn" data-act="challenge" ${c.state !== "held" ? "disabled" : ""}>Customer challenges</button>
      <button class="btn primary" data-act="reverse" ${c.state !== "challenged" ? "disabled" : ""}>Reverse hold</button>
      <button class="btn" data-act="uphold" ${c.state !== "challenged" ? "disabled" : ""}>Uphold hold</button>
    </div>
    <div class="toast ${msg ? `on ${msg.kind}` : ""}">${msg ? esc(msg.text) : ""}</div>
    ${lastRescore && lastRescore.ring_id ? `<p class="callout" style="margin-top:12px">Ring ${esc(lastRescore.ring_id)} rescored without the account: average score ${(+lastRescore.mean_p_before).toFixed(3)} to ${(+lastRescore.mean_p_without).toFixed(3)}, ${lastRescore.size_without} accounts left. The other bank has been told.</p>` : ""}`;
  $$("[data-act]").forEach((b) => b.addEventListener("click", () => act(b.dataset.act)));
}

async function act(what) {
  const user = $("#c-user").value;
  try {
    if (what === "approve") await post(`/case/${state.caseId}/approve`, { user });
    if (what === "challenge") await post(`/case/${state.caseId}/challenge`, { note: "Customer says these are payments for her restaurant" });
    if (what === "reverse") { const r = await post(`/case/${state.caseId}/reverse`, { user, reason: "Restaurant takings, not mule money" }); lastRescore = r.ring_rescored || null; }
    if (what === "uphold") await post(`/case/${state.caseId}/uphold`, { user });
    const done = { approve: "Hold approved", challenge: "Challenge recorded", reverse: "Hold reversed; notice sent to the other bank", uphold: "Hold upheld" }[what];
    renderCase({ kind: "good", text: done });
  } catch (e) {
    renderCase({ kind: "err", text: e.status === 409 && what === "approve" ? `Refused: ${e.message}. A second analyst must approve.` : `Refused: ${e.message}` });
  }
}

/* ---------------- start ---------------- */
loadQueue("A");
loadLookalike();
