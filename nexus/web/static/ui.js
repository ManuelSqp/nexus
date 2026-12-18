// Nexus UI extras: count-up numbers, progress bars for jobs, toasts, Ctrl+K quick search.
// Each part is switched on by a class on <body> (a-count, a-loaders, a-toasts); the search is always there.
(function () {
  'use strict';
  const body = document.body;
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const on = k => body.classList.contains('a-' + k) && !reduced;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

  // ---------------------------------------------------------------- toasts
  let box = document.getElementById('toasts');
  function toast(msg, kind) {
    if (!box) return;
    const t = document.createElement('div');
    t.className = 'vtoast ' + (kind || 'ok');
    t.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    t.textContent = msg;
    box.appendChild(t);
    requestAnimationFrame(() => t.classList.add('show'));
    setTimeout(() => { t.classList.remove('show'); setTimeout(() => t.remove(), 300); }, kind === 'error' ? 7000 : 3500);
  }
  window.nexusToast = toast;
  if (body.classList.contains('a-toasts')) {
    document.querySelectorAll('main .flash.ok').forEach(f => {
      if (f.querySelector('a, form, button')) return;           // keep boxes with links (e.g. "see what's new")
      toast(f.textContent.trim(), 'ok'); f.remove();
    });
  }

  // ---------------------------------------------------------------- count-up
  const COUNT = '.mc .val, .big3 b, .nums b, .cl b, .val, .procard .pct, .wkmap .big, [data-count]';
  if (on('count')) {
    const els = [...document.querySelectorAll(COUNT)].filter(e => e.children.length === 0 && /^\s*-?\d+([.,]\d+)?\s*(%|s)?\s*$/.test(e.textContent));
    const io = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(x => { if (x.isIntersecting) { io.unobserve(x.target); run(x.target); } })) : null;
    function run(e) {
      const txt = e.textContent.trim(), m = txt.match(/^(-?\d+)([.,](\d+))?\s*(%|s)?$/);
      if (!m) return;
      const dec = m[3] ? m[3].length : 0, target = parseFloat(txt.replace(',', '.')), suffix = m[4] || '', sep = m[2] ? m[2][0] : '.';
      const t0 = performance.now(), dur = 650;
      const step = now => {
        const p = Math.min(1, (now - t0) / dur), v = target * (1 - Math.pow(1 - p, 3));
        e.textContent = v.toFixed(dec).replace('.', sep) + suffix;
        if (p < 1) requestAnimationFrame(step); else e.textContent = txt;
      };
      requestAnimationFrame(step);
    }
    els.forEach(e => io ? io.observe(e) : run(e));
  }

  // ---------------------------------------------------------------- progress bars for running jobs
  if (body.classList.contains('a-loaders')) {
    const blocks = document.querySelectorAll('[data-key][data-state="queued"], [data-key][data-state="running"]');
    blocks.forEach(b => {
      const pre = b.querySelector('pre.log');
      const bar = document.createElement('div');
      bar.className = 'jobbar';
      bar.innerHTML = '<div class="jb-track"><i></i></div><div class="jb-step small"></div>';
      const fill = bar.querySelector('i'), stepEl = bar.querySelector('.jb-step');
      const logLine = b.querySelector('.log:not(pre)');
      (pre || logLine || b.lastChild).parentNode.insertBefore(bar, pre || logLine || null);
      if (pre) {                                   // the raw log goes behind "show log"
        const d = document.createElement('details'); d.className = 'jb-log';
        d.innerHTML = '<summary class="small">show log</summary>';
        pre.parentNode.insertBefore(d, pre); d.appendChild(pre);
      }
      const update = () => {
        const src = pre ? pre.textContent : (logLine ? logLine.textContent : '');
        const lines = src.split('\n').map(x => x.trim()).filter(Boolean);
        const last = lines[lines.length - 1] || 'Waiting for a free worker …';
        let frac = null;
        for (let i = lines.length - 1; i >= 0; i--) {
          const m = lines[i].match(/\((\d+)\s*\/\s*(\d+)\)/) || lines[i].match(/(\d+)\s*\/\s*(\d+)/);
          if (m && +m[2] > 0) { frac = Math.min(1, (+m[1] - 0.5) / +m[2]); break; }
        }
        bar.classList.toggle('indet', frac === null);
        if (frac !== null) fill.style.width = (frac * 100).toFixed(0) + '%';
        stepEl.textContent = last.replace(/^[·•✓]\s*/, '');
      };
      update();
      if (pre || logLine) new MutationObserver(update).observe(pre || logLine, {childList: true, characterData: true, subtree: true});
    });
  }

  // ---------------------------------------------------------------- Ctrl+K quick search
  let pal = null, items = null, sel = 0, shown = [];
  async function load() {
    if (items) return items;
    try { const r = await fetch(body.dataset.search, {headers: {'Accept': 'application/json'}}); items = r.ok ? await r.json() : []; }
    catch (e) { items = []; }
    return items;
  }
  function score(it, q) {
    const hay = (it.label + ' ' + (it.sub || '') + ' ' + (it.kind || '')).toLowerCase();
    let s = 0;
    for (const w of q.toLowerCase().split(/\s+/).filter(Boolean)) {
      const i = hay.indexOf(w);
      if (i < 0) return -1;
      s += i === 0 ? 3 : (hay[i - 1] === ' ' ? 2 : 1);
    }
    return s;
  }
  function render(q) {
    const list = pal.querySelector('ul');
    shown = (q ? items.map(it => [score(it, q), it]).filter(x => x[0] >= 0).sort((a, b) => b[0] - a[0]).map(x => x[1]) : items).slice(0, 40);
    sel = Math.min(sel, Math.max(0, shown.length - 1));
    list.innerHTML = shown.map((it, i) => `<li role="option" id="cmdk-${i}" aria-selected="${i === sel}" data-i="${i}"><span class="k">${esc(it.kind)}</span><span class="l">${esc(it.label)}</span><span class="s">${esc(it.sub || '')}</span></li>`).join('')
      || '<li class="none">Nothing found</li>';
    pal.querySelector('input').setAttribute('aria-activedescendant', shown.length ? 'cmdk-' + sel : '');
    const cur = list.querySelector('[aria-selected="true"]'); if (cur) cur.scrollIntoView({block: 'nearest'});
  }
  function go(i) { const it = shown[i]; if (it) location.href = it.url; }
  async function open() {
    if (!body.dataset.search) return;
    if (!pal) {
      pal = document.createElement('div');
      pal.className = 'cmdk'; pal.hidden = true;
      pal.innerHTML = '<div class="cmdk-box" role="dialog" aria-modal="true" aria-label="Quick search"><input type="text" role="combobox" aria-expanded="true" aria-controls="cmdk-list" placeholder="Jump to a player, team, map, draft, strat …" autocomplete="off"><ul id="cmdk-list" role="listbox"></ul><div class="cmdk-foot small">↑↓ choose · Enter open · Esc close</div></div>';
      document.body.appendChild(pal);
      const inp = pal.querySelector('input');
      inp.addEventListener('input', () => { sel = 0; render(inp.value); });
      inp.addEventListener('keydown', e => {
        if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(shown.length - 1, sel + 1); render(inp.value); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, sel - 1); render(inp.value); }
        else if (e.key === 'Enter') { e.preventDefault(); go(sel); }
        else if (e.key === 'Escape') { close(); }
      });
      pal.addEventListener('click', e => { const li = e.target.closest('li[data-i]'); if (li) go(+li.dataset.i); else if (e.target === pal) close(); });
    }
    pal.hidden = false;
    await load();
    const inp = pal.querySelector('input'); inp.value = ''; sel = 0; render(''); inp.focus();
  }
  function close() { if (pal) pal.hidden = true; }
  window.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); pal && !pal.hidden ? close() : open(); }
    else if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !document.activeElement.isContentEditable) {
      if (document.getElementById('strat') || document.getElementById('dr-slots')) return;    // editors use their own keys
      e.preventDefault(); open();
    }
  });
  document.querySelectorAll('[data-cmdk]').forEach(b => b.addEventListener('click', open));
})();

// Menu at the top: shrink the bar step by step until everything fits (long names, longer labels in German,
// more menu entries). Measured, so it works for any width and any content.
(function () {
  const body = document.body;
  if (!body.classList.contains('nav-top')) return;
  const bar = document.getElementById('side'), nav = bar && bar.querySelector('.side-nav');
  if (!bar || !nav) return;
  const STEPS = 8;
  body.classList.add('fitjs');
  const over = () => nav.scrollWidth > nav.clientWidth + 1 || bar.scrollWidth > bar.clientWidth + 1;
  function fit() {
    if (window.innerWidth <= 900) return;        // phones: the drawer
    for (let i = 1; i <= STEPS; i++) body.classList.remove('fit' + i);
    for (let i = 1; i <= STEPS && over(); i++) body.classList.add('fit' + i);
  }
  let t = null;
  window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(fit, 80); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  new MutationObserver(() => { clearTimeout(t); t = setTimeout(fit, 80); }).observe(nav, {childList: true, subtree: true, characterData: true});
  fit();
})();


// Explanations (4.13): any element with data-tip="..." shows it in a popup right away on hover or keyboard
// focus, and on tap / click on touch screens (the browser's own title tooltips are slow and don't show
// everywhere, e.g. in the Windows app).
(function () {
  let tip = null, owner = null;
  function hide() { if (tip) tip.remove(); tip = null; owner = null; }
  function show(el) {
    if (owner === el) return;
    hide();
    const text = el.getAttribute('data-tip');
    if (!text) return;
    owner = el;
    tip = document.createElement('div');
    tip.className = 'tip-pop';
    tip.setAttribute('role', 'tooltip');
    tip.textContent = text;
    document.body.appendChild(tip);
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    let left = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), window.innerWidth - w - 8);
    let top = r.top - h - 8;
    if (top < 8) top = r.bottom + 8;
    tip.style.left = (left + window.scrollX) + 'px';
    tip.style.top = (top + window.scrollY) + 'px';
  }
  const find = e => e.target.closest && e.target.closest('[data-tip]');
  document.addEventListener('mouseover', e => { const el = find(e); if (el) show(el); });
  document.addEventListener('mouseout', e => { const el = find(e); if (el && !el.contains(e.relatedTarget)) hide(); });
  document.addEventListener('focusin', e => { const el = find(e); if (el) show(el); });
  document.addEventListener('focusout', hide);
  document.addEventListener('click', e => { const el = find(e); if (el) { if (owner === el && e.pointerType !== 'mouse') hide(); else show(el); } else hide(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, {passive: true});
})();

// Keyboard shortcuts (5.1): g then a letter opens a page of the team and player in view, ? lists them.
// Off on pages that use letters themselves (strat editor, drills, trainer, 3D maps, replays, match screen, quiz).
(function () {
  const src = document.getElementById('kbmap');
  if (!src) return;
  // The addresses are built here from fixed paths and the two numeric ids, never taken from the page (5.1, CodeQL)
  const num = v => { const n = parseInt(v, 10); return Number.isInteger(n) && n > 0 ? n : 0; };
  const pid = num(src.dataset.pid), tid = num(src.dataset.tid);
  const PATHS = {
    h: () => '/', i: () => '/inbox', r: () => '/recording-check',
    t: () => pid && `/profiles/${pid}/today`, m: () => pid && `/profiles/${pid}`, s: () => pid && `/profiles/${pid}/stats`,
    a: () => pid && `/profiles/${pid}/trainer`, c: () => pid && `/profiles/${pid}/ask`,
    w: () => tid && `/teams/${tid}/premier`, v: () => tid && `/teams/${tid}/premier/availability`,
    b: () => tid && `/teams/${tid}/strats`, e: () => tid && `/teams/${tid}/review-evening`,
  };
  let map = [];
  try { map = (JSON.parse(src.textContent) || []).filter(([k]) => PATHS[k] && PATHS[k]()); } catch (e) { return; }
  const OWN = 'script[src*="strat.js"],script[src*="drill.js"],script[src*="trainer.js"],script[src*="map3d.js"],script[src*="replay.js"],' +
              'script[src*="vodreview.js"],script[src*="callouts.js"],script[src*="evening.js"],.qo,[data-own-keys]';
  const own = () => !!document.querySelector(OWN);
  const typing = () => { const a = document.activeElement; return a && (/INPUT|TEXTAREA|SELECT/.test(a.tagName) || a.isContentEditable); };
  let pending = 0, help = null;
  function showHelp() {
    if (help) { help.remove(); help = null; return; }
    help = document.createElement('div');
    help.className = 'kbhelp';
    const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
    const rows = map.map(([k, label]) => `<li><span><kbd>g</kbd> <kbd>${esc(k)}</kbd></span><span>${esc(label)}</span></li>`).join('');
    help.innerHTML = `<div class="kbhelp-box" role="dialog" aria-modal="true" aria-label="Keyboard shortcuts"><h2>Keyboard shortcuts</h2>
      <ul>${rows}<li><span><kbd>/</kbd> <kbd>Ctrl</kbd> <kbd>K</kbd></span><span>Search</span></li><li><span><kbd>?</kbd></span><span>This list</span></li>
      <li><span><kbd>Esc</kbd></span><span>Close</span></li></ul>
      <p class="small muted">Pages with their own keys (the strat editor, drills, the aim trainer, 3D maps, replays, the match screen, quizzes) keep them; there these are off.</p></div>`;
    help.addEventListener('click', e => { if (e.target === help) showHelp(); });
    document.body.appendChild(help);
  }
  window.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey || typing()) return;
    if (e.key === 'Escape' && help) { showHelp(); return; }
    if (own()) return;
    if (e.key === '?') { e.preventDefault(); showHelp(); return; }
    if (e.key === 'g' && !pending) { pending = Date.now(); return; }
    if (pending) {
      const fresh = Date.now() - pending < 1500;
      pending = 0;
      const k = e.key.toLowerCase();
      const to = fresh && map.some(([x]) => x === k) ? PATHS[k]() : '';
      if (to) { e.preventDefault(); location.assign(to); }
    }
  });
})();

// 5.40: every form control has a name screen readers read out: a <label> in the same .field (or right before the
// control) is tied to it (for/id); a control with no label at all takes its placeholder or title
(function () {
  function tieLabels(root) {
    root.querySelectorAll('label:not([for])').forEach(l => {
      if (l.querySelector('input,select,textarea')) return;
      let c = null;
      const field = l.closest('.field');
      if (field) c = field.querySelector('input:not([type=hidden]),select,textarea');
      if (!c) { const n = l.nextElementSibling; if (n && n.matches('input:not([type=hidden]),select,textarea')) c = n; }
      if (!c || (c.labels && c.labels.length)) return;
      if (!c.id) c.id = 'f-' + Math.random().toString(36).slice(2, 10);
      l.htmlFor = c.id;
    });
    root.querySelectorAll('select:not([aria-label]),input:not([type=hidden]):not([aria-label]),textarea:not([aria-label])').forEach(c => {
      if (c.labels && c.labels.length) return;
      const t = c.getAttribute('placeholder') || c.getAttribute('title');
      if (t) c.setAttribute('aria-label', t);
    });
  }
  window.nexusTieLabels = tieLabels;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => tieLabels(document));
  else tieLabels(document);
})();

// 5.132.0: "last online": 12 min ago / 3 h ago / yesterday 21:14 / 4 days ago / 28.10.2026 (de.json has each pattern)
window.nexusLastOnline = function (ts) {
  if (!ts) return '';
  const t = new Date(ts * 1000), now = new Date(), mins = Math.max(1, Math.floor((now - t) / 60000));
  const day = d => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((day(now) - day(t)) / 86400000);
  const hm = t.toLocaleTimeString('de-CH', {hour: '2-digit', minute: '2-digit'});
  if (mins < 60) return `${mins} min ago`;
  if (days === 0) return `${Math.floor(mins / 60)} h ago`;
  if (days === 1) return `yesterday ${hm}`;
  if (days < 7) return `${days} days ago`;
  return t.toLocaleDateString('de-CH', {day: '2-digit', month: '2-digit', year: 'numeric'});
};

// 5.42: who's online (web/online.py): the count in the menu, the list on a click. Asks every minute while the page is
// in front, which also keeps you counted as online; a hidden tab doesn't ask.
(function () {
  const btn = document.getElementById('online-btn'), pop = document.getElementById('online-pop'), n = document.getElementById('online-n');
  if (!btn || !pop || !n) return;
  let data = null;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  function draw() {
    if (!data) return;
    n.textContent = String(data.n);
    pop.innerHTML = data.people.map(p => `<div class="op"><span class="odot" aria-hidden="true"></span><span><b>${esc(p.name)}</b>${p.you ? ' <span class="muted">(you)</span>' : ''}${p.playing ? ' 🎮' : ''}${p.hidden ? `<small>${esc('Hidden from the others (Account)')}</small>` : (p.teams.length ? `<small>${esc(p.teams.join(', '))}</small>` : '')}</span>${p.compare ? `<a class="op-cmp" href="${esc(p.compare)}">${esc('Compare')}</a>` : ''}</div>`).join('')
      + `<div class="op-note">${esc('Online: Nexus open in the last ' + data.minutes + ' minutes.')}</div>`
      + ((data.recent || []).length ? `<div class="op-head">${esc('Last online')}</div>` + data.recent.map(p => `<div class="op off"><span class="odot" aria-hidden="true"></span><span><b>${esc(p.name)}</b><small><span>${esc(window.nexusLastOnline(p.seen))}</span>${p.teams.length ? ` · <span translate="no">${esc(p.teams.join(', '))}</span>` : ''}</small></span></div>`).join('') : '');
    pop.querySelectorAll('b, small').forEach(el => el.setAttribute('translate', el.tagName === 'B' ? 'no' : 'yes'));
  }
  async function load() {
    if (document.visibilityState !== 'visible') return;
    try {
      const r = await fetch('/api/online', {credentials: 'same-origin', headers: {Accept: 'application/json'}});
      if (r.ok) { data = await r.json(); draw(); }
    } catch (e) {}
  }
  function close() { pop.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
  btn.addEventListener('click', e => {
    e.stopPropagation();
    if (pop.hidden) { pop.hidden = false; btn.setAttribute('aria-expanded', 'true'); load(); } else close();
  });
  document.addEventListener('click', e => { if (!pop.hidden && !pop.contains(e.target)) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !pop.hidden) { close(); btn.focus(); } });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') load(); });
  load();
  setInterval(load, 60000);
})();

// 5.46: on team pages, who of the team is online (green) and "Review now?" for the ones who are
(function () {
  const box = document.getElementById('team-online');
  if (!box) return;
  const tid = box.dataset.tid;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  async function load() {
    if (document.visibilityState !== 'visible') return;
    try {
      const r = await fetch(`/api/teams/${tid}/online`, {credentials: 'same-origin'});
      if (!r.ok) return;
      const d = await r.json();
      const others = d.people.filter(p => p.online && !p.you).length;
      const pl = d.plan;                                   // 5.51: a review planned for later today
      box.innerHTML = d.people.map(p => `<span class="tp${p.online ? ' on' : ''}" title="${esc(p.online ? 'online' : 'offline')}"><span class="odot" aria-hidden="true"></span><span translate="no">${esc(p.name)}</span>${p.plays && p.plays !== p.name ? ` <span class="muted" translate="no">(${esc(p.plays)})</span>` : ''}${p.you ? ' <span class="muted">(you)</span>' : ''}${!p.online && p.seen ? ` <span class="tp-seen" title="${esc('Last online')}">${esc(window.nexusLastOnline(p.seen))}</span>` : ''}${p.compare ? ` <a class="tp-cmp" href="${esc(p.compare)}" title="Compare with you">${esc('Compare')}</a>` : ''}${p.playing ? ` <span class="tp-game" title="${p.match_at ? 'In a match since ' + new Date(p.match_at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}) : 'VALORANT is running'}">🎮${p.match_at ? ' ' + new Date(p.match_at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}) : ''}</span>` : ''}</span>`).join('')
        + (others ? ` <button type="button" class="btn sm ghost" id="review-now">Review now?</button>` : '')
        + (pl ? ` <span class="tp-plan"><b>Review at ${esc(pl.time)}</b> <span class="muted">${pl.yes.length} yes${pl.no.length ? ` · ${pl.no.length} no` : ''}</span>
              <button type="button" class="btn sm ${pl.mine === 'yes' ? 'primary' : 'ghost'}" data-ans="yes">Yes</button><button type="button" class="btn sm ${pl.mine === 'no' ? 'primary' : 'ghost'}" data-ans="no">No</button></span>`
              : ` <span class="tp-plan"><input type="time" id="review-at-t" value="21:00" aria-label="Review at"><button type="button" class="btn sm ghost" id="review-at">Plan a review</button></span>`);
      const post = async (url, body) => {
        try {
          const r = await fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
          const x = await r.json();
          if (!r.ok) window.nexusToast && window.nexusToast(x.error || 'Not sent', 'error');
        } catch (e) {}
        load();
      };
      box.querySelectorAll('[data-ans]').forEach(b => b.addEventListener('click', () => post(`/api/teams/${tid}/review-at/answer`, {answer: b.dataset.ans})));
      const ra = document.getElementById('review-at');
      if (ra) ra.addEventListener('click', () => post(`/api/teams/${tid}/review-at`, {time: document.getElementById('review-at-t').value}));
      box.hidden = d.people.length < 2;
      const b = document.getElementById('review-now');
      if (b) b.addEventListener('click', async () => {
        b.disabled = true;
        try {
          const r2 = await fetch(`/api/teams/${tid}/review-now`, {method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json'}, body: '{}'});
          const x = await r2.json();
          window.nexusToast && window.nexusToast(r2.ok ? `Asked ${x.sent} online` + (x.discord ? ' and Discord' : '') : (x.error || 'Not sent'), r2.ok ? '' : 'error');
        } catch (e) {}
      });
    } catch (e) {}
  }
  load();
  setInterval(load, 60000);
})();


// 5.84: practice offline. Pages that save results (the aim trainer, the callouts quiz) send through nxSend: without a
// connection the result waits on this device (localStorage) and goes out by itself when you're back online.
(function () {
  const KEY = 'nx-outbox';
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } };
  const write = q => { try { localStorage.setItem(KEY, JSON.stringify(q.slice(-200))); } catch (e) {} };
  window.nxSend = async function (url, body) {
    try {
      return await fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    } catch (e) {
      const q = read(); q.push({url, body: Object.assign({offline_at: Date.now()}, body)}); write(q);
      return {ok: false, offline: true, json: async () => ({error: (window.vcT ? vcT('No connection: saved on this device, it goes out when you\'re back online.') : 'Saved on this device.')})};
    }
  };
  async function flush() {
    let q = read();
    if (!q.length || !navigator.onLine) return;
    const left = [];
    for (const x of q) {
      try {
        const r = await fetch(x.url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(x.body)});
        if (r.status >= 500) left.push(x);                // the server had a problem: try again later; 4xx: drop it
      } catch (e) { left.push(x); }
    }
    write(left);
  }
  window.addEventListener('online', flush);
  window.addEventListener('load', () => setTimeout(flush, 1500));
})();


// feedback box: closes on a click outside or Escape, focuses the text when opened
(function () {
  document.querySelectorAll('[data-fb]').forEach(d => {
    d.addEventListener('toggle', () => { if (d.open && !d.classList.contains('help-box')) { const t = d.querySelector('textarea'); if (t) setTimeout(() => t.focus(), 0); } });
  });
  document.addEventListener('click', e => {
    document.querySelectorAll('[data-fb][open]').forEach(d => { if (!d.contains(e.target)) d.open = false; });
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') document.querySelectorAll('[data-fb][open]').forEach(d => { d.open = false; });
  });
})();
