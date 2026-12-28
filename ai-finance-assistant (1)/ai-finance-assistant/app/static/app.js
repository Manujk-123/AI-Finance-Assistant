const $ = (id) => document.getElementById(id);
const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
const PAGE = 40;
let offset = 0, categories = [], current = null;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail || detail; } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  return r.status === 204 ? null : r.json();
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });

// Everything from the server (merchant names, SMS text) is user data: only ever set via textContent.
function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function say(text, isErr) { const m = $("msg"); m.textContent = text; m.className = "msg" + (isErr ? " err" : ""); }
const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs, text) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

/* ---------- charts (plain SVG, no library) ---------- */
function monthChart(data) {
  const box = $("chart-months"); box.replaceChildren();
  const W = 640, H = 250, L = 46, B = 28, T = 10;
  const max = Math.max(1, ...data.flatMap((d) => [d.income, d.expense]));
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Income and spending per month" });
  for (let i = 0; i <= 4; i++) {
    const y = T + ((H - B - T) * i) / 4;
    s.append(svg("line", { x1: L, x2: W, y1: y, y2: y, stroke: "#e5e7ec" }));
    s.append(svg("text", { x: L - 6, y: y + 4, "text-anchor": "end", "font-size": 10, fill: "#697386" }, inr(max * (1 - i / 4))));
  }
  const slot = (W - L) / data.length, bw = Math.min(18, slot / 2.6);
  data.forEach((d, i) => {
    const x = L + slot * i + slot / 2;
    for (const [key, color, dx] of [["income", "#1f8a63", -bw], ["expense", "#d4543f", 0]]) {
      const h = ((H - B - T) * d[key]) / max;
      const r = svg("rect", { x: x + dx, y: H - B - h, width: bw - 1, height: h, rx: 2, fill: color });
      r.append(svg("title", {}, `${d.month} ${key}: ${inr(d[key])}`));
      s.append(r);
    }
    const label = new Date(d.month + "-01").toLocaleString("en-IN", { month: "short" });
    s.append(svg("text", { x, y: H - 10, "text-anchor": "middle", "font-size": 10, fill: "#697386" }, label));
  });
  box.append(s);
}
function catChart(cats) {
  const box = $("chart-cats"); box.replaceChildren();
  if (!cats.length) { box.append(el("div", "No spending yet", "nodata")); return; }
  const top = Math.max(...cats.map((c) => c.total));
  for (const c of cats.slice(0, 9)) {
    const row = el("div", undefined, "catrow");
    const bar = el("div", undefined, "bar"), fill = el("i");
    fill.style.width = Math.max(2, (c.total / top) * 100) + "%";
    bar.append(fill);
    row.append(el("span", c.category), bar, el("span", `${inr(c.total)}`, "amt"));
    row.title = `${c.count} transactions · ${(c.share * 100).toFixed(1)}% of spending`;
    box.append(row);
  }
}

/* ---------- dashboard ---------- */
async function loadSummary() {
  const [s, f] = await Promise.all([api("/api/summary?months=12"), api("/api/forecast")]);
  $("empty").hidden = s.transactions > 0;
  $("s-expense").textContent = inr(s.expense);
  $("s-income").textContent = inr(s.income);
  $("s-net").textContent = (s.net < 0 ? "-" : "") + inr(Math.abs(s.net));
  $("s-net").className = "v " + (s.net < 0 ? "debit" : "credit");
  monthChart(s.by_month);
  catChart(s.by_category);

  const note = $("f-note"); note.replaceChildren();
  if (!f.available) {
    $("f-month").textContent = "next month"; $("f-value").textContent = "–";
    note.textContent = f.reason || "Needs 3 full months of data";
    return;
  }
  $("f-month").textContent = new Date(f.for_month).toLocaleString("en-IN", { month: "long", year: "numeric" });
  $("f-value").textContent = inr(f.predicted);
  note.append(`Likely ${inr(f.low)} to ${inr(f.high)} `, el("span", f.method, "badge"));
  if (f.backtest) note.title = `Backtest error (lower is better): ARIMA ${inr(f.backtest.arima_mae)} vs 3-month average ${inr(f.backtest.average_mae)}. The better one is used.`;
}

async function loadList(reset) {
  if (reset) { offset = 0; $("rows").replaceChildren(); }
  const p = new URLSearchParams({ limit: PAGE, offset });
  if ($("f-q").value) p.set("q", $("f-q").value);
  if ($("f-type").value) p.set("txn_type", $("f-type").value);
  if ($("f-cat").value) p.set("category", $("f-cat").value);
  const rows = await api("/api/transactions?" + p);
  const tb = $("rows");
  if (reset && !rows.length) { const tr = el("tr"), td = el("td", "No transactions match.", "nodata"); td.colSpan = 6; tr.append(td); tb.append(tr); }
  for (const t of rows) tb.append(rowFor(t));
  offset += rows.length;
  $("btn-more").hidden = rows.length < PAGE;
}
function rowFor(t) {
  const tr = el("tr");
  const sel = el("select"); sel.setAttribute("aria-label", "Category");
  for (const c of categories) { const o = el("option", c); o.value = c; if (c === t.category) o.selected = true; sel.append(o); }
  sel.onchange = async () => {
    try { await api(`/api/transactions/${t.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ category: sel.value }) }); say("Category updated."); if (!cat.querySelector(".tag.edited")) cat.append(el("span", "edited", "tag edited")); cat.querySelectorAll(".low").forEach((x) => x.remove()); loadSummary(); }
    catch (e) { say(e.message, true); }
  };
  const cat = el("td"); cat.append(sel);
  if (t.user_corrected) cat.append(el("span", "edited", "tag"));
  else if (t.confidence !== null && t.confidence < 0.7) cat.append(el("span", "check", "tag low"));
  const del = el("button", "×", "x"); del.title = "Delete"; del.setAttribute("aria-label", "Delete transaction");
  del.onclick = async () => { await api(`/api/transactions/${t.id}`, { method: "DELETE" }); tr.remove(); loadSummary(); };
  const d = new Date(t.occurred_at);
  const merchant = el("td", t.merchant || "—"); merchant.title = t.raw_text;
  tr.append(el("td", d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" })), merchant, cat, el("td", t.method),
    el("td", (t.txn_type === "debit" ? "-" : "+") + inr(t.amount), "num " + t.txn_type), el("td"));
  tr.lastChild.append(del);
  return tr;
}

/* ---------- adding SMS ---------- */
function splitMessages(text) { return text.split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean); }

$("btn-preview").onclick = async () => {
  const text = $("sms").value.trim();
  if (!text) return say("Paste an SMS first.", true);
  const pv = $("preview"); pv.hidden = true; pv.replaceChildren();
  try {
    const r = await post("/api/sms/preview", { text: splitMessages(text)[0] });
    if (!r.is_transaction) return say("Not a transaction: " + r.reason, true);
    current = text;
    const dl = el("dl");
    const add = (k, v) => { dl.append(el("dt", k), el("dd", v)); };
    add("Amount", (r.txn_type === "debit" ? "Spent " : "Received ") + inr(r.amount));
    add("Merchant", r.merchant || "unknown");
    add("Method", r.method);
    add("Date", new Date(r.occurred_at).toLocaleDateString("en-IN") + (r.date_from_sms ? "" : " (today: no date in SMS)"));
    add("Category", r.category + (r.confidence ? ` (${Math.round(r.confidence * 100)}% sure)` : ""));
    const save = el("button", "Save transaction", "primary");
    save.onclick = async () => {
      try {
        await post("/api/sms", { text: splitMessages(text)[0] });
        say("Saved."); pv.hidden = true; $("sms").value = ""; refresh();
      } catch (e) { say(e.message, true); }
    };
    pv.append(dl, save); pv.hidden = false; say("");
  } catch (e) { say(e.message, true); }
};

$("btn-import").onclick = async () => {
  const msgs = splitMessages($("sms").value);
  if (!msgs.length) return say("Paste at least one SMS.", true);
  try {
    const r = await post("/api/sms/bulk", { messages: msgs });
    say(`Imported ${r.saved}, ${r.duplicate} duplicates, ${r.skipped} not transactions.`);
    $("sms").value = ""; $("preview").hidden = true; refresh();
  } catch (e) { say(e.message, true); }
};
document.querySelectorAll("[data-sample]").forEach((b) => (b.onclick = () => { $("sms").value = b.dataset.sample; $("btn-preview").click(); }));

/* ---------- toolbar ---------- */
async function loadDemo() {
  say("Loading demo data…");
  try { const r = await post("/api/demo/seed"); say(`Loaded ${r.saved} demo transactions.`); refresh(); }
  catch (e) { say(e.message, true); }
}
$("btn-demo").onclick = loadDemo; $("empty-demo").onclick = loadDemo;
$("btn-reset").onclick = async () => {
  if (!confirm("Delete ALL transactions? This cannot be undone.")) return;
  await post("/api/demo/reset"); say("All data cleared."); refresh();
};
$("btn-retrain").onclick = async () => {
  say("Retraining…");
  try { const r = await post("/api/model/retrain"); say(`Retrained using ${r.user_corrections_used} of your corrections (holdout accuracy ${(r.holdout_accuracy * 100).toFixed(1)}% on synthetic data).`); }
  catch (e) { say(e.message, true); }
};
$("btn-more").onclick = () => loadList(false);
let timer; for (const id of ["f-q", "f-type", "f-cat"]) $(id).oninput = () => { clearTimeout(timer); timer = setTimeout(() => loadList(true), 250); };

function refresh() { loadSummary().catch((e) => say(e.message, true)); loadList(true).catch((e) => say(e.message, true)); }
(async () => {
  categories = await api("/api/categories");
  for (const c of categories) { const o = el("option", c); o.value = c; $("f-cat").append(o); }
  refresh();
})();
