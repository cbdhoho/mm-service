// 차트 (SVG 를 직접 그린다. 외부 라이브러리 없음)
// 막대는 한 가지 색이고, 값은 마우스를 올리거나 Tab 으로 옮겨 가면 말풍선으로 보인다. 표로 보기는 app.js 가 붙인다.

const NS = 'http://www.w3.org/2000/svg';
export const num = (n) => Number(n).toLocaleString('ko-KR', { maximumFractionDigits: 2 });

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

// 눈금: 최댓값보다 조금 큰 "깔끔한" 수까지 4칸 안팎
export function niceScale(max) {
  if (!(max > 0)) return { top: 1, ticks: [0, 1] };
  const rough = max / 4;
  const pow = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((s) => s >= rough);
  const ticks = [];
  for (let t = 0; t < max + step; t += step) ticks.push(Math.round(t * 1000) / 1000);
  return { top: ticks[ticks.length - 1], ticks };
}

function columnPath(x, y, w, h, r) {
  r = Math.min(r, h, w / 2);
  return `M${x},${y + h} L${x},${y + r} Q${x},${y} ${x + r},${y} L${x + w - r},${y} Q${x + w},${y} ${x + w},${y + r} L${x + w},${y + h} Z`;
}

// 세로 막대. items: [{value, tip: [굵게, 설명]}], xLabels: [[막대 번호, 글자]]
function columns(items, xLabels, { barWidth, label, focusable = true }) {
  const W = 720, H = 250, L = 52, R = 12, T = 22, B = 30;
  const pw = W - L - R, ph = H - T - B;
  const band = pw / items.length;
  const { top, ticks } = niceScale(Math.max(...items.map((i) => i.value)));
  const root = svg('svg', { class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': label });
  for (const t of ticks) {
    const y = T + ph - (ph * t) / top;
    root.append(svg('line', { class: t === 0 ? 'axis' : 'grid', x1: L, x2: W - R, y1: y, y2: y }));
    root.append(svg('text', { class: 'tick', x: L - 8, y: y + 4, 'text-anchor': 'end' }, num(t)));
  }
  const peak = items.reduce((best, item, i) => (item.value > items[best].value ? i : best), 0);
  items.forEach((item, i) => {
    const w = Math.min(barWidth, band - 1);
    const x = L + band * i + (band - w) / 2;
    const h = (ph * item.value) / top;
    if (item.value) root.append(svg('path', { class: 'bar', d: columnPath(x, T + ph - h, w, h, w >= 8 ? 4 : 1.5) }));
    if (i === peak && item.value) {
      root.append(svg('text', { class: 'value', x: x + w / 2, y: T + ph - h - 6, 'text-anchor': 'middle' }, num(item.value)));
    }
    const hit = svg('rect', { class: 'hit', x: L + band * i, y: T, width: band, height: ph });
    hit.dataset.tip = JSON.stringify(item.tip);
    if (focusable && item.value) hit.setAttribute('tabindex', '0');
    root.append(hit);
  });
  for (const [i, text] of xLabels) {
    root.append(svg('text', { class: 'tick', x: L + band * i + band / 2, y: H - 10, 'text-anchor': 'middle' }, text));
  }
  return root;
}

export function hourChart(hist) {
  return columns(hist.map((value, hour) => ({ value, tip: [`${num(value)}개`, `${hour}시`] })),
    hist.map((_, hour) => [hour, String(hour)]), { barWidth: 18, label: '시간대별 메시지 수' });
}

export function dailyChart(daily) {
  const counts = new Map(daily);
  const days = [];
  const end = new Date(daily[daily.length - 1][0] + 'T00:00:00');
  for (let d = new Date(daily[0][0] + 'T00:00:00'); d <= end; d.setDate(d.getDate() + 1)) days.push(new Date(d));
  const key = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const items = days.map((d) => {
    const value = counts.get(key(d)) || 0;
    return { value, tip: [`${num(value)}개`, `${d.getMonth() + 1}월 ${d.getDate()}일`] };
  });
  const labels = [[0, `${days[0].getMonth() + 1}월 ${days[0].getDate()}일`]];
  days.forEach((d, i) => { if (d.getDate() === 1 && i > days.length * 0.08) labels.push([i, `${d.getMonth() + 1}월`]); });
  return columns(items, labels, { barWidth: Math.max(1.5, Math.min(14, 600 / days.length)), label: '날짜별 메시지 수', focusable: false });
}

// 가로 막대: 사람별 메시지 수
export function peopleChart(people) {
  const W = 720, row = 34, L = 96;
  const max = Math.max(...people.map((p) => p.msgs));
  const H = row * people.length + 8;
  const root = svg('svg', { class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': '사람별 메시지 수' });
  people.forEach((p, i) => {
    const y = 4 + row * i;
    const w = Math.max(4, ((W - L - 90) * p.msgs) / max);
    const name = p.name.length > 7 ? p.name.slice(0, 6) + '…' : p.name;
    root.append(svg('text', { class: 'label', x: L - 10, y: y + 22, 'text-anchor': 'end' }, name));
    root.append(svg('path', { class: 'bar', d: `M${L},${y + 8} L${L + w - 4},${y + 8} Q${L + w},${y + 8} ${L + w},${y + 12} L${L + w},${y + 22} Q${L + w},${y + 26} ${L + w - 4},${y + 26} L${L},${y + 26} Z` }));
    root.append(svg('text', { class: 'value', x: L + w + 8, y: y + 22 }, num(p.msgs)));
    const hit = svg('rect', { class: 'hit', x: 0, y, width: W, height: row, tabindex: '0' });
    hit.dataset.tip = JSON.stringify([`${num(p.msgs)}개`, `${p.name}, 전체의 ${p.share_pct}%`]);
    root.append(hit);
  });
  root.append(svg('line', { class: 'axis', x1: L, x2: L, y1: 4, y2: H - 4 }));
  return root;
}

// 말풍선(툴팁): 화면에 하나만 두고 같이 쓴다
export function attachTooltips(root) {
  const tip = document.getElementById('tip');
  const place = (x, y) => {
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(x + 12, innerWidth - r.width - 8)) + 'px';
    tip.style.top = Math.max(8, y - r.height - 12) + 'px';
  };
  const fill = (el) => {
    const [strong, rest] = JSON.parse(el.dataset.tip);
    const b = document.createElement('strong');
    b.textContent = strong;
    tip.replaceChildren(b, document.createTextNode(' ' + rest));
    tip.hidden = false;
  };
  root.querySelectorAll('[data-tip]').forEach((el) => {
    el.addEventListener('pointermove', (e) => { fill(el); place(e.clientX, e.clientY); });
    el.addEventListener('pointerleave', () => { tip.hidden = true; });
    el.addEventListener('focus', () => { fill(el); const r = el.getBoundingClientRect(); place(r.left + r.width / 2, r.top + 20); });
    el.addEventListener('blur', () => { tip.hidden = true; });
  });
}
