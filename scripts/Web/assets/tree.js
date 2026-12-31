// MitoGEx phylogenetic tree: Newick in, pannable SVG out. Runs after report.js.
(() => {
  'use strict';
  const { $, esc, json, save, note, menus } = MitoGEx;
  const svg = $('#tree'), data = json('tree-data'), status = $('[data-status]'), search = $('#find');
  const NS = 'http://www.w3.org/2000/svg', INK = '#14245c', QUIET = '#465383', LINE = '#355bf1', FONT = '"Fira Sans Web", "Fira Sans", Arial, sans-serif';

  // JavaFX knows the medium weight only as a family of its own.
  const MEDIUM = document.documentElement.classList.contains('in-app') ? '"Fira Sans Medium", ' + FONT : FONT;

  function parse(text) {
    let i = 0;
    const word = () => {
      if (text[i] === "'") { let s = ''; for (i++; i < text.length && !(text[i] === "'" && text[i + 1] !== "'"); i++) { if (text[i] === "'") i++; s += text[i]; } i++; return s; }
      const m = /^[^(),:;[\]]*/.exec(text.slice(i))[0]; i += m.length; return m.trim();
    };
    const skip = () => { while (/\s/.test(text[i] || '') || text[i] === '[') { if (text[i] === '[') i = text.indexOf(']', i); i++; } };
    const node = () => {
      const n = { kids: [], name: '', len: 0 };
      skip();
      if (text[i] === '(') { do { i++; n.kids.push(node()); skip(); } while (text[i] === ','); if (text[i] !== ')') throw new Error('unbalanced brackets'); i++; }
      skip(); n.name = word(); skip();
      if (text[i] === ':') { i++; skip(); n.len = Math.max(0, parseFloat(word()) || 0); }
      skip();
      return n;
    };
    return node();
  }

  let root;
  try {
    root = parse(data.newick);
    if (!root.kids.length) throw new Error('empty');
  } catch {
    svg.replaceWith(Object.assign(document.createElement('div'), { className: 'empty work', innerHTML: '<h2>This tree file could not be read</h2><p>IQ-TREE wrote a consensus tree that is empty or incomplete. Check the run log, then run the phylogenetic tree step again.</p>' }));
    $('.bar').hidden = true;
    return;
  }

  const all = [], leaves = [];
  (function walk(n, depth, level) {
    n.depth = depth; n.level = level; all.push(n);
    if (!n.kids.length) { n.order = leaves.length; leaves.push(n); }
    n.kids.forEach(k => { k.up = n; walk(k, depth + k.len, level + 1); });
    if (n.kids.length) { n.first = n.kids[0].first; n.last = n.kids.at(-1).last; n.size = n.last - n.first + 1; n.order = (n.first + n.last) / 2; } else { n.first = n.last = n.order; n.size = 1; }
  })(root, 0, 0);
  // A tree without branch lengths still needs a shape.
  const deepest = Math.max(...leaves.map(l => l.depth));
  const hasLengths = deepest > 0;
  if (!hasLengths) all.forEach(n => { n.depth = n.level; });
  const span = Math.max(...all.map(n => n.depth)) || 1;

  let layout = 'radial', view = { k: 1, x: 0, y: 0 }, base = [], unit = 1;
  const show = { support: true, haplogroup: true };
  const label = n => (n.name || '').replace(/_/g, ' ');
  const group = n => data.haplogroups[n.name] || '';
  const textWidth = n => label(n).length * 8.4 + (show.haplogroup && group(n) ? group(n).length * 8 + 12 : 0) + 16;

  function place() {
    const { width: W, height: H } = svg.getBoundingClientRect(), pad = 28, wide = Math.max(...leaves.map(textWidth));
    if (layout === 'rectangular' || layout === 'diagonal') {
      const w = Math.max(80, W - 2 * pad - wide), h = Math.max(60, H - 2 * pad - 30);
      unit = w / span;
      // The diagonal layout shows branching only: samples line up and lines never cross.
      const across = n => layout === 'diagonal' ? (leaves.length - n.size) / Math.max(1, leaves.length - 1) * w : n.depth * unit;
      all.forEach(n => { n.px = pad + across(n); n.py = pad + (leaves.length > 1 ? n.order / (leaves.length - 1) : .5) * h; n.angle = 0; });
      return;
    }
    if (layout === 'circular') {
      const r = Math.max(60, Math.min(W, H) / 2 - pad - wide);
      unit = r / span;
      all.forEach(n => { n.angle = n.order / leaves.length * 2 * Math.PI - Math.PI / 2; n.px = Math.cos(n.angle) * n.depth * unit; n.py = Math.sin(n.angle) * n.depth * unit; });
    } else {
      // Equal-angle unrooted layout
      (function spread(n, from, to) {
        n.angle = (from + to) / 2;
        if (n.up) { const d = hasLengths ? n.len : 1; n.px = n.up.px + Math.cos(n.angle) * d; n.py = n.up.py + Math.sin(n.angle) * d; } else { n.px = 0; n.py = 0; }
        let a = from;
        n.kids.forEach(k => { const b = a + (to - from) * k.size / n.size; spread(k, a, b); a = b; });
      })(root, 0, 2 * Math.PI);
    }
    const xs = all.map(n => n.px), ys = all.map(n => n.py), minX = Math.min(...xs), minY = Math.min(...ys), dx = Math.max(...xs) - minX || 1, dy = Math.max(...ys) - minY || 1;
    const s = layout === 'circular' ? 1 : Math.min(Math.max(80, W - 2 * (pad + wide)) / dx, Math.max(80, H - 2 * (pad + wide)) / dy);
    if (layout === 'radial') unit = s;
    all.forEach(n => { n.px = (n.px - minX - dx / 2) * s + W / 2; n.py = (n.py - minY - dy / 2) * s + H / 2; });
  }

  function draw() {
    const X = n => n.px * view.k + view.x, Y = n => n.py * view.k + view.y, f = v => v.toFixed(1);
    const words = search.value.trim().toLowerCase(), hit = n => words && `${n.name} ${label(n)} ${group(n)}`.toLowerCase().includes(words);
    const out = [];
    const branch = d => out.push(`<path d="${d}" fill="none" stroke="${LINE}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`);
    all.forEach(n => {
      if (!n.up) return;
      const p = n.up;
      if (layout === 'rectangular') branch(`M${f(X(p))} ${f(Y(p))}V${f(Y(n))}H${f(X(n))}`);
      else if (layout === 'circular') {
        const cx = root.px * view.k + view.x, cy = root.py * view.k + view.y, r = p.depth * unit * view.k;
        const ex = cx + Math.cos(n.angle) * r, ey = cy + Math.sin(n.angle) * r;
        branch(`M${f(X(p))} ${f(Y(p))}A${f(r)} ${f(r)} 0 0 ${n.angle > p.angle ? 1 : 0} ${f(ex)} ${f(ey)}L${f(X(n))} ${f(Y(n))}`);
      } else branch(`M${f(X(p))} ${f(Y(p))}L${f(X(n))} ${f(Y(n))}`);
    });
    if (show.support) all.forEach(n => { if (n.kids.length && n.up && n.name) { const left = Math.cos(n.angle) < 0; out.push(`<text x="${f(X(n) + (left ? 9 : -9))}" y="${f(Y(n) - 7)}" text-anchor="${left ? 'start' : 'end'}" font-family='${FONT}' font-size="13" fill="${QUIET}" stroke="#fff" stroke-width="4" paint-order="stroke">${esc(n.name)}</text>`); } });
    leaves.forEach(n => {
      const on = hit(n), dim = words && !on, round = layout === 'radial' || layout === 'circular';
      const deg = round ? n.angle * 180 / Math.PI : 0, flip = round && Math.cos(n.angle) < -.001, x = f(X(n)), y = f(Y(n));
      out.push(`<g opacity="${dim ? .3 : 1}"><circle cx="${x}" cy="${y}" r="${on ? 8 : 6}" fill="${on ? INK : '#fff'}" stroke="${INK}" stroke-width="3"/><g transform="translate(${x},${y}) rotate(${f(flip ? deg + 180 : deg)})"><text x="${flip ? -14 : 14}" y="5" text-anchor="${flip ? 'end' : 'start'}" font-family='${on ? FONT : MEDIUM}' font-size="15" font-weight="${on ? 700 : 500}" fill="${INK}">${esc(label(n))}${show.haplogroup && group(n) ? `<tspan dx="8" font-weight="400" fill="${QUIET}">${esc(group(n))}</tspan>` : ''}</text></g></g>`);
    });
    if (hasLengths && layout !== 'diagonal') {
      const { height: H } = svg.getBoundingClientRect(), raw = 110 / (unit * view.k), mag = 10 ** Math.floor(Math.log10(raw)), nice = [5, 2, 1].find(m => m * mag <= raw) * mag, w = nice * unit * view.k;
      out.push(`<path d="M28 ${H - 26}v8h${f(w)}v-8" fill="none" stroke="${INK}" stroke-width="2"/><text x="${f(28 + w + 10)}" y="${H - 16}" font-family='${FONT}' font-size="13" fill="${INK}">${+nice.toPrecision(2)} substitutions per site</text>`);
    }
    svg.innerHTML = out.join('');
    const found = leaves.filter(hit).length;
    status.textContent = words ? `${found} of ${leaves.length} samples match` : `${leaves.length} samples`;
  }
  let queued;
  const redraw = () => { if (!queued) queued = requestAnimationFrame(() => { queued = 0; draw(); }); };
  const fit = () => { view = { k: 1, x: 0, y: 0 }; place(); redraw(); };
  const zoom = (factor, cx, cy) => {
    const r = svg.getBoundingClientRect(), k = Math.min(40, Math.max(.3, view.k * factor)), g = k / view.k;
    cx ??= r.width / 2; cy ??= r.height / 2;
    view = { k, x: cx - (cx - view.x) * g, y: cy - (cy - view.y) * g };
    redraw();
  };

  svg.addEventListener('wheel', e => { e.preventDefault(); const r = svg.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  const fingers = new Map();
  svg.addEventListener('pointerdown', e => { svg.setPointerCapture(e.pointerId); fingers.set(e.pointerId, e); });
  svg.addEventListener('pointermove', e => {
    const last = fingers.get(e.pointerId);
    if (!last) return;
    if (fingers.size === 2) {
      const other = [...fingers.values()].find(p => p.pointerId !== e.pointerId), r = svg.getBoundingClientRect(), d = p => Math.hypot(p.clientX - other.clientX, p.clientY - other.clientY);
      zoom(d(e) / (d(last) || 1), other.clientX - r.left, other.clientY - r.top);
    } else { view.x += e.clientX - last.clientX; view.y += e.clientY - last.clientY; redraw(); }
    fingers.set(e.pointerId, e);
  });
  ['pointerup', 'pointercancel'].forEach(t => svg.addEventListener(t, e => fingers.delete(e.pointerId)));
  svg.addEventListener('keydown', e => {
    const move = { ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40] }[e.key];
    if (move) { view.x += move[0]; view.y += move[1]; redraw(); } else if (e.key === '+' || e.key === '=') zoom(1.25); else if (e.key === '-') zoom(.8); else if (e.key === '0') fit(); else return;
    e.preventDefault();
  });
  $('#layout').addEventListener('change', e => { layout = e.target.value; fit(); });
  $('#support').addEventListener('change', e => { show.support = e.target.checked; redraw(); });
  $('#groups')?.addEventListener('change', e => { show.haplogroup = e.target.checked; fit(); });
  $('#zoom-in').addEventListener('click', () => zoom(1.25));
  $('#zoom-out').addEventListener('click', () => zoom(.8));
  $('#fit').addEventListener('click', fit);
  search.addEventListener('input', redraw);

  const picture = () => {
    const { width, height } = svg.getBoundingClientRect(), copy = svg.cloneNode(true);
    ['id', 'tabindex', 'class', 'aria-label', 'role'].forEach(a => copy.removeAttribute(a));
    Object.entries({ xmlns: NS, width, height, viewBox: `0 0 ${width} ${height}` }).forEach(([k, v]) => copy.setAttribute(k, v));
    copy.insertAdjacentHTML('afterbegin', '<rect width="100%" height="100%" fill="#fff"/>');
    return { width, height, text: new XMLSerializer().serializeToString(copy) };
  };
  $('#save-svg').addEventListener('click', () => save('phylogenetic_tree.svg', new TextEncoder().encode(picture().text), 'image/svg+xml'));
  $('#save-png').addEventListener('click', () => {
    const p = picture(), image = new Image();
    image.onload = () => {
      const c = document.createElement('canvas');
      c.width = p.width * 2; c.height = p.height * 2;
      c.getContext('2d').drawImage(image, 0, 0, c.width, c.height);
      try { save('phylogenetic_tree.png', Uint8Array.from(atob(c.toDataURL('image/png').split(',')[1]), x => x.charCodeAt(0)), 'image/png'); } catch { note('This browser cannot make a PNG. Save the SVG instead.'); }
    };
    image.onerror = () => note('This browser cannot make a PNG. Save the SVG instead.');
    image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(p.text);
  });

  menus();
  new ResizeObserver(() => { place(); redraw(); }).observe(svg);
  fit();
})();
