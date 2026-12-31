// MitoGEx reports: genome line, tables, export. Inlined into every page by report_lib.sh.
const MitoGEx = (() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const icon = id => `<svg class="icon" aria-hidden="true"><use href="#i-${id}"/></svg>`;
  const blank = v => v === undefined || v === null || v === '' || v === '.' || v === 'N/A';
  const json = id => { const el = document.getElementById(id); return el ? JSON.parse(el.textContent) : null; };
  // The desktop app installs window.mitogexHost once a page has loaded, so look it up on use.
  const host = () => window.mitogexHost;

  /* ---------- genome line ---------- */
  const LENGTH = 16569;
  // GRCh38 chrM (rCRS) feature coordinates.
  const GENES = [
    [1, 576, 'D-loop', 'plain'], [648, 1601, 'RNR1', 'rna'], [1671, 3229, 'RNR2', 'rna'],
    [3307, 4262, 'ND1', 'nd'], [4470, 5511, 'ND2', 'nd'], [5904, 7445, 'CO1', 'co'], [7586, 8269, 'CO2', 'co'],
    [8366, 9207, 'ATP8/6', 'atp'], [9207, 9990, 'CO3', 'co'], [10059, 10404, 'ND3', 'nd'], [10470, 12137, 'ND4L/4', 'nd'],
    [12337, 14148, 'ND5', 'nd'], [14149, 14673, 'ND6', 'nd'], [14747, 15887, 'CYB', 'cyb'], [16024, 16569, 'D-loop', 'plain']
  ];
  const inDloop = pos => pos <= 576 || pos >= 16024;
  const GROUPS = [['ND, complex I', 'nd'], ['CO, complex IV', 'co'], ['ATP, complex V', 'atp'], ['CYB, complex III', 'cyb'], ['rRNA', 'rna'], ['D-loop and tRNA', 'plain']];

  function track(x, y, width) {
    const seg = (a, b, c) => `<line x1="${x(a).toFixed(1)}" x2="${x(b).toFixed(1)}" y1="${y}" y2="${y}" stroke="var(--${c})" stroke-width="${width}"/>`;
    return `<line x1="${x(1)}" x2="${x(LENGTH)}" y1="${y}" y2="${y}" stroke="var(--plain)" stroke-width="${Math.max(2, width / 3)}"/>` + GENES.map(g => seg(g[0], g[1], g[3])).join('');
  }

  function drawLine(el, variants, onPick) {
    const byIndex = new Map(variants.map(v => [String(v.i), v]));
    const flagged = variants.filter(v => v.flag).length;
    // Unfiltered calls can number a thousand. Then only disease records are stops, the rest are ticks above the line.
    const dense = variants.length - flagged > 120;
    // Drawn at the real width and redrawn on resize, so text keeps its size on every screen.
    function draw() {
      const W = Math.max(280, Math.round(el.clientWidth)), pad = 12, y = 74, x = p => pad + (p - 1) / (LENGTH - 1) * (W - 2 * pad);
      const kept = new Map($$('.stop', el).map(s => [s.dataset.i, s.getAttribute('class').replace(' tick', '')]));
      // Label only variants with a disease record: three rows, then the tooltip carries the rest.
      const rowEnd = [-99, -99, -99];
      const leaders = [];
      const labels = variants.filter(v => v.flag).sort((a, b) => a.pos - b.pos).map(v => {
        const half = String(v.pos).length * 4.2 + 5, cx = x(v.pos), tx = Math.min(W - half, Math.max(half, cx));
        const row = rowEnd.findIndex(end => tx - half > end);
        if (row < 0) return '';
        rowEnd[row] = tx + half;
        const ty = 50 - row * 17;
        leaders.push(`<line x1="${cx}" x2="${cx}" y1="${ty + 4}" y2="${y - 9}" stroke="var(--edge)"/>`);
        return `<text class="stop-label" x="${tx}" y="${ty}" text-anchor="middle">${v.pos}</text>`;
      }).join('');
      // Long genes are named first. A name without room in either row is left to the colour and tooltip.
      const taken = [[], []];
      const names = [...GENES].sort((a, b) => (b[1] - b[0]) - (a[1] - a[0])).map(g => {
        const half = g[2].length * 3.9 + 4, cx = Math.min(W - half, Math.max(half, (x(g[0]) + x(g[1])) / 2));
        const row = taken.findIndex(r => r.every(([from, to]) => cx + half < from || cx - half > to));
        if (row < 0) return '';
        taken[row].push([cx - half, cx + half]);
        return `<text x="${cx.toFixed(1)}" y="${y + 27 + row * 17}" text-anchor="middle">${g[2]}</text>`;
      }).join('');
      const stops = [...variants].sort((a, b) => a.flag - b.flag).map(v =>
        dense && !v.flag ? `<g class="${kept.get(String(v.i)) || 'stop'} tick" data-i="${v.i}"><line x1="${x(v.pos).toFixed(1)}" x2="${x(v.pos).toFixed(1)}" y1="${y - 9}" y2="${y - 19}"/></g>` :
        `<g class="${kept.get(String(v.i)) || 'stop'}" data-i="${v.i}"><circle class="hit" cx="${x(v.pos)}" cy="${y}" r="13"/><circle class="dot" cx="${x(v.pos)}" cy="${y}" r="${v.flag ? 8 : 5}" stroke-width="${v.flag ? 4 : 2.5}"/></g>`).join('');
      el.innerHTML = `<svg width="${W}" height="122" viewBox="0 0 ${W} 122" role="img" aria-label="Mitochondrial genome, 16,569 bases, with ${variants.length} variants marked, ${flagged} with a MITOMAP disease record. The table below lists them.">${track(x, y, 12)}${names}${leaders.join('')}${labels}${stops}</svg>`;
    }
    draw();
    let width = el.clientWidth;
    new ResizeObserver(() => { if (el.clientWidth !== width) { width = el.clientWidth; draw(); } }).observe(el);
    el.addEventListener('click', e => { const s = e.target.closest('.stop'); if (s) onPick(s.dataset.i); });
    tooltip(el, '.stop', s => byIndex.get(s.dataset.i).tip);
  }

  function drawMini(el, stops) {
    const W = 600, y = 11, x = p => 6 + (p - 1) / (LENGTH - 1) * (W - 12);
    el.innerHTML = `<svg viewBox="0 0 ${W} 22" preserveAspectRatio="none" aria-hidden="true">${track(x, y, 5)}</svg>`;
    // Stops sit in a second layer so stretching the line never distorts them.
    const layer = document.createElement('div');
    layer.className = 'mini-stops';
    const dense = stops.length > 60;
    layer.innerHTML = stops.map(([pos, flag]) => `<i class="${flag ? 'flag' : dense ? 'tick' : ''}" style="left:${(x(pos) / W * 100).toFixed(2)}%"></i>`).join('');
    el.append(layer);
  }

  let tip;
  function tooltip(root, selector, html) {
    const hide = () => { if (tip) { tip.remove(); tip = null; } };
    root.addEventListener('pointermove', e => {
      const t = e.target.closest(selector);
      if (!t) return hide();
      if (!tip) { tip = document.createElement('div'); tip.className = 'tip'; document.body.append(tip); }
      tip.innerHTML = html(t);
      const r = tip.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(e.clientX + 14, innerWidth - r.width - 8)) + 'px';
      tip.style.top = (e.clientY + 18 + r.height > innerHeight ? e.clientY - r.height - 12 : e.clientY + 18) + 'px';
    });
    root.addEventListener('pointerleave', hide);
  }

  /* ---------- tables ---------- */
  const collator = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });

  function table(el, { filters = {}, onChange = () => {}, noun = 'rows' } = {}) {
    const body = el.tBodies[0], rows = [...body.rows], heads = [...el.tHead.rows[0].cells];
    const scope = el.closest('section') || document;
    const status = $('[data-status]', scope), search = $('input[type=search]', scope), empty = $('[data-empty]', scope);
    const text = new Map(rows.map(r => [r, (r.dataset.find || r.textContent).toLowerCase()]));
    const active = new Set();
    const closeDetail = () => $$('tr.detail', body).forEach(d => { d.previousElementSibling?.classList.remove('open'); $('.expand', d.previousElementSibling)?.setAttribute('aria-expanded', 'false'); d.remove(); });
    const visible = () => [...body.rows].filter(r => !r.hidden && !r.classList.contains('detail'));

    heads.forEach((th, index) => {
      if (!th.dataset.sort) return;
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('aria-description', 'Sortable');
      button.innerHTML = `<span>${th.innerHTML}</span>${icon('up')}`;
      th.replaceChildren(button);
      button.addEventListener('click', () => {
        closeDetail();
        const dir = th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending';
        heads.forEach(h => h.removeAttribute('aria-sort'));
        th.setAttribute('aria-sort', dir);
        const value = r => { const c = r.cells[index]; return c.dataset.v ?? c.textContent.trim(); };
        const missing = v => v === '' || v === '–';
        const keyed = rows.map(r => [value(r), r]);
        // Rows without a value stay last in both directions.
        keyed.sort(([a], [b]) => missing(a) - missing(b) || (dir === 'ascending' ? 1 : -1) * (th.dataset.sort === 'number' ? a - b : collator.compare(a, b)));
        keyed.forEach(([, r]) => body.append(r));
        if (status) status.textContent = `${summary()}, sorted by ${button.textContent.trim()}, ${dir}`;
      });
    });

    const summary = () => { const n = visible().length; return n === rows.length ? `${n} ${noun}` : `${n} of ${rows.length} ${noun}`; };
    function apply() {
      closeDetail();
      const words = (search?.value || '').toLowerCase().split(/\s+/).filter(Boolean);
      rows.forEach(r => { r.hidden = !(words.every(w => text.get(r).includes(w)) && [...active].every(k => filters[k](r))); });
      if (status) status.textContent = summary();
      if (empty) empty.hidden = visible().length > 0;
      onChange(new Set(visible()));
    }
    search?.addEventListener('input', apply);
    $$('[data-filter]', scope).forEach(b => b.addEventListener('click', () => {
      const on = b.getAttribute('aria-pressed') !== 'true';
      b.setAttribute('aria-pressed', on);
      on ? active.add(b.dataset.filter) : active.delete(b.dataset.filter);
      apply();
    }));
    $('[data-clear]', scope)?.addEventListener('click', () => {
      if (search) search.value = '';
      active.clear();
      $$('[data-filter]', scope).forEach(b => b.setAttribute('aria-pressed', 'false'));
      apply();
      search?.focus();
    });

    const columns = $('[data-columns]', scope);
    if (columns) {
      columns.innerHTML = heads.map((h, i) => h.textContent.trim() && !h.hasAttribute('data-fixed') ? `<label><input type="checkbox" checked data-col="${i}">${esc(h.textContent.trim())}</label>` : '').join('');
      columns.addEventListener('change', e => { const i = +e.target.dataset.col; closeDetail(); [heads[i], ...rows.map(r => r.cells[i])].forEach(c => { c.hidden = !e.target.checked; }); });
    }
    apply();
    return { rows, visible, closeDetail, apply };
  }

  /* ---------- menus ---------- */
  function menus() {
    $$('.menu').forEach(m => {
      const button = $('button', m), list = $('.menu-list', m);
      const set = open => { list.hidden = !open; button.setAttribute('aria-expanded', open); };
      button.addEventListener('click', () => set(list.hidden));
      list.addEventListener('click', e => { if (e.target.closest('button')) set(false); });
      document.addEventListener('pointerdown', e => { if (!m.contains(e.target)) set(false); });
      m.addEventListener('keydown', e => { if (e.key === 'Escape' && !list.hidden) { set(false); button.focus(); } });
      m.addEventListener('focusout', e => { if (e.relatedTarget && !m.contains(e.relatedTarget)) set(false); });
    });
  }

  /* ---------- export ---------- */
  function note(message) {
    let n = $('#note');
    if (!n) { n = document.createElement('div'); n.id = 'note'; n.className = 'tip'; n.setAttribute('role', 'status'); n.style.cssText = 'right:24px;bottom:24px'; document.body.append(n); }
    n.textContent = message;
    clearTimeout(n.t);
    n.t = setTimeout(() => n.remove(), 4000);
  }
  function save(name, bytes, type) {
    if (host()) {
      let s = '';
      for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192));
      host().save(name, btoa(s));
      return;
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([bytes], { type }));
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  async function copy(value) {
    try {
      if (host()) host().copy(value);
      else if (navigator.clipboard && isSecureContext) await navigator.clipboard.writeText(value);
      else {
        const t = document.createElement('textarea');
        t.value = value; t.style.cssText = 'position:fixed;opacity:0';
        document.body.append(t); t.select();
        const ok = document.execCommand('copy'); t.remove();
        if (!ok) throw new Error('copy refused');
      }
      note('Table copied. Paste it into a spreadsheet.');
    } catch { note('The browser blocked copying. Export a CSV file instead.'); }
  }
  const utf8 = s => new TextEncoder().encode(s);
  const csv = rows => rows.map(r => r.map(v => /[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : v).join(',')).join('\r\n');
  const tsv = rows => rows.map(r => r.map(v => String(v).replace(/[\t\n]/g, ' ')).join('\t')).join('\n');

  // Smallest workbook Excel opens: one sheet, inline strings, uncompressed zip.
  function xlsx(rows, sheet) {
    const xml = s => String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
    const col = i => (i > 25 ? String.fromCharCode(64 + Math.floor(i / 26)) : '') + String.fromCharCode(65 + i % 26);
    const cell = (v, r, c) => v !== '' && /^-?\d+(\.\d+)?$/.test(v) ? `<c r="${col(c)}${r}"><v>${v}</v></c>` : `<c r="${col(c)}${r}" t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`;
    const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', O = 'http://schemas.openxmlformats.org/';
    const files = {
      '[Content_Types].xml': `${X}<Types xmlns="${O}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`,
      '_rels/.rels': `${X}<Relationships xmlns="${O}package/2006/relationships"><Relationship Id="rId1" Type="${O}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
      'xl/workbook.xml': `${X}<workbook xmlns="${O}spreadsheetml/2006/main" xmlns:r="${O}officeDocument/2006/relationships"><sheets><sheet name="${xml(sheet).replace(/[\\/?*[\]:]/g, ' ').slice(0, 31)}" sheetId="1" r:id="rId1"/></sheets></workbook>`,
      'xl/_rels/workbook.xml.rels': `${X}<Relationships xmlns="${O}package/2006/relationships"><Relationship Id="rId1" Type="${O}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`,
      'xl/worksheets/sheet1.xml': `${X}<worksheet xmlns="${O}spreadsheetml/2006/main"><sheetData>${rows.map((r, i) => `<row r="${i + 1}">${r.map((v, c) => cell(String(v), i + 1, c)).join('')}</row>`).join('')}</sheetData></worksheet>`
    };
    const crcTable = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n >>> 0; });
    const crc = b => { let c = ~0; for (const x of b) c = crcTable[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0; };
    const parts = [], central = []; let at = 0;
    const record = (sig, fields) => { const size = fields.reduce((a, f) => a + f[0], 4), d = new DataView(new ArrayBuffer(size)); d.setUint32(0, sig, true); let o = 4; for (const [n, v] of fields) { n === 2 ? d.setUint16(o, v, true) : d.setUint32(o, v, true); o += n; } return new Uint8Array(d.buffer); };
    for (const [name, content] of Object.entries(files)) {
      const n = utf8(name), b = utf8(content), sum = crc(b);
      const common = [[2, 0x0800], [2, 0], [2, 0], [2, 0x21], [4, sum], [4, b.length], [4, b.length], [2, n.length], [2, 0]];
      const head = record(0x04034b50, [[2, 20], ...common]);
      central.push(record(0x02014b50, [[2, 20], [2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, at]]), n);
      parts.push(head, n, b); at += head.length + n.length + b.length;
    }
    const size = central.reduce((a, p) => a + p.length, 0), count = Object.keys(files).length;
    parts.push(...central, record(0x06054b50, [[2, 0], [2, 0], [2, count], [2, count], [4, size], [4, at], [2, 0]]));
    const out = new Uint8Array(parts.reduce((a, p) => a + p.length, 0)); let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  }

  function exporter(scope, name, rows) {
    const act = { copy: () => copy(tsv(rows())), csv: () => save(name + '.csv', utf8('\ufeff' + csv(rows())), 'text/csv'), xlsx: () => save(name + '.xlsx', xlsx(rows(), name), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'), print: () => host() ? host().print() : window.print() };
    $$('[data-export]', scope).forEach(b => b.addEventListener('click', () => act[b.dataset.export]()));
  }
  const cellRows = (el, t) => () => {
    const show = [...el.tHead.rows[0].cells].map((h, i) => h.textContent.trim() && !h.hidden && !h.hasAttribute('data-noexport') ? i : -1).filter(i => i >= 0);
    return [[...el.tHead.rows[0].cells], ...t.visible().map(r => [...r.cells])].map(cells => show.map(i => (cells[i].dataset.x ?? cells[i].textContent.trim()).replace(/^–$/, '')));
  };

  /* ---------- variants ---------- */
  const CALLS = {
    harm: ['damaging', 'disease', 'deleterious', 'pathogenic', 'likely pathogenic', 'high impact', 'high'],
    mid: ['probably damaging', 'possibly damaging', 'medium impact', 'medium'],
    unsure: ['vus-', 'vus', 'vus+', 'uncertain significance', 'ambiguous', 'low impact', 'low'],
    benign: ['benign', 'likely benign', 'neutral', 'tolerated', 'polymorphism']
  };
  const callClass = v => { const k = String(v).toLowerCase().replace(/[_-](?=\w)/g, ' '); return Object.keys(CALLS).find(c => CALLS[c].includes(k)) || 'other'; };
  const PREDICTORS = ['PolyPhen2', 'SIFT', 'SIFT4G', 'VEST', 'Mitoclass1', 'SNPDryad', 'MutationTaster', 'FATHMM', 'AlphaMissense', 'PROVEAN', 'MutationAssessor', 'MLC', 'PANTHER', 'PhD-SNP', 'APOGEE1', 'APOGEE2', 'CAROL', 'MToolBox', 'DEOGEN2', 'PolyPhen2 transformed', 'SIFT transformed', 'MutationAssessor transformed'];
  const META = ['CADD', 'Condel', 'EFIN_SP', 'EFIN_HD', 'COVEC_WMV', 'Meta-SNP'];
  const CANCER = ['CHASM'];

  function calls(title, names, values) {
    const got = names.map((n, i) => [n, values[i]]).filter(([, v]) => !blank(v)), missing = names.filter((_, i) => blank(values[i]));
    const words = v => { const s = String(v).replace(/_/g, ' '); return s[0].toUpperCase() + s.slice(1); };
    return `<h3>${title}</h3>` + (got.length ? `<ul class="calls">${got.map(([n, v]) => `<li><span>${esc(n)}</span><span class="call ${callClass(v)}">${esc(words(v))}</span></li>`).join('')}</ul>` : '')
      + (missing.length ? `<p class="quiet" style="margin:0 0 16px;max-width:80ch">${got.length ? 'No score from ' + missing.map(esc).join(', ') + '.' : 'No scores for this variant.'}</p>` : '');
  }

  function variants() {
    const el = $('#variants'), data = json('variant-data');
    if (!el || !data) return;
    const { sample, online, rows: list } = data;
    const F = { start: 0, end: 1, ref: 2, alt: 3, gene: 4, mol: 5, ann: 6, het: 7, dis: 8, status: 9, filter: 10, refs: 11, effect: 12, pred: 13 };
    const rowOf = i => $(`tr[data-i="${i}"]`, el);
    const line = $('#line');
    const t = table(el, {
      noun: 'variants',
      filters: { disease: r => r.classList.contains('flag'), pass: r => r.dataset.pass === '1' },
      onChange: seen => $$('.stop', line).forEach(s => s.classList.toggle('dim', !seen.has(rowOf(s.dataset.i))))
    });
    const mark = i => $$('.stop', line).forEach(s => s.classList.toggle('on', s.dataset.i === String(i)));

    function open(i, scroll) {
      const row = rowOf(i), button = $('.expand', row), wasOpen = row.classList.contains('open');
      t.closeDetail(); mark(-1);
      if (wasOpen && !scroll) return;
      if (row.hidden) { $('[data-clear]')?.click(); }
      const v = list[i], p = v.slice(F.pred), refs = String(v[F.refs]).split(';').map(s => s.trim()).filter(s => /^\d+$/.test(s));
      const facts = [['Change', `m.${v[F.start]}${v[F.ref]}>${v[F.alt]}`], ['Molecule type', v[F.mol]], ['Annotation', v[F.ann]], ['Effect', v[F.effect]], ['MITOMAP disease', v[F.dis]], ['MITOMAP status', v[F.status]], ['Filter', String(v[F.filter]).replace(/;/g, ', ')]].filter(f => !blank(f[1]));
      const detail = document.createElement('tr');
      detail.className = 'detail';
      detail.id = 'detail';
      const a = PREDICTORS.length, b = a + META.length;
      detail.innerHTML = `<td colspan="${el.tHead.rows[0].cells.length}"><div class="detail-in"><dl class="facts">${facts.map(([k, x]) => `<div><dt>${k}</dt><dd>${esc(x)}</dd></div>`).join('')}</dl>${calls('Pathogenicity predictors', PREDICTORS, p.slice(0, a))}${calls('Meta-predictors', META, p.slice(a, b))}${calls('Cancer-specific predictor', CANCER, p.slice(b))}<h3>References${refs.length ? ` (${refs.length})` : ''}</h3><div class="ref-box"></div></div></td>`;
      row.after(detail);
      row.classList.add('open');
      button.setAttribute('aria-expanded', 'true');
      mark(i);
      references($('.ref-box', detail), refs, online);
      if (scroll) { row.scrollIntoView({ block: 'center' }); button.focus({ preventScroll: true }); }
    }
    el.addEventListener('click', e => { const b = e.target.closest('.expand'); if (b) open(+b.closest('tr').dataset.i); });

    if (list.length) drawLine(line, list.map((v, i) => ({
      i, pos: +v[F.start], flag: !blank(v[F.dis]),
      tip: `<b class="num">${esc(v[F.start])} ${esc(v[F.ref])} to ${esc(v[F.alt])}</b>${esc(blank(v[F.gene]) ? (inDloop(+v[F.start]) ? 'D-loop' : 'No gene symbol') : v[F.gene])}, heteroplasmy ${esc(v[F.het])}${blank(v[F.dis]) ? '' : '<br>' + esc(v[F.dis])}`
    })), i => open(+i, true));
    t.apply();

    const names = ['Position', 'End', 'Ref', 'Alt', 'Gene', 'Molecule type', 'Annotation', 'Heteroplasmy', 'MITOMAP disease', 'MITOMAP status', 'Filter', 'PubMed IDs', 'Effect', ...PREDICTORS, ...META, ...CANCER];
    exporter(document, `variants_${sample}`, () => [names, ...t.visible().map(r => list[+r.dataset.i].map(v => blank(v) ? '' : String(v)))]);
  }

  // Shared pages can ask the server for titles; local pages link straight to PubMed.
  function references(box, ids, online) {
    if (!ids.length) { box.innerHTML = '<p class="quiet">MITOMAP lists no curated references for this variant.</p>'; return; }
    const link = id => `<a href="https://pubmed.ncbi.nlm.nih.gov/${id}/" target="_blank" rel="noopener">PubMed ${id}</a>`;
    if (!online) { box.innerHTML = `<ul class="refs num">${ids.map(id => `<li>${link(id)}</li>`).join('')}</ul>`; return; }
    const ul = document.createElement('ul'), more = document.createElement('button');
    ul.className = 'refs full'; more.className = 'btn'; more.type = 'button';
    box.replaceChildren(ul, more);
    let next = 0;
    const load = async () => {
      const batch = ids.slice(next, next + 10); next += batch.length;
      more.disabled = true; more.textContent = 'Loading references';
      const items = batch.map(id => { const li = document.createElement('li'); li.innerHTML = `${link(id)}<br><span class="quiet">Loading title</span>`; ul.append(li); return li; });
      for (let i = 0; i < batch.length; i += 5) {
        await Promise.all(batch.slice(i, i + 5).map(async (id, j) => {
          const slot = $('span', items[i + j]);
          try {
            const r = await fetch('/php_backend/fetch_pubmed.php?id=' + encodeURIComponent(id));
            const d = await r.json(), e = d.data?.result?.[id];
            if (!r.ok || d.error || !e) throw new Error(d.error || r.status);
            const year = (e.pubdate || e.epubdate || '').match(/^\d{4}/)?.[0];
            items[i + j].innerHTML = `<strong>${esc(e.title || 'Untitled')}</strong><br><span class="quiet">${esc([(e.authors || []).slice(0, 6).map(x => x.name).join(', ') + ((e.authors || []).length > 6 ? ' and others' : ''), e.fulljournalname || e.source, year].filter(Boolean).join('. '))}</span><br>${link(id)}`;
          } catch { slot.textContent = 'The title could not be loaded. The PubMed link still works.'; }
        }));
        if (i + 5 < batch.length) await new Promise(r => setTimeout(r, 1000));
      }
      more.disabled = false;
      more.hidden = next >= ids.length;
      more.textContent = `Show ${Math.min(10, ids.length - next)} more`;
    };
    more.addEventListener('click', load);
    load();
  }

  /* ---------- index ---------- */
  function samples() {
    const el = $('#samples'), data = json('sample-lines');
    if (!el || !data) return;
    $$('.mini', el).forEach(m => drawMini(m, data[m.dataset.sample] || []));
    $('#line-key').innerHTML = GROUPS.map(([name, c]) => `<li><i style="--c:var(--${c})"></i>${name}</li>`).join('');
    const t = table(el, { noun: 'samples', filters: { confirmed: r => +r.dataset.confirmed > 0 } });
    exporter(el.closest('section'), 'mitogex_samples', cellRows(el, t));
  }

  /* ---------- haplogroups ---------- */
  const POPULATIONS = [['afr', 'African/African American', '#941494'], ['nfe', 'European (non-Finnish)', '#6aa5cd'], ['fin', 'European (Finnish)', '#002f6c'], ['ami', 'Amish', '#6ab8cd'], ['asj', 'Ashkenazi Jewish', '#6a8bcd'], ['mid', 'Middle Eastern', '#b5960b'], ['sas', 'South Asian', '#ff9912'], ['eas', 'East Asian', '#108c44'], ['amr', 'Latino/Admixed American', '#ed1e24'], ['oth', 'Other', '#abb9b9']];

  function haplogroups() {
    const data = json('haplogroup-data'), el = $('#haplogroup-samples');
    if (!data || !el) return;
    const t = table(el, { noun: 'samples' });
    exporter(el.closest('section'), 'mitogex_haplogroups', cellRows(el, t));
    if (!data.samples.length) return;
    const freq = {};
    data.frequencies.forEach(([cluster, pop, value]) => (freq[cluster] ??= {})[pop] = +value);
    const cluster = h => /^L[123]/.test(h) ? h.slice(0, 2) : h.slice(0, 1);
    const tally = key => { const m = new Map(); data.samples.forEach(h => m.set(key(h), (m.get(key(h)) || 0) + 1)); return [...m].sort((a, b) => b[1] - a[1] || collator.compare(a[0], b[0])); };
    const out = $('#distribution'), legend = $('#population-legend'), used = new Set();
    function draw(mode) {
      const list = tally(mode === 'clusters' ? cluster : h => h), max = list[0][1], total = data.samples.length;
      const pops = mode === 'clusters' && data.frequencies.length;
      used.clear();
      out.innerHTML = `<table class="stackable"><caption class="sr">Samples per ${mode === 'clusters' ? 'cluster' : 'haplogroup'}</caption><thead><tr><th scope="col" style="width:10%">${mode === 'clusters' ? 'Cluster' : 'Haplogroup'}</th><th scope="col" style="width:${pops ? 36 : 70}%">Samples</th><th scope="col">Share</th>${pops ? '<th scope="col" style="width:42%">Population frequencies</th>' : ''}</tr></thead><tbody>${list.map(([name, n]) => {
        const parts = POPULATIONS.map(([id, label, c]) => [id, label, c, freq[name]?.[id] || 0]).filter(p => p[3] > 0);
        parts.forEach(p => used.add(p[0]));
        const bar = parts.length ? `<div class="stack" role="img" aria-label="${esc(parts.map(p => `${p[1]} ${(p[3] * 100).toFixed(1)}%`).join(', '))}">${parts.map(p => `<i style="--v:${p[3]};--c:${p[2]}" data-tip="${esc(p[1])}, ${(p[3] * 100).toFixed(1)}%"></i>`).join('')}</div>` : '<span class="none">No frequency data</span>';
        return `<tr><th scope="row" data-l="${mode === 'clusters' ? 'Cluster' : 'Haplogroup'}"><b>${esc(name)}</b></th><td data-l="Samples"><div class="count num"><i style="--v:${n / max}"></i>${n}</div></td><td class="num" data-l="Share">${(n / total * 100).toFixed(1)}%</td>${pops ? `<td class="wide" data-l="Population frequencies">${bar}</td>` : ''}</tr>`;
      }).join('')}</tbody></table>`;
      legend.hidden = !pops;
      legend.innerHTML = POPULATIONS.filter(p => used.has(p[0])).map(p => `<li><i style="--c:${p[2]}"></i>${esc(p[1])}</li>`).join('');
    }
    tooltip(out, '[data-tip]', s => esc(s.dataset.tip));
    $$('input[name=view]').forEach(r => r.addEventListener('change', () => draw(r.value)));
    draw('clusters');
  }

  /* ---------- shell ---------- */
  function shell() {
    const rail = $('.rail');
    if (!rail) return;
    const menu = $('.menu-btn', rail), home = $('#home'), pane = $('#pane'), frame = $('iframe', pane);
    menu.addEventListener('click', () => { const open = rail.classList.toggle('open'); menu.setAttribute('aria-expanded', open); });
    const go = () => {
      const key = decodeURIComponent(location.hash.slice(1)), link = key && $$('a[data-pane]', rail).find(a => a.dataset.pane === key);
      home.hidden = !!link; pane.hidden = !link;
      $$('li a', rail).forEach(a => a.removeAttribute('aria-current'));
      (link || $('a[data-home]', rail)).setAttribute('aria-current', 'page');
      if (link) {
        $('h1', pane).textContent = link.dataset.title || link.firstChild.textContent.trim();
        $('a', pane).href = link.dataset.src;
        if (frame.getAttribute('src') !== link.dataset.src) frame.src = link.dataset.src;
      }
      rail.classList.remove('open'); menu.setAttribute('aria-expanded', 'false');
    };
    addEventListener('hashchange', go);
    go();
  }

  function start() { shell(); menus(); variants(); samples(); haplogroups(); }
  return { start, $, $$, esc, icon, json, save, note, menus, host, collator, GROUPS };
})();
if (!document.documentElement.dataset.tree) MitoGEx.start();
