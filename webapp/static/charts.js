/* Dependency-free SVG charts: line/area, bars, heatmap. */
const C = { strategy: '#4c8dff', bench: '#8b98a8', orange: '#f0883e', bad: '#f85149', good: '#3fb950', purple: '#a371f7' };
const NS = 'http://www.w3.org/2000/svg';

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function niceTicks(lo, hi, n = 5) {
  if (!isFinite(lo) || !isFinite(hi)) return [0, 1];
  if (lo === hi) { lo -= 1; hi += 1; }
  const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= raw) || raw;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

function el(tag, attrs = {}, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  return e;
}

/**
 * spec: { xs: [labels or numbers], series:[{name,y,color,area?,step?}], height, yFmt, xFmt,
 *         vline:{x:index,label}, zero:bool, bars:bool (draw series[0] as bars), hlines:[{y,color,label}],
 *         overlay:[{y,color}] (lines on bar charts) }
 */
function mountChart(box, spec) {
  const W = 760, H = spec.height || 280, m = { l: 58, r: 14, t: 10, b: 26 };
  const xs = spec.xs, n = xs.length;
  box.innerHTML = '';
  box.classList.add('chart');
  if (spec.series.length > 1 || spec.legend) {
    const lg = document.createElement('div');
    lg.className = 'legend';
    lg.innerHTML = spec.series.map(s => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join('');
    box.appendChild(lg);
  }
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': spec.title || 'chart' });
  box.appendChild(svg);
  const tip = document.createElement('div');
  tip.className = 'tip';
  box.appendChild(tip);

  const all = [];
  spec.series.forEach(s => s.y.forEach(v => { if (v != null && isFinite(v)) all.push(v); }));
  (spec.overlay || []).forEach(s => s.y.forEach(v => { if (v != null && isFinite(v)) all.push(v); }));
  (spec.hlines || []).forEach(h => all.push(h.y));
  if (!all.length) { box.innerHTML = '<div class="empty">No data</div>'; return; }
  let lo = Math.min(...all), hi = Math.max(...all);
  if (spec.zero || spec.bars) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  const pad = (hi - lo) * 0.06 || 1;
  if (!spec.bars || lo < 0) lo -= pad;
  hi += pad;
  const ticks = niceTicks(lo, hi, 5);
  lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
  const X = i => m.l + (n <= 1 ? 0 : (i / (n - 1))) * (W - m.l - m.r);
  const bw = Math.max(1, (W - m.l - m.r) / n);
  const XB = i => m.l + (i + 0.5) * bw;
  const px = spec.bars ? XB : X;
  const Y = v => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
  const yFmt = spec.yFmt || (v => (Math.abs(v) >= 1000 ? v.toLocaleString(undefined, { maximumFractionDigits: 0 }) : +v.toPrecision(4)));
  const xFmt = spec.xFmt || (v => v);

  const ax = el('g', { class: 'axis' });
  ticks.forEach(t => {
    ax.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t), stroke: '#2a3340', 'stroke-width': 1 }));
    ax.appendChild(el('text', { x: m.l - 7, y: Y(t) + 3.5, 'text-anchor': 'end' }, yFmt(t)));
  });
  const nx = Math.min(6, n);
  for (let k = 0; k < nx; k++) {
    const i = nx === 1 ? 0 : Math.round((k / (nx - 1)) * (n - 1));
    ax.appendChild(el('text', { x: px(i), y: H - 7, 'text-anchor': k === 0 ? 'start' : k === nx - 1 ? 'end' : 'middle' }, xFmt(xs[i])));
  }
  svg.appendChild(ax);
  if (lo < 0 && hi > 0) svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: Y(0), y2: Y(0), stroke: '#566377', 'stroke-width': 1 }));

  spec.series.forEach((s, si) => {
    if (spec.bars && si === 0) {
      s.y.forEach((v, i) => {
        if (v == null) return;
        const y0 = Y(0), y1 = Y(v);
        svg.appendChild(el('rect', {
          x: XB(i) - bw * 0.42, width: bw * 0.84, y: Math.min(y0, y1), height: Math.abs(y1 - y0),
          fill: (s.colors && s.colors[i]) || s.color, opacity: 0.75,
        }));
      });
      return;
    }
    let d = '', started = false, prev = null;
    s.y.forEach((v, i) => {
      if (v == null || !isFinite(v)) { started = false; return; }
      if (s.step && started && prev != null) d += `L${X(i).toFixed(1)},${Y(prev).toFixed(1)}`;
      d += `${started ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`;
      started = true; prev = v;
    });
    if (s.area) {
      const base = Y(Math.min(Math.max(0, lo), hi));
      svg.appendChild(el('path', { d: `${d}L${X(n - 1)},${base}L${X(0)},${base}Z`, fill: s.color, opacity: 0.25 }));
    }
    svg.appendChild(el('path', { d, fill: 'none', stroke: s.color, 'stroke-width': s.width || 1.6, 'stroke-linejoin': 'round' }));
  });
  (spec.overlay || []).forEach(s => {
    let d = '';
    s.y.forEach((v, i) => { d += `${i ? 'L' : 'M'}${XB(i).toFixed(1)},${Y(v).toFixed(1)}`; });
    svg.appendChild(el('path', { d, fill: 'none', stroke: s.color, 'stroke-width': 1.8 }));
  });
  (spec.hlines || []).forEach(h => {
    svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: Y(h.y), y2: Y(h.y), stroke: h.color, 'stroke-dasharray': '5 4', 'stroke-width': 1.2 }));
    if (h.label) svg.appendChild(el('text', { x: W - m.r - 4, y: Y(h.y) - 4, 'text-anchor': 'end', fill: h.color, 'font-size': 10.5 }, h.label));
  });
  if (spec.vline != null) {
    const vx = px(spec.vline.x);
    svg.appendChild(el('line', { x1: vx, x2: vx, y1: m.t, y2: H - m.b, stroke: C.orange, 'stroke-dasharray': '5 4', 'stroke-width': 1.3 }));
    svg.appendChild(el('text', { x: vx + 5, y: m.t + 11, fill: C.orange, 'font-size': 10.5 }, spec.vline.label || ''));
  }

  const cross = el('line', { y1: m.t, y2: H - m.b, stroke: '#8b98a8', 'stroke-width': 1, opacity: 0, 'pointer-events': 'none' });
  svg.appendChild(cross);
  svg.addEventListener('mousemove', ev => {
    const r = svg.getBoundingClientRect();
    const sx = ((ev.clientX - r.left) / r.width) * W;
    let i = spec.bars ? Math.floor((sx - m.l) / bw) : Math.round(((sx - m.l) / (W - m.l - m.r)) * (n - 1));
    i = Math.max(0, Math.min(n - 1, i));
    cross.setAttribute('x1', px(i)); cross.setAttribute('x2', px(i)); cross.setAttribute('opacity', 1);
    const rows = spec.series.map(s => `<div><span style="color:${s.color}">●</span> ${esc(s.name)}: <b>${s.y[i] == null ? '–' : (spec.tipFmt || yFmt)(s.y[i])}</b></div>`).join('');
    tip.innerHTML = `<div class="muted">${esc(xFmt(xs[i]))}</div>${rows}`;
    tip.style.display = 'block';
    const bx = (px(i) / W) * r.width;
    tip.style.left = Math.min(bx + 12, r.width - tip.offsetWidth - 4) + 'px';
    tip.style.top = '24px';
  });
  svg.addEventListener('mouseleave', () => { tip.style.display = 'none'; cross.setAttribute('opacity', 0); });
}

function heatmap(box, labels, matrix) {
  const n = labels.length;
  const color = v => {
    const a = Math.min(1, Math.abs(v));
    return v >= 0 ? `rgba(76,141,255,${0.12 + 0.75 * a})` : `rgba(248,81,73,${0.12 + 0.75 * a})`;
  };
  let h = `<div class="heat" style="grid-template-columns:70px repeat(${n},1fr)"><div></div>${labels.map(l => `<div class="muted">${esc(l)}</div>`).join('')}`;
  matrix.forEach((row, i) => {
    h += `<div class="muted" style="text-align:left;padding-left:0">${esc(labels[i])}</div>`;
    row.forEach(v => { h += `<div style="background:${color(v)}">${v.toFixed(2)}</div>`; });
  });
  box.innerHTML = h + '</div>';
}
