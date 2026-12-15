// Nexus report, opened from the web app: under every lost round, one click says what cost it. Each click is a
// label for the quality check (Coach › Quality, `nexus eval`), the same as writing "7: untraded: ..." on the
// label page, so labelling happens while reading the report.
(function () {
  'use strict';
  const C = window.VALCOACH_FB; if (!C || !C.labels_url) return;
  const marked = Object.assign({}, C.labels || {});
  const names = Object.fromEntries(C.label_kinds || []);
  const css = document.createElement('style');
  css.textContent = '.vlab{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:8px 0 4px;font:12.5px system-ui}' +
    '.vlab select,.vlab button{font:12px system-ui;padding:3px 8px;border-radius:7px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.04);color:inherit}' +
    '.vlab button{cursor:pointer}.vlab .ok{color:#7ad19a}';
  document.head.appendChild(css);
  const post = body => fetch(C.labels_url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  function draw(box, n) {
    box.textContent = '';
    const k = marked[n];
    if (k) {
      const s = document.createElement('span'); s.className = 'ok'; s.textContent = '✓ Cost the round: ' + (names[k] || k);
      const undo = document.createElement('button'); undo.type = 'button'; undo.textContent = 'Remove';
      undo.onclick = async e => { e.stopPropagation(); if ((await post({round: n, kind: ''})).ok) { delete marked[n]; draw(box, n); } };
      box.append(s, undo);
      return;
    }
    const lab = document.createElement('span'); lab.textContent = 'What cost this round?';
    const sel = document.createElement('select');
    for (const [kk, name] of C.label_kinds || []) { const o = document.createElement('option'); o.value = kk; o.textContent = name; sel.append(o); }
    const save = document.createElement('button'); save.type = 'button'; save.textContent = 'Mark';
    save.onclick = async e => { e.stopPropagation(); if ((await post({round: n, kind: sel.value})).ok) { marked[n] = sel.value; draw(box, n); } };
    sel.onclick = e => e.stopPropagation();
    box.append(lab, sel, save);
  }
  document.querySelectorAll('.round[id^="r"]').forEach(r => {
    const n = +r.id.slice(1), body = r.querySelector('.rbody');
    if (!n || !body || !r.querySelector('.res.l')) return;                 // lost rounds only
    const box = document.createElement('div'); box.className = 'vlab';
    draw(box, n);
    body.prepend(box);
  });
})();
