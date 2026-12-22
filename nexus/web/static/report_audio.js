// 5.147.0: listen to the report, about two minutes, read by a voice on this device (assist/spoken.py writes the text).
(function () {
  'use strict';
  const A = (window.VALCOACH_FB || {}).audio, S = window.speechSynthesis;
  if (!A || !A.parts || !A.parts.length || !S || !window.SpeechSynthesisUtterance) return;
  const L = A.text, head = document.querySelector('header'); if (!head) return;
  const css = document.createElement('style');
  css.textContent = `
.raud{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:0 auto 14px;padding:10px 14px;border:1px solid var(--line,#26303c);border-radius:10px;background:var(--panel,#151a20)}
.raud button,.raud select{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:1px solid var(--line,#26303c);background:var(--panel3,#1d242c);color:inherit;cursor:pointer}
.raud button.go{background:var(--accent,#c8f135);border-color:var(--accent,#c8f135);color:var(--accent-ink,#12160a);font-weight:700}
.raud .now{flex:1 1 260px;min-width:0;font-size:13.5px;color:var(--muted,#97a3b0)}.raud .now.on{color:var(--text,#fff)}
.raud .bar{flex-basis:100%;height:4px;border-radius:2px;background:var(--panel3,#1d242c);overflow:hidden}.raud .bar i{display:block;height:100%;width:0;background:var(--accent,#c8f135)}
@media print{.raud{display:none}}`;
  document.head.appendChild(css);
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  const box = el('section', 'raud'), go = el('button', 'go', L.listen), stop = el('button', '', L.stop), sp = el('select'), now = el('span', 'now', L.hint), bar = el('div', 'bar'), fill = el('i');
  box.setAttribute('aria-label', L.label); go.type = stop.type = 'button'; stop.hidden = true; sp.setAttribute('aria-label', L.speed);
  [[0.9, '0.9×'], [1, '1×'], [1.15, '1.15×'], [1.3, '1.3×']].forEach(([v, t]) => { const o = el('option', '', t); o.value = v; sp.appendChild(o); });
  sp.value = '1'; bar.appendChild(fill); box.append(go, stop, sp, now, bar);
  const main = document.querySelector('.wrap main') || document.body; main.prepend(box);
  // a voice on this device first: some browsers' other voices send the text to a server
  function voice() {
    const all = S.getVoices(), base = A.lang.slice(0, 2), fit = v => v.lang.replace('_', '-').toLowerCase();
    const mine = all.filter(v => fit(v).startsWith(base)).sort((a, b) => (b.localService - a.localService) || ((fit(b) === A.lang.toLowerCase()) - (fit(a) === A.lang.toLowerCase())));
    return mine.find(v => v.localService) || null;
  }
  let i = 0, state = 'off', run = 0;
  function show() {
    go.textContent = state === 'on' ? L.pause : (state === 'paused' ? L.resume : L.listen);
    stop.hidden = state === 'off'; now.className = 'now' + (state === 'off' ? '' : ' on');
    now.textContent = state === 'off' ? L.hint : A.parts[i]; fill.style.width = (state === 'off' ? 0 : 100 * (i + 1) / A.parts.length) + '%';
  }
  function say() {
    if (state !== 'on') return;
    if (i >= A.parts.length) { end(); return; }
    const me = ++run, v = voice();
    if (!v && S.getVoices().length) { end(); now.textContent = L.novoice; return; }
    const u = new SpeechSynthesisUtterance(A.parts[i]);
    if (v) u.voice = v;
    u.lang = A.lang; u.rate = +sp.value;
    u.onend = () => { if (me === run && state === 'on') { i += 1; say(); } };
    u.onerror = e => { if (me === run && e.error !== 'interrupted' && e.error !== 'canceled') { end(); now.textContent = L.novoice; } };
    show(); S.speak(u);
  }
  function end() { run += 1; S.cancel(); state = 'off'; i = 0; show(); }
  // pausing starts the sentence again on resume: pause() doesn't work on every phone
  go.onclick = () => { if (state === 'on') { state = 'paused'; run += 1; S.cancel(); show(); } else { state = 'on'; S.cancel(); say(); } };
  stop.onclick = end; sp.onchange = () => { if (state === 'on') { run += 1; S.cancel(); setTimeout(say, 60); } };
  window.addEventListener('pagehide', () => S.cancel());
  S.getVoices(); show();
})();
