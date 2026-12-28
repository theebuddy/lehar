// Lehar's screen. No libraries. Every value is escaped by h`` before it reaches the page.
const main = document.querySelector("#main"), say = document.querySelector("#say");
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
const esc = v => v instanceof Safe ? v.s : Array.isArray(v) ? v.map(esc).join("") : v === null || v === undefined || v === false ? "" :
  String(v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const h = (parts, ...values) => new Safe(parts.reduce((out, p, i) => out + esc(values[i - 1]) + p));
const rupees = v => (v < 0 ? "−₹" : "₹") + Math.abs(Math.round(v)).toLocaleString("en-IN");
const short = v => { const a = Math.abs(v), s = v < 0 ? "−₹" : "₹"; return a >= 1e5 ? s + +(a / 1e5).toFixed(1) + " lakh" : a >= 1000 ? s + Math.round(a / 1000) + ",000" : s + Math.round(a); };
const crore = v => "₹" + (v / 1e7).toFixed(2) + " crore";

async function call(path, body) {
  let answer;
  try { answer = await fetch("/api" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Error("Lehar isn't running. Start it again, then reload this page."); }
  if (answer.ok) return answer.json();
  const problem = await answer.json().catch(() => ({}));
  throw new Error(typeof problem.detail === "string" ? problem.detail : "That value can't be used.");
}

/* ---------- applicants ---------- */
const GROUPS = [["check", "Check these first", "Money going in circles, or GST sales that don't match"], ["full", "Can lend the full amount", ""], ["smaller", "Can lend a smaller amount", ""], ["decline", "Can't lend safely", ""]];
const curve = pts => pts.reduce((d, [x, y], i) => { if (!i) return `M${x} ${y}`; const [a, b] = pts[i - 1], m = (a + x) / 2; return `${d}C${m} ${b} ${m} ${y} ${x} ${y}`; }, "");

function ripple(sales) {
  const pts = sales.map((s, i) => [i * 300 / 11, 56 - Math.min(s, 2.4) * 22]);
  return h`<svg viewBox="0 0 300 56" preserveAspectRatio="none" aria-hidden="true"><path d="${curve(pts)}L300 56L0 56Z" fill="#1b7ea6" fill-opacity=".82"/></svg>`;
}
const card = a => h`<li><a href="#/applicant/${a.id}"><span class="words"><strong>${a.name}</strong><span class="r">${short(a.asked)}</span><small>${a.trade}</small>
  <small class="r">${a.decision ? (a.decision.decision === "lend" ? "Lent " + short(a.decision.loan) : "Declined") : a.status === "smaller" ? "Up to " + short(a.offer) : a.status === "full" ? (a.shaped ? "Seasonal plan" : "Equal plan") : ""}</small></span>${ripple(a.sales)}</a></li>`;

async function applicants() {
  const list = await call("/applicants"), open = list.filter(a => !a.decision), done = list.filter(a => a.decision);
  main.innerHTML = h`<div class="page"><h1>${open.length ? `${open.length} businesses are waiting for an answer` : "Every business has an answer"}</h1>
    <p>Each wave shows 12 months of sales. A tall wave means one busy season has to carry the rest of the year.</p>
    ${GROUPS.map(([k, title, note]) => { const some = open.filter(a => a.status === k); return some.length > 0 && h`<section class="group"><h2>${title}<span>${note || some.length}</span></h2><ul class="people">${some.map(card)}</ul></section>`; })}
    ${done.length > 0 && h`<section class="group"><h2>Decided<span>${done.length}</span></h2><ul class="people">${done.map(card)}</ul></section>`}</div>`;
}

/* ---------- the river ---------- */
const TOP = 26, H = 250, BAR = 70, LEFT = 8, RIGHT = 8;
let W = 1100;   // drawn narrower on a phone, so the words stay readable
function river(a, t, late, real) {
  W = main.clientWidth < 640 ? 430 : 1100;
  const n = 12, step = (W - LEFT - RIGHT) / n, x = i => LEFT + step * (i + .5);
  const levels = [...t.path, ...t.without, ...(late ? t.late : []), ...(real ? real.cash : []), 0];
  const hi = Math.max(...levels) * 1.08, lo = Math.min(...levels, -hi * .06) * 1.08, y = v => TOP + (hi - v) / (hi - lo) * H, zero = y(0);
  const line = v => curve([[0, y(v[0])], ...v.map((c, i) => [x(i), y(c)]), [W, y(v[11])]]);
  const most = Math.max(...t.plan, 1), base = TOP + H + 44, low = t.path.indexOf(Math.min(...t.path));
  const flip = x(low) > W * .72, high = y(t.path[low]), clear = Math.min(high, y(t.without[low]), ...(late ? [y(t.late[low])] : []), ...(real ? [y(real.cash[low])] : [])), wide = Math.min(34, step * .55);
  return h`<svg viewBox="0 0 ${W} ${base + BAR + 30}" role="img" aria-label="Forecast cash after each instalment. Lowest in ${t.lowest_month}: ${rupees(t.lowest)}.">
    <defs><clipPath id="wet"><rect x="0" y="0" width="${W}" height="${zero}"/></clipPath><clipPath id="dry"><rect x="0" y="${zero}" width="${W}" height="${TOP + H - zero + 4}"/></clipPath></defs>
    <path class="wave" d="${line(t.path)}L${W} ${zero}L0 ${zero}Z" fill="#1b7ea6" fill-opacity=".85" clip-path="url(#wet)"/>
    <path class="wave" d="${line(t.path)}L${W} ${zero}L0 ${zero}Z" fill="#a3262a" fill-opacity=".8" clip-path="url(#dry)"/>
    <path class="wave" d="${line(t.without)}" fill="none" stroke="#4b616b" stroke-width="2" stroke-dasharray="3 6" stroke-linecap="round"/>
    ${late && h`<path d="${line(t.late)}" fill="none" stroke="#a3262a" stroke-width="2.5" stroke-dasharray="11 6"/>`}
    ${real && h`<path d="${line(real.cash)}" fill="none" stroke="#0d3b4f" stroke-width="3.5"/>`}
    <line x1="0" x2="${W}" y1="${zero}" y2="${zero}" stroke="#14262e" stroke-width="1.5"/>
    <text x="${W}" y="${t.path[11] < 0 ? zero - 8 : zero + 18}" text-anchor="end">Empty account</text>
    <circle cx="${x(low)}" cy="${high}" r="6" fill="${t.lowest < 0 ? "#a3262a" : "#0d3b4f"}" stroke="#fff" stroke-width="2"/>
    <text class="strong" paint-order="stroke" stroke="#fff" stroke-width="4" x="${x(low) + (flip ? -12 : 12)}" y="${t.lowest < 0 ? high + 20 : Math.max(clear - 14, 16)}" text-anchor="${flip ? "end" : "start"}">Lowest: ${short(t.lowest)}</text>
    <text x="0" y="${base - 12}">Instalment each month</text>
    ${t.plan.map((p, i) => h`<rect x="${x(i) - wide / 2}" y="${base + BAR - p / most * BAR}" width="${wide}" height="${Math.max(p / most * BAR, 1)}" rx="3" fill="#c26a12"/><text x="${x(i)}" y="${base + BAR + 22}" text-anchor="middle">${a.months[i]}</text>`)}
    <line class="cross" y1="${TOP}" y2="${base + BAR}" stroke="#14262e" stroke-width="1" visibility="hidden"/>
    ${t.plan.map((_, i) => h`<rect class="hit" data-i="${i}" x="${LEFT + step * i}" y="0" width="${step}" height="${base + BAR + 28}" fill="transparent"/>`)}</svg><div class="tip" hidden></div>`;
}

function hover(place, a, t, late, real) {
  const tip = place.querySelector(".tip"), cross = place.querySelector(".cross");
  place.querySelectorAll(".hit").forEach(r => {
    r.addEventListener("pointerenter", () => {
      const i = +r.dataset.i, box = place.getBoundingClientRect(), k = box.width / W, x = (LEFT + (W - LEFT - RIGHT) / 12 * (i + .5));
      cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
      tip.innerHTML = h`<b>${a.months[i]}</b>Cash after paying: ${rupees(t.path[i])}<br>Instalment: ${rupees(t.plan[i])}<br>Cash with no loan: ${rupees(t.without[i])}${late && h`<br>If the season is late: ${rupees(t.late[i])}`}${real && h`<br>What happened: ${rupees(real.cash[i])}`}`;
      tip.hidden = false;
      tip.style.left = Math.max(0, Math.min(x * k + 12, box.width - tip.offsetWidth)) + "px";
    });
  });
  place.addEventListener("pointerleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
}

/* ---------- one applicant ---------- */
const reason = r => h`<li><h3>${r.title}</h3><p>${r.text}</p>${r.proof && h`<button type="button" class="link" data-proof="${r.measure}">Show the bank entries</button>`}</li>`;

function headline(a) {
  if (a.decision) return a.decision.decision === "lend" ? `You lent ${rupees(a.decision.loan)}` : "You declined this loan";
  return { check: "Check this one yourself before deciding", decline: `We can't lend safely: ${a.first.lowest < 0 ? "the money would run out" : "the risk is too high"}`,
    full: `We can lend the full ${rupees(a.offer)}`, smaller: `We can lend ${rupees(a.offer)}, not the full amount` }[a.status];
}

async function applicant(id) {
  const a = await call("/applicants/" + id);
  let t = a.first, late = false, real = null, turn = 0;
  if (a.decision?.decision === "lend") t = await call(`/applicants/${id}/try?loan=${a.decision.loan}&shaped=${a.decision.shaped}`);
  document.title = a.name + " | Lehar";
  const max = Math.floor(a.asked / 5000) * 5000;
  main.innerHTML = h`<div class="head"><a class="back" href="#/">All applicants</a><h1>${a.name}: ${headline(a)}</h1>
      <p>${a.trade}, ${a.years} years old. Asked for ${rupees(a.asked)} for 12 months. ${a.season ? "Its sales rise and fall with the season, in both years we can see." : "Its sales show no real season."}</p></div>
    <div class="river"><div class="in"><div class="keys"></div><div class="chart"></div>
      ${!a.decision && h`<div class="controls"><div class="amount"><label for="loan">Loan amount</label><output for="loan"></output><input type="range" id="loan" min="10000" max="${max}" step="5000" value="${t.loan}"></div>
        <fieldset><legend class="sr">Instalments</legend><div class="choices"><label><input type="radio" name="plan" value="equal" ${!t.shaped && new Safe("checked")}>Equal instalments</label>
          <label><input type="radio" name="plan" value="shaped" ${t.shaped && new Safe("checked")} ${!a.season && new Safe("disabled")}>Seasonal instalments</label>
          <label><input type="checkbox" id="late">Season 2 months late</label></div></fieldset></div>`}
      <div class="facts" aria-live="polite"></div>
      <details><summary>Show the numbers as a table</summary><div class="scroll numbers" tabindex="0" role="region" aria-label="Monthly numbers"></div></details></div></div>
    <div class="below"><div>
      ${a.check.length > 0 && h`<section class="alarm"><h2>Look into this first</h2>${a.check.map(c => h`<p>${c}</p>`)}${a.reasons.all.some(r => r.measure === "circular" && r.push > 0) && h`<button type="button" class="link" data-proof="circular">Show the bank entries</button>`}</section>`}
      <section class="why"><div><h2>What raises the risk</h2><ul>${a.reasons.against.length ? a.reasons.against.map(reason) : h`<li>Nothing stands out.</li>`}</ul></div><div><h2>What lowers it</h2><ul>${a.reasons.helping.length ? a.reasons.helping.map(reason) : h`<li>Nothing stands out.</li>`}</ul></div></section>
      <section class="proof" hidden></section>
      ${a.changes.length > 0 && h`<section class="ideas"><h2>What would let us lend more</h2><ul>${a.changes.map(c => h`<li><span>${c.text}</span><strong>up to ${rupees(c.loan)}</strong></li>`)}</ul></section>`}
      <details><summary>All 11 measures</summary><div class="scroll" tabindex="0" role="region" aria-label="All measures"><table><tr><th>Measure</th><th>This business</th><th>Effect on risk</th></tr>${a.reasons.all.map(r => h`<tr><td>${r.title}</td><td>${r.text}</td><td>${r.push > .08 ? "Raises" : r.push < -.08 ? "Lowers" : "Little"}</td></tr>`)}</table></div></details>
      ${a.history.length > 0 && h`<details><summary>What happened to this application</summary><ul>${a.history.map(l => h`<li>${new Date(l.at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}: ${l.what}</li>`)}</ul></details>`}
    </div><div>${a.decision ? h`<section><h2>Play the next year</h2><p class="next">A real lender can't do this. Here you can see how it would have gone${a.decision.decision === "decline" ? ` if you had lent the full ${rupees(max)}` : ""}.</p>
        <p class="buttons" style="margin-top:.7rem"><button type="button" data-late="0">A normal year</button><button type="button" data-late="2">Season 2 months late</button></p></section>
        <section><h2>Letter to the owner</h2><p class="quiet" style="margin:.2rem 0 .6rem">Not sent. Read it before you use it.</p><div class="letter">${a.letter}</div></section>` :
      h`<form class="decide" novalidate><h2>Your decision</h2><p class="terms"></p><label>Note<textarea name="note" rows="2" maxlength="500"></textarea></label>
        <p class="buttons"><button name="to" value="lend"></button><button name="to" value="decline">Decline</button></p><p class="error" role="alert"></p></form>`}</div></div>`;

  const chart = main.querySelector(".chart");
  const draw = () => {
    chart.innerHTML = river(a, t, late, real); hover(chart, a, t, late, real);
    main.querySelector(".keys").innerHTML = h`<span><i style="background:#1b7ea6"></i>Cash left after each instalment, by forecast</span><span><i class="line dash" style="border-color:#4b616b"></i>With no loan</span>
      ${late && h`<span><i class="line dash" style="border-color:#a3262a"></i>If the season comes 2 months late</span>`}${real && h`<span><i class="line" style="border-color:#0d3b4f"></i>What really happened</span>`}`;
    main.querySelector(".facts").innerHTML = h`<p><span class="stamp ${!t.fits && "bad"}">${t.fits ? "Inside our limits." : "Outside our limits."}</span> ${t.why.length ? t.why.join(" ") : `Cash never falls below ${rupees(t.lowest)}, in ${t.lowest_month}.`}</p>
      <p>About <b>${Math.max(1, Math.round(t.risk * 100))} in 100</b> loans like this default. Our limit is ${Math.round(a.cutoff * 100)}.</p>
      <p>${late ? h`If the season is late, cash reaches <b class="${t.late_lowest < 0 && "bad"}">${rupees(t.late_lowest)}</b> in ${t.late_month}.` : h`Total to repay: <b>${rupees(t.total)}</b>.`}</p>`;
    main.querySelector(".numbers").innerHTML = h`<table><tr><th>Month</th><th class="num">Instalment</th><th class="num">Cash after paying</th><th class="num">With no loan</th>${late && h`<th class="num">Season late</th>`}${real && h`<th class="num">What happened</th>`}</tr>
      ${t.plan.map((p, i) => h`<tr><td>${a.months[i]}</td><td class="num">${rupees(p)}</td><td class="num">${rupees(t.path[i])}</td><td class="num">${rupees(t.without[i])}</td>${late && h`<td class="num">${rupees(t.late[i])}</td>`}${real && h`<td class="num">${rupees(real.cash[i])}</td>`}</tr>`)}</table>`;
    if (a.decision) return;
    main.querySelector("output").textContent = rupees(t.loan);
    main.querySelector("#loan").setAttribute("aria-valuetext", rupees(t.loan));
    main.querySelector(".terms").textContent = `${rupees(t.loan)} on ${t.shaped ? "seasonal" : "equal"} instalments. ${t.fits && a.status !== "check" ? "" : "Lending this needs a note."}`;
    const lend = main.querySelector('.decide [value="lend"]');
    lend.textContent = "Lend " + rupees(t.loan);
    lend.className = t.fits && a.status !== "check" ? "main" : "";
  };
  draw();

  const change = async () => {
    const mine = ++turn, fresh = await call(`/applicants/${id}/try?loan=${main.querySelector("#loan").value}&shaped=${main.querySelector('[name="plan"]:checked').value === "shaped"}`);
    if (mine === turn && main.contains(chart)) { t = fresh; draw(); }
  };
  main.querySelector("#loan")?.addEventListener("input", change);
  main.querySelectorAll('[name="plan"]').forEach(r => r.addEventListener("change", change));
  main.querySelector("#late")?.addEventListener("change", e => { late = e.target.checked; draw(); });
  main.querySelector(".decide")?.addEventListener("submit", async e => {
    e.preventDefault();
    const form = e.target, to = e.submitter?.value ?? "decline", error = form.querySelector(".error");
    error.textContent = "";
    try {
      await call(`/applicants/${id}/decision`, { decision: to, loan: to === "lend" ? t.loan : 0, shaped: to === "lend" && t.shaped, note: form.note.value });
      say.textContent = to === "lend" ? "Loan recorded" : "Declined";
      await applicant(id);
      scrollTo(0, 0); main.focus({ preventScroll: true });
    } catch (problem) { error.textContent = problem.message; }
  });
  main.querySelectorAll("[data-proof]").forEach(b => b.addEventListener("click", async () => {
    const rows = await call(`/applicants/${id}/proof/${b.dataset.proof}`), place = main.querySelector(".proof");
    place.hidden = false;
    place.innerHTML = h`<h2 tabindex="-1">Bank entries</h2><div class="scroll" tabindex="0" role="region" aria-label="Bank entries"><table><tr><th>Date</th><th>Entry</th><th class="num">Amount</th></tr>${rows.map(r => h`<tr><td style="white-space:nowrap">${r.when}</td><td>${r.text}</td><td class="num">${rupees(r.amount)}</td></tr>`)}</table></div>`;
    place.querySelector("h2").focus();
  }));
  main.querySelectorAll("[data-late]").forEach(b => b.addEventListener("click", async () => {
    real = await call(`/applicants/${id}/next-year?late=${b.dataset.late}`);
    if (!real.lent) t = await call(`/applicants/${id}/try?loan=${real.loan}&shaped=false`);
    draw();
    main.querySelector(".next").textContent = real.default ? `The loan failed. Instalments were missed in ${real.missed.join(", ")}.` : real.missed.length ? `It was repaid, but late in ${real.missed.join(", ")}.` : "Every instalment was paid on time.";
    chart.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
}

/* ---------- other pages ---------- */
async function log() {
  const rows = await call("/log");
  main.innerHTML = h`<div class="page"><h1>Log</h1><p>Every decision, newest first. The app can add to this list but can't change or delete a line.</p>
    ${rows.length ? h`<div class="scroll" tabindex="0" role="region" aria-label="Log"><table><tr><th>When</th><th>Business</th><th>What</th></tr>${rows.map(r => h`<tr><td style="white-space:nowrap">${new Date(r.at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</td><td><a href="#/applicant/${r.applicant}">${r.name}</a></td><td>${r.what}</td></tr>`)}</table></div>` : h`<p>No decisions yet. <a href="#/">Open the applicants</a></p>`}
    <details><summary>Start the practice again</summary><p>This clears every decision and this log.</p><p><button type="button" id="restart">Clear everything and start again</button></p></details></div>`;
  document.querySelector("#restart").addEventListener("click", async () => { await call("/restart", {}); location.hash = "#/"; });
}

function lateChart(points) {
  const w = 560, hgt = 300, x = i => 46 + i * 130, y = v => 250 - v * 5.6, line = k => points.map((p, i) => `${i ? "L" : "M"}${x(i)} ${y(p[k])}`).join("");
  return h`<svg viewBox="0 0 ${w} ${hgt}" role="img" aria-label="Defaults by how late the season is. The table on this page has the same numbers." style="width:100%;height:auto;overflow:visible">
    ${[0, 10, 20, 30, 40].map(v => h`<line x1="40" x2="${w - 90}" y1="${y(v)}" y2="${y(v)}" stroke="#dde6e9"/><text x="32" y="${y(v) + 5}" text-anchor="end">${v}%</text>`)}
    ${[["equal_pct", "#c26a12", "Equal"], ["shaped_pct", "#1b7ea6", "Seasonal"]].map(([k, c, name]) => h`<path d="${line(k)}" fill="none" stroke="${c}" stroke-width="2.5"/>${points.map((p, i) => h`<circle cx="${x(i)}" cy="${y(p[k])}" r="5.5" fill="${c}" stroke="#fff" stroke-width="2"><title>${name}, ${p.name}: ${p[k]}%</title></circle>`)}<text class="strong" x="${x(3) + 14}" y="${y(points[3][k]) + 5}">${name}</text>`)}
    ${points.map((p, i) => h`<text x="${x(i)}" y="276" text-anchor="middle">${p.name}</text>`)}</svg>`;
}

async function results() {
  const { main: r, repeats } = await call("/results"), names = Object.keys(r.test);
  const span = f => { const v = repeats.map(f); return `${Math.min(...v).toFixed(1)} to ${Math.max(...v).toFixed(1)}%`; };
  const table = when => h`<div class="scroll" tabindex="0" role="region" aria-label="${{ test: "A normal year", bad_year: "A bad year", late_year: "A year when seasons come late" }[when]}"><table><tr><th>Method</th><th class="num">Loans made</th><th class="num">Money lent</th><th class="num">Defaults</th><th class="num">Defaults, 5 other economies</th><th class="num">Profit</th></tr>
    ${names.map(n => { const label = n === "Model, seasonal plans too" ? "Model, seasonal plans too (what Lehar uses)" : n, e = r[when][n].everyone; return h`<tr class="${n === "Model, seasonal plans too" && "pick"}"><td>${label}</td><td class="num">${e.loans.toLocaleString("en-IN")}</td><td class="num">₹${(e.lent / 1e7).toFixed(1)} crore</td><td class="num">${e.default_pct.toFixed(1)}%</td><td class="num">${span(x => x[when][n].everyone.default_pct)}</td><td class="num">${crore(e.profit)}</td></tr>`; })}</table></div>`;
  const same = r.same_loan.normal.all, points = [{ name: "On time", ...same }, ...Object.entries(r.late_season).map(([name, v]) => ({ name: name.replace(" months", "").replace(" month", "") .replace("late", "month" + (name[0] === "1" ? "" : "s")), ...v }))];
  main.innerHTML = h`<div class="page"><h1>How well it works</h1>
    <p>Tested on ${r.sizes[2].toLocaleString("en-IN")} made-up businesses the model had never seen. Every method was tuned on a different set, with the same care. Real businesses would be messier.</p>
    <h2>A normal year</h2>${table("test")}
    <h2>A bad year, when everyone sells 12% less</h2>${table("bad_year")}
    <h2>A year when every season comes 2 months late</h2>${table("late_year")}
    <p><strong>Here seasonal plans do slightly worse than equal instalments.</strong> Lehar offers one only if the plan would survive a late season by forecast. The last row shows what happens without that check.</p>
    <h2>When seasonal instalments help, and when they hurt</h2>
    <div class="half"><div class="panel chart">${lateChart(points)}</div><div><p>Here the same ${same.loans.toLocaleString("en-IN")} businesses get the same loan twice, with the same luck. Only the instalments differ.</p>
      <p style="margin-top:.7rem">With a season that comes on time, defaults fall from ${same.equal_pct}% to ${same.shaped_pct}%. That helped ${same.helped} businesses and hurt ${same.hurt}.</p>
      <p style="margin-top:.7rem"><strong>If the season comes two months late, seasonal instalments do harm,</strong> even after our check. The large payments fall due before the money arrives. A real lender would also need a rule for moving them.</p></div></div>
    <div class="scroll" tabindex="0" role="region" aria-label="Late seasons"><table><tr><th>Season</th><th class="num">Defaults, equal</th><th class="num">Defaults, seasonal</th><th class="num">Helped</th><th class="num">Hurt</th></tr>${points.map(p => h`<tr><td>${p.name === "On time" ? p.name : p.name + " late"}</td><td class="num">${p.equal_pct.toFixed(1)}%</td><td class="num">${p.shaped_pct.toFixed(1)}%</td><td class="num">${p.helped}</td><td class="num">${p.hurt}</td></tr>`)}</table></div>
    <h2>What to keep in mind</h2><p>We wrote the economy and the model, so this test is easier than real life. The scorecard ranks risk almost as well as a more complex model (${r.test_quality.Scorecard.auc.toFixed(3)} against ${r.test_quality["Boosted trees"].auc.toFixed(3)}, where 0.5 is guessing and 1 is perfect), so we kept the one that can explain itself.</p>
    <p>We never lend when our forecast shows the account running empty. That costs about ${r.promise_cost_pct}% of the profit, and we think it is worth it.</p></div>`;
}

/* ---------- pages ---------- */
const PAGES = { "": [applicants, "Applicants"], log: [log, "Log"], results: [results, "How well it works"] };
async function show() {
  const [name, id] = location.hash.replace(/^#\//, "").split("/");
  document.querySelectorAll(".top nav a").forEach(a => { a.getAttribute("href") === "#/" + (name === "applicant" ? "" : name) ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); });
  try {
    if (name === "applicant") await applicant(id);
    else { const [draw, title] = PAGES[name] ?? PAGES[""]; document.title = title + " | Lehar"; await draw(); }
  } catch (problem) { main.innerHTML = h`<div class="page"><h1>This page didn't open</h1><p>${problem.message}</p><p><a href="#/">Open the applicants</a></p></div>`; }
  scrollTo(0, 0);
}
addEventListener("hashchange", () => { show(); main.focus({ preventScroll: true }); });
show();
