/* QUANTLAB single-page app. All numbers come from the Python engine via /api. */
const $ = (s, root = document) => root.querySelector(s);
const view = $('#view');

const DEFAULTS = {
  commission_bps: 1, slippage_bps: 5, execution: 'next_open', initial_capital: 100000,
  risk_free_rate: 0, test_fraction: 0.3, seed: 42, days: 1500,
};
const state = {
  datasets: [], dataset: null, start: null, end: null, fullRange: null,
  settings: { ...DEFAULTS, ...JSON.parse(localStorage.getItem('quantlab.settings') || '{}') },
  strategies: null, lab: { key: 'ma_crossover', optimise: true, params: {}, allowShort: false, metric: 'sharpe', tab: 'backtest' },
  run: null, wf: null, route: 'overview', token: 0,
};

/* ------------------------------------------------------------- helpers */
const PCT = new Set(['total_return', 'cagr', 'annualised_volatility', 'max_drawdown', 'var_95', 'cvar_95', 'win_rate', 'exposure',
  'positive_periods_pct', 'avg_trade_return', 'avg_win', 'avg_loss', 'best_period', 'worst_period', 'annualised_mean', 'positive_days_pct',
  'alpha_annualised', 'oos_return', 'benchmark_oos_return']);
const PCT4 = new Set(['mean', 'median', 'std', 'min', 'max']);
const INTS = new Set(['n_trades', 'n_periods', 'max_drawdown_duration_bars', 'count']);
function fmt(key, v) {
  if (v == null || (typeof v === 'number' && isNaN(v))) return 'n/a';
  if (typeof v !== 'number') return String(v);
  if (INTS.has(key)) return Math.round(v).toLocaleString();
  if (PCT4.has(key)) return (v * 100).toFixed(4) + '%';
  if (PCT.has(key)) return (v * 100).toFixed(2) + '%';
  return v.toFixed(3);
}
const pctS = v => (v == null ? 'n/a' : (v * 100).toFixed(1) + '%');
const money = v => v.toLocaleString(undefined, { maximumFractionDigits: 0 });
const cls = v => (v == null ? '' : v >= 0 ? 'pos' : 'neg');

function toast(msg, kind = '') {
  const t = document.createElement('div');
  t.className = 'toast ' + kind;
  t.textContent = msg;
  $('#toasts').appendChild(t);
  setTimeout(() => t.remove(), kind === 'err' ? 7000 : 3500);
}

async function api(path, opts = {}) {
  const init = { ...opts };
  if (opts.json) { init.method = init.method || 'POST'; init.headers = { 'Content-Type': 'application/json' }; init.body = JSON.stringify(opts.json); delete init.json; }
  const res = await fetch(path, init);
  let body = null;
  try { body = await res.json(); } catch { /* non-JSON */ }
  if (!res.ok) {
    let d = body && body.detail;
    if (Array.isArray(d)) d = d.map(e => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`).join('; ');
    throw new Error(d || `Request failed (${res.status})`);
  }
  return body;
}

function dataQuery(extra = {}) {
  const q = new URLSearchParams({ dataset: state.dataset, seed: state.settings.seed, days: state.settings.days, ...extra });
  if (state.start) q.set('start', state.start);
  if (state.end) q.set('end', state.end);
  return q.toString();
}

function baseReq() {
  const s = state.settings;
  return {
    dataset: state.dataset, start: state.start, end: state.end, synthetic_seed: +s.seed, synthetic_days: +s.days,
    commission_bps: +s.commission_bps, slippage_bps: +s.slippage_bps, execution: s.execution,
    initial_capital: +s.initial_capital, risk_free_rate: +s.risk_free_rate, test_fraction: +s.test_fraction,
  };
}

function metricsTable(cols, keys) {
  const titles = Object.keys(cols);
  const rows = keys.filter(k => titles.some(t => cols[t] && k in cols[t]))
    .map(k => `<tr><td>${k}</td>${titles.map(t => `<td>${fmt(k, cols[t] ? cols[t][k] : null)}</td>`).join('')}</tr>`).join('');
  return `<div class="scroll"><table><thead><tr><th>metric</th>${titles.map(t => `<th>${esc(t)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

function simpleTable(headers, rows, fmts = {}) {
  return `<div class="scroll"><table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(r => `<tr>${headers.map(h => `<td>${fmts[h] ? fmts[h](r[h]) : esc(r[h])}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';
}

function md(src) {
  const lines = esc(src).split('\n');
  let out = '', list = false, tbl = false;
  const inline = t => t.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>').replace(/\*(.+?)\*/g, '<i>$1</i>');
  const close = () => { if (list) { out += '</ul>'; list = false; } if (tbl) { out += '</tbody></table>'; tbl = false; } };
  lines.forEach(l => {
    if (l.startsWith('|')) {
      if (/^\|[-| ]+\|$/.test(l)) return;
      const cells = l.split('|').slice(1, -1).map(c => inline(c.trim()));
      if (!tbl) { close(); out += '<table><thead><tr>' + cells.map(c => `<th>${c}</th>`).join('') + '</tr></thead><tbody>'; tbl = true; }
      else out += '<tr>' + cells.map(c => `<td>${c}</td>`).join('') + '</tr>';
      return;
    }
    if (tbl) close();
    if (l.startsWith('# ')) { close(); out += `<h1>${inline(l.slice(2))}</h1>`; }
    else if (l.startsWith('## ')) { close(); out += `<h2>${inline(l.slice(3))}</h2>`; }
    else if (l.startsWith('- ')) { if (!list) { out += '<ul>'; list = true; } out += `<li>${inline(l.slice(2))}</li>`; }
    else if (l.startsWith('&gt; ')) { close(); out += `<blockquote>${inline(l.slice(5))}</blockquote>`; }
    else if (l.trim()) { close(); out += `<p>${inline(l)}</p>`; }
  });
  close();
  return out;
}

const loading = (msg = 'Loading…') => `<div class="empty"><span class="spin"></span>${msg}</div>`;
const disclaimer = d => `<p class="muted" style="font-size:12px">${esc(d)}</p>`;
const DISCLAIMER = 'Educational research/simulation only. Backtested results do not guarantee future returns and are not investment advice.';

/* -------------------------------------------------------------- routing */
const ROUTES = [
  ['overview', '🏠', 'Overview'], ['market', '🗂️', 'Market Data'], ['analytics', '📊', 'Analytics'],
  ['lab', '🧪', 'Strategy Lab'], ['reports', '📄', 'Reports'], ['settings', '⚙️', 'Settings'],
];
function buildNav() {
  $('#nav').innerHTML = ROUTES.map(([k, ic, t]) => `<a href="#${k}" data-r="${k}"><span class="ic">${ic}</span>${t}</a>`).join('');
}
async function render() {
  const r = (location.hash || '#overview').slice(1);
  state.route = ROUTES.some(x => x[0] === r) ? r : 'overview';
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.r === state.route));
  const token = ++state.token;
  view.innerHTML = loading();
  const fn = { overview: vOverview, market: vMarket, analytics: vAnalytics, lab: vLab, reports: vReports, settings: vSettings }[state.route];
  try { await fn(token); }
  catch (e) { if (token === state.token) view.innerHTML = `<div class="banner err"><b>Error:</b> ${esc(e.message)}</div>`; }
}
const stale = t => t !== state.token;

/* ------------------------------------------------------------- overview */
async function vOverview(token) {
  const [d, ex] = await Promise.all([api('/api/data?' + dataQuery()), api('/api/experiments')]);
  if (stale(token)) return;
  const q = d.quality;
  view.innerHTML = `
    <h1>Research Overview</h1><p class="sub">Quantitative trading research &amp; backtesting platform</p>
    ${disclaimer(DISCLAIMER)}
    <div class="grid g5" style="margin:14px 0">
      <div class="card kpi"><div class="l">Instrument</div><div class="v">${esc(d.symbol)}</div></div>
      <div class="card kpi"><div class="l">Bars</div><div class="v">${d.n_bars.toLocaleString()}</div></div>
      <div class="card kpi"><div class="l">Last close</div><div class="v">${d.close[d.close.length - 1].toFixed(2)}</div></div>
      <div class="card kpi"><div class="l">Buy &amp; hold return</div><div class="v ${cls(d.buy_hold_return)}">${pctS(d.buy_hold_return)}</div></div>
      <div class="card kpi"><div class="l">Max drawdown</div><div class="v neg">${pctS(d.max_drawdown)}</div></div>
    </div>
    ${q.is_clean ? '<div class="banner ok">Data quality: no issues found in the raw file.</div>'
      : `<div class="banner warn">Data quality: ${q.issues.length} issue(s) in the raw file were repaired by the cleaning policy. See <a href="#market">Market Data</a>.</div>`}
    <div class="card"><h3>${esc(d.symbol)} close</h3><div id="c1"></div></div>
    <div class="grid g2" style="margin-top:14px">
      <div class="card"><h3>Recent experiments</h3>${ex.experiments.length ? simpleTable(['id', 'name', 'cagr', 'sharpe', 'oos_sharpe'],
        ex.experiments.slice(0, 5), { cagr: v => fmt('cagr', v), sharpe: v => fmt('sharpe', v), oos_sharpe: v => fmt('sharpe', v) })
        : '<div class="empty">None yet. Run one in <a href="#lab">Strategy Lab</a> and save it.</div>'}</div>
      <div class="card"><h3>Research workflow</h3><ol style="margin:0;padding-left:18px;line-height:1.9">
        <li><a href="#market">Market Data</a> – load, validate, clean</li><li><a href="#analytics">Analytics</a> – returns, volatility, correlation</li>
        <li><a href="#lab">Strategy Lab</a> – hypothesis, backtest, risk</li><li><a href="#reports">Reports</a> – save and export</li></ol></div>
    </div>`;
  mountChart($('#c1'), { xs: d.dates, series: [{ name: 'Close', y: d.close, color: C.strategy }], height: 300 });
}

/* ---------------------------------------------------------- market data */
async function vMarket(token) {
  const d = await api('/api/data?' + dataQuery());
  if (stale(token)) return;
  const q = d.quality, price = ['open', 'high', 'low', 'close'];
  const miss = price.reduce((a, k) => a + q.missing_values[k], 0);
  view.innerHTML = `
    <h1>Market Data</h1><p class="sub">${esc(d.symbol)} · source: ${esc(d.source)} · raw files are never modified</p>
    <div class="tabs" id="tabs"><button class="active" data-t="p">Prices &amp; volume</button><button data-t="q">Data quality</button><button data-t="e">Raw vs cleaned &amp; export</button></div>
    <section data-s="p"><div class="card"><h3>Price (close with daily high–low range)</h3><div id="pc"></div></div>
      <div class="card" style="margin-top:14px"><h3>Volume</h3><div id="vc"></div></div></section>
    <section data-s="q" hidden>
      <div class="grid g5"><div class="card kpi"><div class="l">Raw rows</div><div class="v">${q.n_rows.toLocaleString()}</div></div>
        <div class="card kpi"><div class="l">Duplicate dates</div><div class="v">${q.duplicate_dates}</div></div>
        <div class="card kpi"><div class="l">Missing prices</div><div class="v">${miss}</div></div>
        <div class="card kpi"><div class="l">Invalid prices</div><div class="v">${q.invalid_prices}</div></div>
        <div class="card kpi"><div class="l">Largest gap (days)</div><div class="v">${q.largest_gap_days}</div></div></div>
      <div style="margin-top:14px">${q.is_clean ? '<div class="banner ok">No issues detected.</div>'
        : `<div class="banner warn"><b>Issues found in the raw data:</b><ul style="margin:6px 0 0">${q.issues.map(i => `<li>${esc(i)}</li>`).join('')}</ul></div>`}</div>
      <div class="grid g2"><div class="card"><h3>Cleaning log</h3>${simpleTable(['step', 'rows'], Object.entries(d.cleaning_log).map(([step, rows]) => ({ step, rows })))}
        <p class="muted" style="font-size:12px">Policy: drop unparseable dates → sort → keep last duplicate → drop rows with missing/invalid prices → missing volume = 0. Prices are never forward-filled (that would invent data).</p></div>
        <div class="card"><h3>Bars per calendar year</h3><div id="cov"></div></div></div></section>
    <section data-s="e" hidden><div class="card"><p>Raw rows: <b>${q.n_rows.toLocaleString()}</b> → cleaned rows in this range: <b>${d.n_bars.toLocaleString()}</b></p>
      <p><a class="btn" href="/api/data/clean.csv?${new URLSearchParams({ dataset: state.dataset, seed: state.settings.seed, days: state.settings.days })}">Download cleaned CSV</a></p>
      <h3>First rows of the raw data as delivered</h3>${simpleTable(['date', 'open', 'high', 'low', 'close', 'volume'], d.raw_preview, Object.fromEntries(['open', 'high', 'low', 'close', 'volume'].map(k => [k, v => v == null ? '<span class="neg">missing</span>' : v])))}</div></section>`;
  $('#tabs').addEventListener('click', e => {
    const t = e.target.dataset.t; if (!t) return;
    document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('active', b.dataset.t === t));
    document.querySelectorAll('section[data-s]').forEach(s => { s.hidden = s.dataset.s !== t; });
    if (t === 'q' && !$('#cov').firstChild) covChart();
  });
  const covChart = () => mountChart($('#cov'), { xs: d.coverage.years, series: [{ name: 'Bars', y: d.coverage.bars, color: C.strategy }], bars: true, height: 220, tipFmt: v => v });
  mountChart($('#pc'), { xs: d.dates, series: [{ name: 'High', y: d.high, color: '#4c8dff55', width: 1 }, { name: 'Low', y: d.low, color: '#4c8dff55', width: 1 }, { name: 'Close', y: d.close, color: C.strategy }], height: 300 });
  mountChart($('#vc'), { xs: d.dates, series: [{ name: 'Volume', y: d.volume, color: C.bench, area: true, width: 1 }], height: 160 });
}

/* ------------------------------------------------------------ analytics */
async function vAnalytics(token) {
  const render2 = async (kind, window) => {
    const a = await api('/api/analytics?' + dataQuery({ kind, window }));
    if (stale(token)) return;
    const s = a.summary, nrm = a.normality;
    $('#an').innerHTML = `
      <div class="grid g2"><div class="card"><h3>Summary statistics</h3>${simpleTable(['statistic', 'value'], Object.entries(s).map(([k, v]) => ({ statistic: k, value: fmt(k, v) })))}
        <details><summary>What do these mean – and when do they mislead?</summary>${Object.entries(a.explanations).map(([k, e]) => `<p><b>${esc(k)}</b> – ${esc(e.definition)}<br><code>${esc(e.formula)}</code><br><i>Limitation:</i> ${esc(e.limitation)}</p>`).join('')}</details></div>
      <div class="card"><h3>Return distribution vs normal</h3><div id="h"></div>
        <p class="muted" style="font-size:12.5px">Jarque–Bera = ${nrm.statistic.toFixed(1)}, p = ${nrm.p_value.toFixed(4)} → ${nrm.p_value < 0.05 ? 'normality rejected (fat tails / skew).' : 'no evidence against normality.'}</p></div></div>
      <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Rolling volatility (annualised)</h3><div id="rv"></div></div>
      <div class="card"><h3>Autocorrelation of returns</h3><div id="ac"></div><p class="muted" style="font-size:12.5px">Bars inside the dashed band (≈95% noise band) are indistinguishable from zero: no evidence of exploitable serial dependence.</p></div></div>
      <div class="card" style="margin-top:14px"><h3>Cross-asset correlation</h3>${a.correlation ? `<div id="hm" style="max-width:520px"></div><p class="muted" style="font-size:12.5px">${a.correlation.n_days} common days. Correlation is linear, unstable, and tends to rise in crises.</p>` : '<div class="empty">Add two or more CSV files to data/raw/ (run scripts/generate_sample_data.py).</div>'}</div>`;
    mountChart($('#h'), { xs: a.histogram.centres.map(v => (v * 100).toFixed(2) + '%'), series: [{ name: 'Observed density', y: a.histogram.density, color: C.strategy }], bars: true, overlay: [{ y: a.histogram.normal, color: C.bad }], height: 250, tipFmt: v => v.toFixed(1) });
    mountChart($('#rv'), { xs: a.rolling_vol.dates, series: [{ name: `${a.rolling_vol.window}-bar vol`, y: a.rolling_vol.values, color: C.orange }], height: 250, yFmt: v => (v * 100).toFixed(0) + '%', tipFmt: v => (v * 100).toFixed(1) + '%' });
    mountChart($('#ac'), { xs: a.autocorr.lags.map(l => 'lag ' + l), series: [{ name: 'Autocorrelation', y: a.autocorr.values, color: C.strategy }], bars: true, hlines: [{ y: a.autocorr.bound, color: C.bad }, { y: -a.autocorr.bound, color: C.bad }], height: 250, tipFmt: v => v.toFixed(3) });
    if (a.correlation) heatmap($('#hm'), a.correlation.labels, a.correlation.matrix);
  };
  view.innerHTML = `<h1>Analytics</h1><p class="sub">Returns, volatility, distribution and correlation</p>
    <div class="card" style="display:flex;gap:24px;flex-wrap:wrap;align-items:center;margin-bottom:14px">
      <div class="seg" style="width:220px"><button class="on" data-k="simple">Simple returns</button><button data-k="log">Log returns</button></div>
      <label class="muted">Rolling window <input type="number" id="win" value="21" min="5" max="252" style="width:80px"> bars</label></div>
    <div id="an">${loading()}</div>`;
  let kind = 'simple';
  const go = () => render2(kind, +$('#win').value || 21).catch(e => { $('#an').innerHTML = `<div class="banner err">${esc(e.message)}</div>`; });
  document.querySelectorAll('.seg button').forEach(b => b.onclick = () => { kind = b.dataset.k; document.querySelectorAll('.seg button').forEach(x => x.classList.toggle('on', x === b)); go(); });
  $('#win').onchange = go;
  await go();
}

/* ----------------------------------------------------------- strategy lab */
async function vLab(token) {
  if (!state.strategies) state.strategies = await api('/api/strategies');
  if (stale(token)) return;
  const L = state.lab, S = state.strategies;
  const spec = S.strategies[L.key];
  view.innerHTML = `<h1>Strategy Lab</h1><p class="sub">Each strategy is a <i>hypothesis to test</i>, not a method known to work.</p>
    <div class="lab"><div class="card" id="cfg"></div><div id="res">${state.run ? '' : '<div class="card empty">Configure a strategy and press <b>Run experiment</b>.</div>'}</div></div>`;
  const cfg = $('#cfg');
  cfg.innerHTML = `
    <div class="field"><label>Strategy</label><select id="sk">${Object.entries(S.strategies).map(([k, v]) => `<option value="${k}" ${k === L.key ? 'selected' : ''}>${esc(v.name)}</option>`).join('')}</select></div>
    <div class="banner info" style="font-size:12.5px"><b>Hypothesis.</b> ${esc(spec.hypothesis)}</div>
    <div class="field"><label>Parameter selection</label><div class="seg"><button data-o="1" class="${L.optimise ? 'on' : ''}">Train-only search</button><button data-o="0" class="${L.optimise ? '' : 'on'}">Fixed (I choose)</button></div>
      <small class="muted">${L.optimise ? 'Grid searched on the training window only; reported on a held-out test window (honest).' : 'Choosing by eye after seeing the data contaminates the out-of-sample result.'}</small></div>
    <div id="params"></div>
    <div class="check"><input type="checkbox" id="short" ${L.allowShort ? 'checked' : ''}><label for="short">Allow short positions</label></div>
    <div class="field"><label>Hold-out (out-of-sample) fraction <b id="tfv">${state.settings.test_fraction}</b></label><input type="range" id="tf" min="0.1" max="0.5" step="0.05" value="${state.settings.test_fraction}"></div>
    <p class="muted" style="font-size:12px">Assumptions (edit in <a href="#settings">Settings</a>): ${state.settings.execution.replace('_', ' ')} · ${state.settings.commission_bps} bps commission · ${state.settings.slippage_bps} bps slippage · signals use only past data.</p>
    <button class="primary" id="run" style="width:100%">▶ Run experiment</button>`;
  const params = $('#params');
  if (L.optimise) {
    params.innerHTML = `<div class="field"><label>Selection metric (training data)</label><select id="metric">${S.selection_metrics.map(m => `<option ${m === L.metric ? 'selected' : ''}>${m}</option>`).join('')}</select></div>
      <details><summary>Search grid</summary><pre class="muted" style="font-size:12px;margin:6px 0">${esc(JSON.stringify(spec.grid, null, 1))}</pre></details>`;
    $('#metric').onchange = e => { L.metric = e.target.value; };
  } else {
    params.innerHTML = Object.entries(spec.params).map(([n, p]) => {
      const v = L.params[L.key + n] ?? p.default;
      return `<div class="field"><label>${n} <b id="pv_${n}">${v}</b></label><input type="range" data-p="${n}" min="${p.min}" max="${p.max}" step="${p.step}" value="${v}"></div>`;
    }).join('');
    params.querySelectorAll('input[data-p]').forEach(i => i.oninput = () => { $('#pv_' + i.dataset.p).textContent = i.value; L.params[L.key + i.dataset.p] = +i.value; });
  }
  $('#sk').onchange = e => { L.key = e.target.value; state.run = null; state.wf = null; vLab(state.token); };
  cfg.querySelectorAll('.seg button').forEach(b => b.onclick = () => { L.optimise = b.dataset.o === '1'; vLab(state.token); });
  $('#short').onchange = e => { L.allowShort = e.target.checked; };
  $('#tf').oninput = e => { state.settings.test_fraction = +e.target.value; $('#tfv').textContent = e.target.value; saveSettings(); };
  $('#run').onclick = async e => {
    const btn = e.target; btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Running…';
    try {
      const params = {};
      if (!L.optimise) Object.keys(spec.params).forEach(n => { params[n] = +(L.params[L.key + n] ?? spec.params[n].default); });
      state.lastReq = { ...baseReq(), strategy: L.key, params, optimise: L.optimise, metric: L.metric, allow_short: L.allowShort };
      state.run = await api('/api/run', { json: state.lastReq });
      state.wf = null; L.tab = 'backtest';
      renderResults();
    } catch (err) { toast(err.message, 'err'); }
    btn.disabled = false; btn.textContent = '▶ Run experiment';
  };
  if (state.run) renderResults();
}

function renderResults() {
  const r = state.run, L = state.lab, res = $('#res');
  if (!res) return;
  const tabs = [['backtest', 'Backtest'], ['risk', 'Risk'], ['search', 'Search & walk-forward'], ['save', 'Save']];
  res.innerHTML = `
    <div class="card" style="margin-bottom:14px"><b>${esc(r.strategy_name)}</b> <span class="pill">${esc(JSON.stringify(r.params))}</span> on <b>${esc(r.symbol)}</b>
      <span class="pill">${r.selection === 'train_only_grid_search' ? 'parameters chosen on training data only' : 'parameters chosen by you'}</span></div>
    ${r.causality_violations.length ? `<div class="banner err">Look-ahead detected (probes ${r.causality_violations.join(', ')}). Results are invalid.</div>` : '<div class="banner ok">Causality check passed: signals depend only on past data.</div>'}
    ${r.oos_is_clean ? '' : '<div class="banner warn">Parameters were supplied by you, possibly after seeing this data, so the out-of-sample column may be optimistic.</div>'}
    <div class="tabs" id="rt">${tabs.map(([k, t]) => `<button data-t="${k}" class="${k === L.tab ? 'active' : ''}">${t}</button>`).join('')}</div><div id="rb"></div>`;
  $('#rt').onclick = e => { const t = e.target.dataset.t; if (!t) return; L.tab = t; renderResults(); };
  const b = $('#rb');
  ({ backtest: tBacktest, risk: tRisk, search: tSearch, save: tSave }[L.tab])(b, r);
}

function tBacktest(b, r) {
  const s = r.series, idx = s.dates.indexOf(r.split_date);
  b.innerHTML = `<div class="card">${metricsTable({ 'Full period': r.metrics, 'In-sample': r.in_sample, 'Out-of-sample': r.out_of_sample, 'Buy & hold (full)': r.benchmark, 'Buy & hold (OOS)': r.benchmark_out_of_sample },
      ['total_return', 'cagr', 'annualised_volatility', 'sharpe', 'max_drawdown', 'exposure', 'n_trades', 'win_rate', 'profit_factor'])}</div>
    <div class="card" style="margin-top:14px"><h3>Equity curve (after costs)</h3><div id="eq"></div></div>
    <div class="card" style="margin-top:14px"><h3>Position held</h3><div id="pos"></div></div>
    <div class="card" style="margin-top:14px"><h3>Trades (${r.trades.length})</h3>${r.trades.length ? simpleTable(['entry_date', 'exit_date', 'side', 'entry_price', 'exit_price', 'bars_held', 'return', 'is_open'], r.trades,
      { entry_price: v => v.toFixed(2), exit_price: v => v.toFixed(2), return: v => `<span class="${cls(v)}">${(v * 100).toFixed(2)}%</span>`, is_open: v => (v ? 'open' : '') }) : '<div class="empty">No trades.</div>'}</div>
    <div class="card" style="margin-top:14px"><h3>Assumptions</h3><ul style="margin:0;padding-left:18px">
      <li><b>Execution:</b> ${r.config.execution.replace('_', ' ')} – a signal at the close of bar d is filled on bar d+1.</li>
      <li><b>Costs:</b> ${r.config.commission_bps} bps commission + ${r.config.slippage_bps} bps slippage per unit of turnover (a long→short flip counts twice).</li>
      <li><b>Benchmark:</b> buy &amp; hold under identical costs and timing. <b>Sizing:</b> 100% of equity, no leverage, borrow fees, taxes or market impact.</li>
      <li><b>Data fingerprint:</b> <code>${esc(r.fingerprint)}</code></li></ul></div>`;
  mountChart($('#eq'), { xs: s.dates, series: [{ name: 'Strategy', y: s.equity, color: C.strategy }, { name: 'Buy & hold (same costs)', y: s.benchmark_equity, color: C.bench }], vline: { x: idx, label: 'train | test' }, height: 320, yFmt: money, tipFmt: money });
  mountChart($('#pos'), { xs: s.dates, series: [{ name: 'Position', y: s.position, color: C.strategy, area: true, step: true, width: 1 }], height: 110, yFmt: v => v, tipFmt: v => v, zero: true });
}

function tRisk(b, r) {
  const s = r.series, idx = s.dates.indexOf(r.split_date);
  const keys = ['annualised_volatility', 'sharpe', 'sortino', 'max_drawdown', 'max_drawdown_duration_bars', 'calmar', 'var_95', 'cvar_95', 'worst_period', 'skewness', 'excess_kurtosis', 'beta', 'alpha_annualised'];
  const nz = s.net_return.slice(1).filter(v => v !== 0), bins = 40;
  const lo = Math.min(...nz), hi = Math.max(...nz), w = (hi - lo) / bins || 1, counts = Array(bins).fill(0);
  nz.forEach(v => { counts[Math.min(bins - 1, Math.floor((v - lo) / w))]++; });
  const centres = counts.map((_, i) => lo + (i + 0.5) * w);
  const gap = (r.in_sample.sharpe ?? NaN) - (r.out_of_sample.sharpe ?? NaN);
  b.innerHTML = `<div class="card">${metricsTable({ 'Full period': r.metrics, 'In-sample': r.in_sample, 'Out-of-sample': r.out_of_sample, 'Buy & hold': r.benchmark }, keys)}</div>
    <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Drawdown from peak</h3><div id="dd"></div></div>
      <div class="card"><h3>Distribution of non-zero returns</h3><div id="rh"></div><p class="muted" style="font-size:12px">Flat bars (no position) are excluded here but included in VaR/CVaR.</p></div></div>
    <div class="card" style="margin-top:14px"><h3>Commentary</h3><ul style="margin:0;padding-left:18px">${r.commentary.map(c => `<li>${esc(c)}</li>`).join('')}
      ${gap > 0.5 ? `<li>Sharpe fell by ${gap.toFixed(2)} from in-sample to out-of-sample: a classic overfitting warning sign.</li>` : ''}</ul>
      <details open><summary>Assumptions behind these numbers</summary><ul>${r.risk_notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></details></div>`;
  mountChart($('#dd'), { xs: s.dates, series: [{ name: 'Strategy', y: s.drawdown, color: C.bad, area: true, width: 1.2 }, { name: 'Buy & hold', y: s.benchmark_drawdown, color: C.bench, width: 1.2 }], vline: { x: idx, label: 'split' }, height: 250, yFmt: v => (v * 100).toFixed(0) + '%', tipFmt: v => (v * 100).toFixed(1) + '%', zero: true });
  mountChart($('#rh'), { xs: centres.map(v => (v * 100).toFixed(2) + '%'), series: [{ name: 'Count', y: counts, color: C.strategy }], bars: true, hlines: [{ y: 0, color: '#0000' }], height: 250, tipFmt: v => v });
}

function tSearch(b, r) {
  b.innerHTML = `<div class="card"><h3>Parameter search (training data only)</h3>${r.search ? `<p class="muted">Grid searched on data before ${r.split_date}. Best first.</p>${simpleTable(Object.keys(r.search[0]), r.search, { score: v => (v == null ? 'n/a' : v.toFixed(3)) })}
    <p class="muted" style="font-size:12px">If many combinations score similarly, the choice is fragile; if only one stands out, suspect overfitting.</p>` : '<div class="empty">Parameters were fixed by you; no search performed.</div>'}</div>
    <div class="card" style="margin-top:14px"><h3>Walk-forward validation</h3>
      <p class="muted">Re-optimise on a rolling training window, then trade the next unseen window. Only stitched out-of-sample returns are reported.</p>
      <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:end">
        <label class="muted">Training bars<br><input type="number" id="wtr" value="504" min="20" step="21" style="width:110px"></label>
        <label class="muted">Test bars<br><input type="number" id="wte" value="126" min="20" step="21" style="width:110px"></label>
        <label class="muted"><input type="checkbox" id="wan"> Anchored (growing) training window</label>
        <button class="primary" id="wfb">Run walk-forward</button></div><div id="wfo" style="margin-top:14px"></div></div>`;
  const draw = () => {
    const w = state.wf; if (!w) return;
    $('#wfo').innerHTML = `${metricsTable({ 'Walk-forward OOS': w.metrics, 'Buy & hold (same bars)': w.benchmark_metrics }, ['total_return', 'cagr', 'sharpe', 'max_drawdown'])}
      <div id="wfc" style="margin:14px 0"></div>${simpleTable(Object.keys(w.windows[0]), w.windows, Object.fromEntries(['in_sample_score', 'oos_score'].map(k => [k, v => (v == null ? 'n/a' : v.toFixed(2))]).concat(['oos_return', 'benchmark_oos_return'].map(k => [k, v => pctS(v)]))))}`;
    mountChart($('#wfc'), { xs: w.series.dates, series: [{ name: 'Strategy (stitched OOS)', y: w.series.strategy, color: C.strategy }, { name: 'Buy & hold', y: w.series.benchmark, color: C.bench }], height: 250, yFmt: v => v.toFixed(2) });
  };
  $('#wfb').onclick = async e => {
    const btn = e.target; btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Optimising…';
    try { state.wf = await api('/api/walk_forward', { json: { ...state.lastReq, train_bars: +$('#wtr').value, test_bars: +$('#wte').value, anchored: $('#wan').checked } }); draw(); }
    catch (err) { toast(err.message, 'err'); }
    btn.disabled = false; btn.textContent = 'Run walk-forward';
  };
  draw();
}

function tSave(b, r) {
  b.innerHTML = `<div class="card"><h3>Save this experiment</h3><p class="muted">Stores dataset fingerprint, parameters, assumptions, selection method, code version, metrics, equity curve and trades in SQLite so it can be reproduced and exported.</p>
    <div class="field"><label>Experiment name</label><input type="text" id="en" value="${esc(r.strategy + ' on ' + r.symbol)}" maxlength="200"></div>
    <div class="field"><label>Researcher notes (hypothesis, what you learned, what failed)</label><textarea id="nt" rows="5" maxlength="5000"></textarea></div>
    <button class="primary" id="sv">💾 Save experiment</button><span id="svm" style="margin-left:12px"></span></div>`;
  $('#sv').onclick = async e => {
    e.target.disabled = true;
    try {
      const { id } = await api('/api/experiments', { json: { ...state.lastReq, name: $('#en').value.trim() || 'Untitled', notes: $('#nt').value } });
      $('#svm').innerHTML = `Saved as experiment #${id}. <a href="#reports">Open Reports</a>`; toast(`Saved experiment #${id}`, 'ok');
    } catch (err) { toast(err.message, 'err'); e.target.disabled = false; }
  };
}

/* --------------------------------------------------------------- reports */
async function vReports(token) {
  const { experiments: ex } = await api('/api/experiments');
  if (stale(token)) return;
  if (!ex.length) { view.innerHTML = '<h1>Reports</h1><div class="card empty">No saved experiments yet. Run one in <a href="#lab">Strategy Lab</a> and save it.</div>'; return; }
  view.innerHTML = `<h1>Reports</h1><p class="sub">Saved experiments, exports and comparison</p>
    <div class="card"><table><thead><tr><th>Compare</th><th>id</th><th>name</th><th>strategy</th><th>selection</th><th>CAGR</th><th>Sharpe</th><th>Max DD</th><th>OOS Sharpe</th><th>created</th></tr></thead><tbody>
    ${ex.map(e => `<tr data-id="${e.id}" style="cursor:pointer"><td><input type="checkbox" class="cmp" value="${e.id}"></td><td>${e.id}</td><td>${esc(e.name)}</td><td>${esc(e.strategy)}</td><td>${e.selection === 'train_only_grid_search' ? 'train-only' : 'user'}</td>
    <td>${fmt('cagr', e.cagr)}</td><td>${fmt('sharpe', e.sharpe)}</td><td>${fmt('max_drawdown', e.max_drawdown)}</td><td>${fmt('sharpe', e.oos_sharpe)}</td><td>${esc(e.created_at.slice(0, 16).replace('T', ' '))}</td></tr>`).join('')}</tbody></table></div>
    <div class="card" style="margin-top:14px" id="cmpbox"><h3>Compare experiments</h3><p class="muted">Tick two or more rows above.</p></div>
    <div id="det" style="margin-top:14px"><div class="empty">Click a row to open its full report.</div></div>`;
  const colors = [C.strategy, C.orange, C.good, C.purple, C.bad, C.bench];
  view.querySelector('tbody').onclick = async e => {
    if (e.target.classList.contains('cmp')) { compare(); return; }
    const tr = e.target.closest('tr'); if (!tr) return;
    view.querySelectorAll('tbody tr').forEach(x => x.classList.toggle('sel', x === tr));
    const id = tr.dataset.id, d = await api('/api/experiments/' + id);
    $('#det').innerHTML = `<div class="card"><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
      <a class="btn" href="/api/experiments/${id}/export.md">Markdown</a><a class="btn" href="/api/experiments/${id}/export.equity">Equity CSV</a>
      <a class="btn" href="/api/experiments/${id}/export.trades">Trades CSV</a><a class="btn" href="/api/experiments/${id}/export.pdf">PDF report</a>
      <button class="danger" id="del" style="margin-left:auto">Delete…</button></div><div id="dc"></div><div class="md">${md(d.markdown)}</div></div>`;
    mountChart($('#dc'), { xs: d.series.dates, series: [{ name: 'Strategy', y: d.series.equity, color: C.strategy }, { name: 'Buy & hold', y: d.series.benchmark_equity, color: C.bench }], height: 260, yFmt: money, tipFmt: money });
    $('#del').onclick = async () => {
      if (!confirm(`Permanently delete experiment #${id}? This cannot be undone.`)) return;
      try { await api('/api/experiments/' + id, { method: 'DELETE' }); toast('Deleted', 'ok'); render(); } catch (err) { toast(err.message, 'err'); }
    };
  };
  async function compare() {
    const ids = [...document.querySelectorAll('.cmp:checked')].map(c => c.value);
    const box = $('#cmpbox');
    if (ids.length < 2) { box.innerHTML = '<h3>Compare experiments</h3><p class="muted">Tick two or more rows above.</p>'; return; }
    const ds = await Promise.all(ids.map(i => api('/api/experiments/' + i)));
    const longest = ds.reduce((a, d) => (d.series.dates.length > a.series.dates.length ? d : a));
    box.innerHTML = '<h3>Growth of 1 (each on its own dataset/period; aligned by bar number)</h3><div id="cc"></div>';
    mountChart($('#cc'), {
      xs: longest.series.dates,
      series: ds.map((d, i) => ({ name: `#${ids[i]} ${d.experiment.name}`, y: d.series.equity.map(v => v / d.series.equity[0]), color: colors[i % colors.length] })),
      height: 280, yFmt: v => v.toFixed(2), tipFmt: v => v.toFixed(3),
    });
  }
}

/* -------------------------------------------------------------- settings */
function saveSettings() { localStorage.setItem('quantlab.settings', JSON.stringify(state.settings)); }
async function vSettings() {
  const s = state.settings, st = await api('/api/strategies');
  const num = (id, label, step = 'any', min = 0) => `<div class="field"><label>${label}</label><input type="number" id="${id}" value="${s[id]}" step="${step}" min="${min}"></div>`;
  view.innerHTML = `<h1>Settings</h1><p class="sub">Stored in your browser; applied to the next experiment you run.</p>
    <div class="grid g2"><div class="card"><h3>Backtest assumptions</h3>
      ${num('commission_bps', 'Commission (bps per side)', 0.5)}${num('slippage_bps', 'Slippage (bps per side)', 0.5)}
      <div class="field"><label>Execution</label><select id="execution">${st.execution_modes.map(m => `<option ${m === s.execution ? 'selected' : ''}>${m}</option>`).join('')}</select></div>
      ${num('initial_capital', 'Initial capital', 1000, 1)}${num('risk_free_rate', 'Risk-free rate (annual, e.g. 0.02)', 0.005)}
      <p class="muted" style="font-size:12px">1 bps = 0.01%. Costs apply to every unit of turnover.</p></div>
    <div class="card"><h3>Data source</h3><p class="muted">CSV with Date, Open, High, Low, Close, Volume (e.g. a Yahoo Finance export). Put files in <code>data/raw/</code> or upload (kept in server memory until restart).</p>
      <input type="file" id="up" accept=".csv"><h3 style="margin-top:20px">Synthetic generator</h3>
      <p class="muted" style="font-size:12px">Reproducible random walk with volatility regimes. Contains no exploitable edge by design.</p>${num('seed', 'Seed', 1, 0)}${num('days', 'Days', 100, 100)}
      <button class="primary" id="ssv">Save settings</button></div></div>`;
  $('#ssv').onclick = () => {
    for (const k of ['commission_bps', 'slippage_bps', 'initial_capital', 'risk_free_rate', 'seed', 'days']) s[k] = +$('#' + k).value;
    s.execution = $('#execution').value; saveSettings(); toast('Settings saved', 'ok');
  };
  $('#up').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try {
      const r = await api('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: await f.arrayBuffer(), headers: { 'Content-Type': 'text/csv' } });
      await loadDatasets(r.name); toast('Uploaded ' + f.name, 'ok');
    } catch (err) { toast(err.message, 'err'); }
  };
}

/* ------------------------------------------------------------- top bar */
async function loadDatasets(select) {
  const { datasets } = await api('/api/datasets');
  state.datasets = datasets;
  const sel = $('#dataset');
  sel.innerHTML = datasets.map(d => `<option value="${esc(d.name)}">${esc(d.label)}</option>`).join('');
  state.dataset = select || (datasets.some(d => d.name === state.dataset) ? state.dataset : (datasets.find(d => !/dirty/i.test(d.name)) || datasets[0]).name);
  sel.value = state.dataset;
  await syncRange(true);
}
async function syncRange(reset) {
  try {
    const d = await api('/api/data?' + new URLSearchParams({ dataset: state.dataset, seed: state.settings.seed, days: state.settings.days }));
    state.fullRange = d.full_range;
    if (reset || !state.start) { state.start = d.full_range[0]; state.end = d.full_range[1]; }
    $('#start').min = $('#end').min = d.full_range[0]; $('#start').max = $('#end').max = d.full_range[1];
    $('#start').value = state.start; $('#end').value = state.end;
    $('#rangeInfo').textContent = `${d.n_bars.toLocaleString()} bars in full file`;
  } catch (e) { toast(e.message, 'err'); }
  state.run = null; state.wf = null;
  render();
}

(async function init() {
  buildNav();
  window.addEventListener('hashchange', render);
  $('#dataset').onchange = e => { state.dataset = e.target.value; syncRange(true); };
  $('#start').onchange = e => { state.start = e.target.value || state.fullRange[0]; state.run = null; render(); };
  $('#end').onchange = e => { state.end = e.target.value || state.fullRange[1]; state.run = null; render(); };
  try { await loadDatasets(); } catch (e) { view.innerHTML = `<div class="banner err">Cannot reach the QUANTLAB API: ${esc(e.message)}</div>`; }
})();
