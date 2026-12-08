(() => {
  const SYMBOLS = ["USD", "EUR", "JPY", "CHF", "AUD", "CAD", "INR"];
  const PERIODS = [["3M", 92], ["6M", 183], ["1Y", 365], ["3Y", 1095]];
  const state = { symbols: ["USD", "EUR", "JPY"], days: 365, focus: "USD", data: null };
  let rateChart, volChart;

  const $ = (id) => document.getElementById(id);
  const pct = (v, d = 2) => (v == null ? "n/a" : `${(v * 100).toFixed(d)}%`);
  const signed = (v) => (v == null ? "n/a" : `${v >= 0 ? "+" : ""}${(v * 100).toFixed(2)}%`);
  const rate = (sym, v) => v.toFixed(sym === "JPY" || sym === "INR" ? 2 : 4);
  const gbp = (v) => "£" + Math.round(v).toLocaleString("en-GB");

  function chips(container, items, isOn, onClick) {
    container.innerHTML = "";
    items.forEach(([label, value]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.textContent = label;
      b.setAttribute("aria-pressed", String(isOn(value)));
      b.addEventListener("click", () => onClick(value));
      container.appendChild(b);
    });
  }

  function renderControls() {
    chips($("symbols"), SYMBOLS.map((s) => [s, s]), (v) => state.symbols.includes(v), (v) => {
      const on = state.symbols.includes(v);
      if (on && state.symbols.length === 1) return; // keep at least one
      state.symbols = on ? state.symbols.filter((s) => s !== v) : [...state.symbols, v];
      load();
    });
    chips($("periods"), PERIODS.map(([l, d]) => [l, d]), (v) => state.days === v, (v) => { state.days = v; load(); });
    $("csv").href = `/api/analytics?format=csv&days=${state.days}&symbols=${state.symbols.join(",")}`;
  }

  function showError(msg) {
    const el = $("error");
    el.textContent = msg;
    el.hidden = !msg;
  }

  async function load() {
    renderControls();
    $("badge").textContent = "Loading…";
    $("badge").className = "badge";
    try {
      const res = await fetch(`/api/analytics?days=${state.days}&symbols=${state.symbols.join(",")}`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Request failed");
      state.data = body;
      if (!body.pairs[state.focus]) state.focus = state.symbols[0];
      showError("");
      $("content").hidden = false;
      render();
    } catch (e) {
      showError(`Could not load data: ${e.message}`);
    }
  }

  function render() {
    const d = state.data;
    const b = $("badge");
    b.className = `badge ${d.source}`;
    b.textContent = d.source === "live" ? `Live data · latest ${d.as_of}` : `Saved snapshot · ${d.as_of} (live feed unavailable)`;

    // cards
    $("cards").innerHTML = Object.entries(d.pairs).map(([s, p]) => {
      const m = p.metrics, up = m.change_1d >= 0;
      return `<div class="card"><div class="pair">GBP/${s}</div><div class="value">${rate(s, m.latest)}</div>
        <div class="delta ${up ? "up" : "down"}">${signed(m.change_1d)} today · ${signed(m.change_30d)} 30d</div></div>`;
    }).join("");

    // focus selector
    const sel = $("pairSelect");
    sel.innerHTML = state.symbols.map((s) => `<option ${s === state.focus ? "selected" : ""}>${s}</option>`).join("");
    sel.onchange = () => { state.focus = sel.value; drawCharts(); };

    drawCharts();
    drawRiskTable();
    drawExposure();
    drawCorrelation();
    $("exposure").oninput = drawExposure;
  }

  function drawCharts() {
    const d = state.data, p = d.pairs[state.focus], s = state.focus;
    const colours = { rate: "#5ab0ff", ma20: "#ffb454", ma50: "#4cc38a" };
    const opts = (yTitle) => ({
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: "#9aa7c2" } } },
      scales: {
        x: { ticks: { color: "#9aa7c2", maxTicksLimit: 8 }, grid: { color: "#2a3550" } },
        y: { ticks: { color: "#9aa7c2" }, grid: { color: "#2a3550" }, title: { display: true, text: yTitle, color: "#9aa7c2" } },
      },
    });
    const line = (label, data, color, w = 1.6) => ({ label, data, borderColor: color, borderWidth: w, pointRadius: 0, tension: 0.15 });

    if (rateChart) rateChart.destroy();
    rateChart = new Chart($("rateChart"), {
      type: "line",
      data: { labels: d.dates, datasets: [line(`GBP/${s}`, p.rates, colours.rate, 2), line("20-day average", p.ma20, colours.ma20, 1.2), line("50-day average", p.ma50, colours.ma50, 1.2)] },
      options: opts(`${s} per £1`),
    });

    if (volChart) volChart.destroy();
    volChart = new Chart($("volChart"), {
      type: "line",
      data: { labels: d.dates, datasets: [line("30-day volatility", p.rolling_vol_30d.map((v) => (v == null ? null : v * 100)), "#ff8fa3", 1.8)] },
      options: opts("% per year"),
    });
  }

  function drawRiskTable() {
    const rows = [
      ["Latest rate", (m, s) => rate(s, m.latest)],
      ["Change over period", (m) => signed(m.change_period)],
      ["Volatility, last 30 days", (m) => pct(m.vol_30d)],
      ["Volatility, whole period", (m) => pct(m.vol_period)],
      ["Max drawdown", (m) => pct(m.max_drawdown)],
      ["1-day VaR 95%", (m) => pct(m.var95_1d)],
      ["1-day VaR 99%", (m) => pct(m.var99_1d)],
      ["1-day VaR 95% (normal model)", (m) => pct(m.var95_parametric)],
      ["Latest move vs normal (z-score)", (m) => (m.zscore_latest == null ? "n/a" : m.zscore_latest.toFixed(2))],
    ];
    const syms = Object.keys(state.data.pairs);
    $("riskTable").innerHTML = `<thead><tr><th>Measure</th>${syms.map((s) => `<th>GBP/${s}</th>`).join("")}</tr></thead><tbody>` +
      rows.map(([label, f]) => `<tr><td>${label}</td>${syms.map((s) => `<td>${f(state.data.pairs[s].metrics, s)}</td>`).join("")}</tr>`).join("") + "</tbody>";
  }

  function drawExposure() {
    const amount = Math.max(0, Number($("exposure").value) || 0);
    const syms = Object.keys(state.data.pairs);
    $("exposureTable").innerHTML = `<thead><tr><th>Currency</th><th>1-day loss, 95% VaR</th><th>1-day loss, 99% VaR</th></tr></thead><tbody>` +
      syms.map((s) => {
        const m = state.data.pairs[s].metrics;
        return `<tr><td>${s}</td><td>${m.var95_1d == null ? "n/a" : gbp(amount * m.var95_1d)}</td><td>${m.var99_1d == null ? "n/a" : gbp(amount * m.var99_1d)}</td></tr>`;
      }).join("") + "</tbody>";
  }

  function drawCorrelation() {
    const c = state.data.correlation, syms = Object.keys(c);
    $("corrPanel").hidden = syms.length < 2;
    const el = $("corr");
    el.style.gridTemplateColumns = `repeat(${syms.length + 1}, minmax(64px, 1fr))`;
    let html = `<div class="hd"></div>` + syms.map((s) => `<div class="hd">${s}</div>`).join("");
    syms.forEach((a) => {
      html += `<div class="hd">${a}</div>`;
      syms.forEach((b) => {
        const v = c[a][b];
        const alpha = v == null ? 0 : Math.min(1, Math.abs(v));
        const colour = v >= 0 ? `90,176,255` : `255,107,107`;
        html += `<div style="background:rgba(${colour},${(alpha * 0.8).toFixed(2)})">${v == null ? "n/a" : v.toFixed(2)}</div>`;
      });
    });
    el.innerHTML = html;
  }

  load();
})();
