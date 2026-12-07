// Replay page (4.44; 4.49: controlled like the game's own replays). A match's replay inside the 3D map (map3d.js),
// round by round. Two camera modes, switched with V: Player (through a player's eyes; 1–0 or a click on his
// portrait picks him, left/right click on the view the next/previous one) and Free camera (WASD, Space/E up,
// Ctrl/Q down, Shift faster, drag to look, the wheel moves forward). P plays (Space too in player view; 4.50: the
// agents are animated and hold their guns, dead ones lie where they fell), ← → jump 5 s, , . change the round, T hides
// the controls, N opens the Combat Report (kills with callouts and who saw whom first, your deaths with the
// sightline, the utility check, the team's comments, kept per match for the whole team: web/replayview.py).
(function () {
  'use strict';
  const C = window.NEXUS_MAP3D;
  if (!C || !C.replay) return;
  const $ = id => document.getElementById(id);
  const T = s => (window.vcT ? window.vcT(s) : s);
  const A11 = window.NX3D || {col: (n, f) => f, scale: 1};     // 5.69: colour-blind colours, bigger labels
  const OURS = A11.col('us', '#3ee6c1'), THEIRS = A11.col('them', '#ff5d6c'), SPIKE = '#ffd166';
  const S = {round: null, d: null, t: 0, playing: false, speed: 1, mode: 'free', follow: null, names: true, util: true,
             comments: [], loading: 0, ui: true, report: false, tab: 'round', sight: null,
             cam: {x: 0, y: 40, z: 0, yaw: 0, pitch: -1.1}, keys: new Set()};
  const P = C.players, byI = {};
  P.forEach(p => { byI[p.i] = p; });
  const me = P.find(p => p.me) || P.find(p => p.ours) || P[0];
  S.follow = me ? me.i : null;
  // the order of the keys 1–0 and of the portraits: your team, then the enemy
  const ORDER = [...P.filter(p => p.ours), ...P.filter(p => !p.ours)];
  const col = p => (p && p.ours ? OURS : THEIRS);
  const fmt = t => { t = Math.max(0, t); const m = Math.floor(t / 60), s = Math.floor(t % 60); return `${m}:${String(s).padStart(2, '0')}`; };
  const short = a => String(a || '?').replace(/[^A-Za-z/]/g, '').slice(0, 3);

  // ------------------------------------------------------------------------------------------ data
  async function loadRound(i, t0 = 0) {
    const tok = ++S.loading;
    S.playing = false; syncPlay(); S.sight = null;
    $('rv-msg').hidden = false; $('rv-msg').textContent = T('Loading the round…');
    try {
      const r = await fetch(`${C.round_api}${i}?pid=${C.pid}`, {credentials: 'same-origin'});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
      if (tok !== S.loading) return;
      prep(d);
      S.round = i; S.d = d; S.t = Math.min(t0, d.end);
      $('rv-time').max = String(d.end); $('rv-end').textContent = fmt(d.end);
      document.querySelectorAll('#rv-rounds [data-r]').forEach(b => b.classList.toggle('on', +b.dataset.r === i));
      $('rv-msg').hidden = true;
      feed(); marks(); deaths(); comments(); score(); ui(true);
      try { const w = new URLSearchParams(location.search).get('watch'); history.replaceState(null, '', `?round=${i}` + (w ? `&watch=${encodeURIComponent(w)}` : '')); } catch (e) {}
    } catch (e) { $('rv-msg').textContent = e.message; }
  }
  const NM = window.NexusMotion;           // 4.51: shared with the aim drills (motion.js)
  const at = NM.at;                       // [x, y, z, yaw] at time t (between two samples), or null
  const deadAt = i => { const k = S.d && S.d.kills.find(k => k.victim === i); return k ? k.t : Infinity; };
  // 4.53.1: a player can live again in a round (Clove's ult, Sage's resurrection): S.d.lives[i] = [[from, to], …]
  // (round seconds); without it he's alive until his first death
  const livesOf = i => (S.d && S.d.lives && S.d.lives[i]) || null;
  function aliveAt(i, t) {
    const L = livesOf(i);
    return L ? L.some(([a, b]) => t >= a && t <= b) : t <= deadAt(i);
  }
  function lastAlive(i, t) {                // the time to take his place from: now, or when he died last
    const L = livesOf(i);
    if (!L) return Math.min(t, deadAt(i));
    let best = null;
    for (const [a, b] of L) { if (t >= a && t <= b) return t; if (b <= t) best = b; }
    return best === null ? t : best;
  }
  const deathOf = (i, t) => {               // the kill he died of last, at t
    let best = null;
    for (const k of (S.d ? S.d.kills : [])) if (k.victim === i && k.t <= t && (!best || k.t > best.t)) best = k;
    return best;
  };

  // ------------------------------------------------------------------------------------------ the clock and the camera
  const FLY = 9, FAST = 3, LOOK = 0.0045;
  function tick(dt) {
    if (!S.d) return;
    if (S.playing) {
      S.t += dt * S.speed;
      if (S.t >= S.d.end) { S.t = S.d.end; S.playing = false; syncPlay(); }
      ui();
    }
    if (S.mode === 'free') fly(dt);
    camera();
  }
  function fly(dt) {                    // the free camera: WASD along the view, Space/E up, Ctrl/Q down
    const k = S.keys, c = S.cam, v = FLY * (k.has('ShiftLeft') || k.has('ShiftRight') ? FAST : 1) * dt;
    const fx = Math.sin(c.yaw) * Math.cos(c.pitch), fy = Math.sin(c.pitch), fz = -Math.cos(c.yaw) * Math.cos(c.pitch);
    const rx = Math.cos(c.yaw), rz = Math.sin(c.yaw);
    const f = (k.has('KeyW') ? 1 : 0) - (k.has('KeyS') ? 1 : 0), r = (k.has('KeyD') ? 1 : 0) - (k.has('KeyA') ? 1 : 0);
    const u = (k.has('KeyE') || k.has('Space') ? 1 : 0) - (k.has('KeyQ') || k.has('ControlLeft') || k.has('ControlRight') ? 1 : 0);
    c.x += (fx * f + rx * r) * v; c.y += (fy * f + u) * v; c.z += (fz * f + rz * r) * v;
  }
  function bounds() {
    const M = window.nexusMap3D.map();
    if (!M || !M.cells || !M.cells.length) return null;
    if (M._b) return M._b;
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, y = 0;
    for (const c of M.cells) { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); z0 = Math.min(z0, c[1]); z1 = Math.max(z1, c[1]); y += c[2]; }
    M._b = {x: (x0 + x1 + 1) / 2 * M.cell, z: (z0 + z1 + 1) / 2 * M.cell, w: (x1 - x0 + 1) * M.cell, h: (z1 - z0 + 1) * M.cell, y: y / M.cells.length};
    return M._b;
  }
  const EYE = 1.6;                      // map3d.js puts the eyes this far above the position it's given
  function camera() {
    const V = window.nexusMap3D;
    if (S.mode === 'player' && S.d) {
      const p = at(S.d.paths[S.follow], lastAlive(S.follow, S.t));
      if (p) V.view({x: p[0], y: p[1], z: p[2], yaw: p[3], pitch: 0, fly: true});
    } else {
      const c = S.cam;
      V.view({x: c.x, y: c.y - EYE, z: c.z, yaw: c.yaw, pitch: c.pitch, fly: true});
    }
  }
  function overview() {                 // the free camera's first place: above the map, looking down at it
    const b = bounds(); if (!b) return;
    Object.assign(S.cam, {x: b.x, y: b.y + Math.max(b.w, b.h) * 0.62, z: b.z + Math.max(b.w, b.h) * 0.42, yaw: 0, pitch: -0.95});
  }
  function behind(i) {                  // the free camera a few metres behind and above a player
    const p = S.d && at(S.d.paths[i], lastAlive(i, S.t));
    if (!p) return;
    Object.assign(S.cam, {x: p[0] - Math.sin(p[3]) * 6, y: p[1] + 5, z: p[2] + Math.cos(p[3]) * 6, yaw: p[3], pitch: -0.45});
  }

  // ------------------------------------------------------------------------------------------ utility shapes (4.45)
  const live = NM.live, R_UTIL = NM.R_UTIL, hex = NM.hex;
  const utilColor = u => NM.utilColor(u, C.util_col);
  function objects() {                     // 3D utility for map3d.js (the walls hide them); 4.55: the puffs of moves
    if (!S.d) return [];
    const out = S.util ? NM.utilObjects(S.d.util, S.t, C.util_col) : [];
    return out.concat(NM.moveObjects(S.d._fx, S.t));
  }
  function drawUtil(g, project, u, dpr) {    // the agent's name over his utility (the shapes are 3D now)
    if (!S.names || !u.agent) return;
    const y = u.y !== null ? u.y : 0;
    const s = project(u.x, y + (u.type === 'smoke' ? R_UTIL.smoke * 0.95 + 2.6 : 2.2), u.z);
    if (!s) return;
    g.font = `600 ${Math.round(10.5 * dpr * A11.scale)}px system-ui, sans-serif`; g.textAlign = 'center';
    g.lineWidth = 3 * dpr; g.strokeStyle = 'rgba(0,0,0,.7)'; g.strokeText(u.agent, s.x, s.y);
    g.fillStyle = '#fff'; g.fillText(u.agent, s.x, s.y);
  }

  // ------------------------------------------------------------------------------------------ 4.48: agent models
  const rgb = h => hex(h);
  function models() {                      // the players as their agents (map3d.js draws them; walls hide them)
    if (!S.d || !C.agents) return [];
    const out = [];
    for (const [i, path] of Object.entries(S.d.paths)) {
      const pl = byI[i], url = C.agents[pl.agent];
      if (!url) continue;
      const c = rgb(col(pl)).map(c => c * 0.85 + 0.1);
      if (!aliveAt(+i, S.t)) {                  // 4.50: the body stays where he fell until the round is over
        if (S.mode === 'player' && +i === S.follow) continue;      // (not under the camera of his own eyes)
        const b = body(+i, path);
        if (b) out.push({key: +i, url, col: c.map(v => v * 0.7), ...b});
        continue;
      }
      if (S.mode === 'player' && +i === S.follow) continue;
      const p = at(path, S.t); if (!p) continue;
      const o = {key: +i, url, x: p[0], y: p[1], z: p[2], yaw: p[3], col: c};
      if (C.anims) {
        const w = weaponOf(+i, S.t), m = motion(path, S.t, p, holdFor(w));
        o.anim = m.anim; o.y += m.lift; o.gun = (C.guns && C.guns[w]) || null; o.hold = holdFor(w);
      }
      out.push(o);
    }
    return out;
  }

  // ------------------------------------------------------------------------------------------ 4.50: how they move
  // 4.50: the animations (which ones play is read from the paths: motion.js)
  const prep = d => {                       // 4.55: teleports, dashes (motion.js moves()) first: prep() needs the marks
    d._fx = NM.moves(d.paths, d.casts, i => (byI[i] ? byI[i].agent : ''));
    NM.prep(d.paths);
  };
  const motion = (path, t, p, hold = 'hold') => NM.motion(path, t, p, hold);
  function body(i, path) {                               // a dead player: where he fell and how (away from the killer)
    const k = deathOf(i, S.t);
    if (!k) return null;
    const p = at(path, Math.min(k.t, path[path.length - 1][0])) || [k.x, k.y, k.z, 0];
    const o = {x: p[0], y: p[1], z: p[2], yaw: p[3]};
    if (!C.anims) return null;                           // without animations a standing body would look alive
    const kp = k.killer !== null && k.killer !== undefined ? at(S.d.paths[k.killer], k.t) : null;
    const clip = NM.deathClip(p, kp);                    // pushed away from the killer
    o.anim = {lb: [[clip, S.t - k.t, 1]], ub: null};
    return o;
  }
  const weaponOf = (i, t) => NM.weaponAt((S.d.guns || {})[i], t);   // bought, then what he killed with
  const holdFor = NM.holdFor;                            // 4.50.1: sidearms out in front with both hands
  const headOf = p => [p[0], p[1] + 1.9, p[2]];

  // ------------------------------------------------------------------------------------------ drawing
  function draw(g, project, w, h, dpr) {
    if (!S.d) return;
    g.lineJoin = 'round';                       // no spikes on the outlined text ("M")
    const t = S.t, d = S.d;
    if (S.util) for (const u of d.util) if (live(u, t)) drawUtil(g, project, u, dpr);
    for (const k of d.kills) {
      if (k.t > t || aliveAt(k.victim, t) || deathOf(k.victim, t) !== k) continue;   // he lives again / died again
      if (window.nexusMap3D.drawnModel(k.victim)) continue;          // 4.50: his body lies there (the X stays on the radar)
      const s = project(k.x, k.y + 0.1, k.z); if (!s) continue;
      const r = 6 * dpr, v = byI[k.victim];
      g.strokeStyle = col(v); g.lineWidth = 3 * dpr;
      g.beginPath(); g.moveTo(s.x - r, s.y - r); g.lineTo(s.x + r, s.y + r); g.moveTo(s.x + r, s.y - r); g.lineTo(s.x - r, s.y + r); g.stroke();
    }
    for (const sp of d.spike) {
      if (sp.t > t || sp.kind !== 'plant') continue;
      const s = project(sp.x, sp.y + 0.3, sp.z); if (!s) continue;
      const r = 8 * dpr; g.fillStyle = SPIKE; g.strokeStyle = '#000'; g.lineWidth = 1.5 * dpr;
      g.beginPath(); g.moveTo(s.x, s.y - r); g.lineTo(s.x + r, s.y); g.lineTo(s.x, s.y + r); g.lineTo(s.x - r, s.y); g.closePath(); g.fill(); g.stroke();
    }
    g.textAlign = 'center'; g.font = `650 ${Math.round(12 * dpr * A11.scale)}px system-ui, sans-serif`;
    const list = [];
    for (const [i, path] of Object.entries(d.paths)) {
      if (!aliveAt(+i, t)) continue;
      if (S.mode === 'player' && +i === S.follow) continue;         // you're looking through his eyes
      const p = at(path, t); if (!p) continue;
      const s = project(p[0], p[1] + 0.2, p[2]); if (!s) continue;
      list.push([s, p, byI[i]]);
    }
    list.sort((a, b) => b[0].d - a[0].d);                           // far ones first
    const V = window.nexusMap3D, xray = V.opt().xray, eye = V.eye();
    for (const [s, p, pl] of list) {
      const hidden = !xray && !V.visible(eye, headOf(p)) && !V.visible(eye, [p[0], p[1] + 1.1, p[2]]);
      let top = s.y;
      if (V.drawnModel(pl.i) && s.px >= 9) {         // 4.48: drawn as his agent (close enough to see): the name above the head
        const hd = project(p[0], p[1] + 2.25, p[2]);
        if (!hd || hidden) continue;
        top = hd.y + 5 * dpr;
      } else {
        if (hidden) continue;
        const r = Math.min(16 * dpr, Math.max(5 * dpr, 0.45 * s.px));
        const f = project(p[0] + Math.sin(p[3]) * 1.4, p[1] + 0.2, p[2] - Math.cos(p[3]) * 1.4);
        if (f) { g.strokeStyle = col(pl); g.lineWidth = 2.5 * dpr; g.beginPath(); g.moveTo(s.x, s.y); g.lineTo(f.x, f.y); g.stroke(); }
        g.fillStyle = col(pl); g.strokeStyle = pl.me ? '#fff' : 'rgba(0,0,0,.7)'; g.lineWidth = (pl.me ? 2.5 : 1.5) * dpr;
        g.beginPath(); g.arc(s.x, s.y, r, 0, 2 * Math.PI); g.fill(); g.stroke();
        top = s.y - r;
      }
      if (S.names) {
        const label = `${pl.agent} · ${pl.name}`;
        g.lineWidth = 3 * dpr; g.strokeStyle = 'rgba(0,0,0,.75)'; g.strokeText(label, s.x, top - 5 * dpr);
        g.fillStyle = pl.me ? '#ffd166' : '#fff'; g.fillText(label, s.x, top - 5 * dpr);
      }
    }
  }
  function radar(g, toR, yaw, S2) {
    if (!S.d) return;
    const t = S.t, d = S.d;
    const k = toR(1, 0)[0] - toR(0, 0)[0];
    if (S.util) for (const u of d.util) {
      if (!live(u, t)) continue;
      const [x, y] = toR(u.x, u.z);
      const uc = utilColor(u);
      g.globalAlpha = 0.55; g.fillStyle = `rgb(${uc[0] * 255 | 0},${uc[1] * 255 | 0},${uc[2] * 255 | 0})`;
      g.beginPath(); g.arc(x, y, Math.max(2, (R_UTIL[u.type] || 1.5) * k), 0, 2 * Math.PI); g.fill(); g.globalAlpha = 1;
    }
    for (const kl of d.kills) {
      if (kl.t > t || aliveAt(kl.victim, t) || deathOf(kl.victim, t) !== kl) continue;
      const [x, y] = toR(kl.x, kl.z); g.strokeStyle = col(byI[kl.victim]); g.lineWidth = 2;
      g.beginPath(); g.moveTo(x - 4, y - 4); g.lineTo(x + 4, y + 4); g.moveTo(x + 4, y - 4); g.lineTo(x - 4, y + 4); g.stroke();
    }
    for (const [i, path] of Object.entries(d.paths)) {
      if (!aliveAt(+i, t)) continue;
      const p = at(path, t); if (!p) continue;
      const [x, y] = toR(p[0], p[2]), pl = byI[i];
      g.fillStyle = col(pl); g.strokeStyle = pl.me ? '#fff' : '#000'; g.lineWidth = 1.5;
      g.beginPath(); g.arc(x, y, 5, 0, 2 * Math.PI); g.fill(); g.stroke();
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.sin(p[3]) * 10, y - Math.cos(p[3]) * 10); g.strokeStyle = col(pl); g.stroke();
    }
  }

  // ------------------------------------------------------------------------------------------ the page around it
  let lastUi = 0;
  function ui(force) {
    const now = performance.now();
    if (!force && now - lastUi < 100) return;
    lastUi = now;
    const end = S.d ? S.d.end || 1 : 1, pc = Math.min(100, S.t / end * 100);
    $('rv-time').value = String(S.t); $('rv-clock').textContent = fmt(S.t); $('rv-rclock').textContent = fmt(S.t);
    $('rv-fill').style.width = pc + '%'; $('rv-head').style.left = pc + '%';
    $('rv-c-at').textContent = `${T('Round')} ${S.round + 1} · ${fmt(S.t)}`;
    teams(); pov(); feedNow();
    $('rv-where').textContent = (S.mode === 'player' ? T('Player view') : T('Free camera')) + (where() ? ' · ' + where() : '');
  }
  function where() {
    const V = window.nexusMap3D, e = V.state().me;
    return V.zoneAt ? V.zoneAt(e.x, e.y, e.z) : '';
  }
  // 4.50: the agents' portraits along the top like in the game (dead ones greyed out); the icons come from
  // /agent-icon/ (valorant-api.com, cached on the server), the agent's first letters if there's none
  const face = p => `<img src="/agent-icon/${encodeURIComponent(p.agent || '')}" alt="" draggable="false" ` +
    `onerror="this.replaceWith(document.createTextNode(this.parentNode.dataset.s || ''))">`;
  function teams() {
    for (const [id, side] of [['rv-ours', true], ['rv-theirs', false]]) {
      const box = $(id);
      if (!box.dataset.built) {
        box.innerHTML = ORDER.filter(p => p.ours === side).map(p => {
          const n = ORDER.indexOf(p) + 1;
          return `<button type="button" class="rv-a" data-p="${p.i}" data-s="${esc(short(p.agent))}" style="--c:${col(p)}" ` +
                 `title="${esc(p.agent)} · ${esc(p.name)} (${n % 10})" translate="no">${face(p)}<i></i></button>`;
        }).join('');
        box.dataset.built = '1';
      }
      for (const b of box.querySelectorAll('.rv-a')) {
        const i = +b.dataset.p;
        b.classList.toggle('dead', !aliveAt(i, S.t));
        b.classList.toggle('on', S.mode === 'player' && S.follow === i);
      }
    }
  }
  let povFor = null;
  function pov() {
    const el = $('rv-pov'), p = byI[S.follow];
    el.hidden = !(S.mode === 'player' && p && S.ui);
    if (el.hidden) return;
    const dead = !aliveAt(p.i, S.t), key = `${p.i}:${dead}`;
    if (povFor === key) return;
    povFor = key;
    el.innerHTML = `<span class="rv-a ${dead ? 'dead' : ''}" style="--c:${col(p)}" data-s="${esc(short(p.agent))}" translate="no">${face(p)}<i></i></span>` +
      `<span><b translate="no">${esc(p.name)}</b><small><span translate="no">${esc(p.agent)}</span>${dead ? ' · ' + T('dead') : ''} · ${T('click: next player')}</small></span>`;
  }
  function score() {                   // rounds won before this one
    let a = 0, b = 0;
    for (const r of C.rounds) { if (r.i >= S.round) break; if (r.won) a++; else if (r.won === false) b++; }
    $('rv-s-ours').textContent = a; $('rv-s-theirs').textContent = b;
    $('rv-rlabel').textContent = `${T('Round')} ${S.round + 1}`;
  }
  function marks() {                   // the round's events over the timeline, like the game's: kills, deaths, ults, the spike
    const d = S.d, end = d.end || 1, out = [];
    const pos = t => `left:${Math.max(0, Math.min(100, t / end * 100))}%`;
    for (const k of d.kills) {
      const v = byI[k.victim], ours = v && !v.ours;                  // an enemy died: a kill for your team
      const mine = v && v.me;
      out.push(`<button type="button" class="mk" data-t="${Math.max(0, k.t - 3)}" style="${pos(k.t)};color:${ours ? '#4ade80' : '#ff5a6a'}${mine ? ';font-size:17px' : ''}" ` +
               `title="${fmt(k.t)} ${esc(byI[k.killer] ? byI[k.killer].name : '')} → ${esc(v ? v.name : '')}">${ours ? '◆' : '▮'}</button>`);
    }
    for (const [t, i, key] of d.casts || []) {
      if (key !== 'X') continue;
      const p = byI[i];
      out.push(`<button type="button" class="mk" data-t="${Math.max(0, t - 2)}" style="${pos(t)};color:#f5c76a" title="${fmt(t)} ${esc(p ? p.agent : '')}: ${T('ultimate')}">★</button>`);
    }
    for (const sp of d.spike) {
      out.push(`<button type="button" class="mk" data-t="${Math.max(0, sp.t - 3)}" style="${pos(sp.t)};color:${SPIKE}" title="${fmt(sp.t)} ${T(sp.kind === 'plant' ? 'Spike planted' : 'Spike defused')}">⬥</button>`);
    }
    $('rv-marks').innerHTML = out.join('');
  }
  function feed() {
    const d = S.d;
    $('rv-feed').innerHTML = d.kills.map(k => {
      const a = byI[k.killer], v = byI[k.victim];
      const more = review(k);
      return `<button type="button" class="rv-k" data-t="${Math.max(0, k.t - 3)}" data-kt="${k.t}"><span class="tm">${fmt(k.t)}</span> ` +
             `<b style="color:${col(a)}" translate="no">${a ? esc(a.name) : '–'}</b> → <b style="color:${col(v)}" translate="no">${esc(v ? v.name : '')}</b>` +
             (k.weapon ? ` <span class="muted" translate="no">${esc(k.weapon)}</span>` : '') +
             (more ? `<span class="rv-why">${more}</span>` : '') + '</button>';
    }).join('') + d.spike.map(s => `<button type="button" class="rv-k" data-t="${Math.max(0, s.t - 3)}" data-kt="${s.t}"><span class="tm">${fmt(s.t)}</span> ` +
             `<b style="color:${SPIKE}">${T(s.kind === 'plant' ? 'Spike planted' : 'Spike defused')}</b>${s.site ? ' ' + esc(s.site) : ''}</button>`).join('');
    feedNow();
  }
  // 4.48: where it happened (the game's callouts) and, with line of sight, who saw whom first
  function review(k) {
    const parts = [];
    if (k.where) parts.push(`<span translate="no">${esc(k.where)}</span>`);
    const r = k.review;
    if (r) {
      if (r.unseen && r.killer_saw !== null) parts.push(`<span class="bad">${T('never saw the killer')}</span>`);
      else if (r.first === 'killer' && r.victim_saw !== null) parts.push(`<span class="bad">${T('the enemy saw him first')}</span> <span translate="no">(+${(r.killer_saw - r.victim_saw).toFixed(1)} s)</span>`);
      else if (r.first === 'victim') parts.push(`<span>${T('he saw the killer first')}</span>` + (r.killer_saw !== null ? ` <span translate="no">(+${(r.victim_saw - r.killer_saw).toFixed(1)} s)</span>` : ''));
      else if (r.first === 'same') parts.push(`<span>${T('saw each other at once')}</span>`);
      if (r.open_to > 1) parts.push(`<span class="bad">${T('open to')} <span translate="no">${r.open_to}</span></span>`);
    }
    return parts.join(' · ');
  }
  // 4.49: your deaths in this round, each with its sightline: the replay stops where the killer first had you
  function deaths() {
    const mine = S.d.kills.map((k, n) => [k, n]).filter(([k]) => byI[k.victim] && byI[k.victim].me);
    $('rv-deaths').innerHTML = mine.length ? mine.map(([k, n]) => {
      const a = byI[k.killer], r = k.review || {};
      return `<div class="rv-death"><b>${fmt(k.t)}</b> ${T('killed by')} <b style="color:${col(a)}" translate="no">${a ? esc(a.name) : '–'}</b>` +
        (k.where ? ` · <span translate="no">${esc(k.where)}</span>` : '') + `<span class="rv-why">${review(k) || ''}</span>` +
        `<div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap">` +
        (k.killer !== null && k.killer !== undefined ? `<button type="button" class="btn sm primary" data-sight="${n}">${T('Show the sightline')}</button>` : '') +
        `<button type="button" class="btn sm ghost" data-t="${Math.max(0, k.t - 3)}">${T('3 s before')}</button></div></div>`;
    }).join('') : `<p class="muted small" style="margin:0">${T('You didn\'t die in this round.')}</p>`;
  }
  function showSight(n) {
    const k = S.d.kills[n]; if (!k) return;
    const r = k.review || {}, back = r.killer_saw !== null && r.killer_saw !== undefined ? r.killer_saw : 1.5;
    S.sight = {a: k.killer, b: k.victim, until: k.t};
    S.playing = false; syncPlay();
    seek(k.t - back);
    S.mode = 'free'; behindPair(k.killer, k.victim); setMode('free');
  }
  function behindPair(a, b) {           // the free camera to the side of the line between killer and victim, looking at it
    const pa = at(S.d.paths[a], S.t), pb = at(S.d.paths[b], S.t);
    if (!pa || !pb) return;
    const mx = (pa[0] + pb[0]) / 2, mz = (pa[2] + pb[2]) / 2, dx = pb[0] - pa[0], dz = pb[2] - pa[2], L = Math.hypot(dx, dz) || 1;
    const nx = -dz / L, nz = dx / L, back = Math.max(8, L * 0.9);
    const x = mx + nx * back, z = mz + nz * back;
    Object.assign(S.cam, {x, y: Math.max(pa[1], pb[1]) + back * 0.55, z, yaw: Math.atan2(mx - x, -(mz - z)), pitch: -0.5});
  }
  function drawSight(g, project, dpr) {
    if (!S.sight || !S.d || S.t > S.sight.until + 0.3) return;
    const pa = at(S.d.paths[S.sight.a], S.t), pb = at(S.d.paths[S.sight.b], S.t);
    if (!pa || !pb) return;
    const a = project(pa[0], pa[1] + 1.55, pa[2]), b = project(pb[0], pb[1] + 1.3, pb[2]);
    if (!a || !b) return;
    const clear = window.nexusMap3D.visible([pa[0], pa[1] + 1.55, pa[2]], [pb[0], pb[1] + 1.3, pb[2]]);
    g.save(); g.lineWidth = 3 * dpr; g.strokeStyle = clear ? '#ff5a6a' : 'rgba(255,255,255,.45)';
    if (!clear) g.setLineDash([8 * dpr, 6 * dpr]);
    g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke(); g.restore();
    g.font = `650 ${Math.round(12 * dpr * A11.scale)}px system-ui, sans-serif`; g.textAlign = 'center';
    const label = clear ? T('in sight') : T('no line of sight');
    g.lineWidth = 3 * dpr; g.strokeStyle = 'rgba(0,0,0,.75)'; g.strokeText(label, (a.x + b.x) / 2, (a.y + b.y) / 2 - 8 * dpr);
    g.fillStyle = '#fff'; g.fillText(label, (a.x + b.x) / 2, (a.y + b.y) / 2 - 8 * dpr);
  }
  function feedNow() {
    document.querySelectorAll('#rv-feed .rv-k').forEach(b => b.classList.toggle('past', +b.dataset.kt <= S.t));
  }
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  function syncPlay() { $('rv-play').textContent = S.playing ? T('Pause') : T('Play'); }

  // ------------------------------------------------------------------------------------------ comments
  async function loadComments() {
    try {
      const r = await fetch(C.comments_api, {credentials: 'same-origin'});
      S.comments = (await r.json()).comments || [];
    } catch (e) { S.comments = []; }
    comments(); roundBadges();
  }
  function comments() {
    const mine = S.comments.filter(c => c.round === S.round);
    $('rv-clist').innerHTML = mine.length ? mine.map(c =>
      `<div class="rv-c"><button type="button" class="tm" data-t="${c.t}">${fmt(c.t)}</button> <b translate="no">${esc(c.user)}</b> ` +
      `<span>${esc(c.text)}</span>${c.mine ? ` <button type="button" class="rv-del" data-del="${c.id}" title="${T('Delete')}">×</button>` : ''}</div>`).join('')
      : `<p class="muted small" style="margin:0">${T('No comments on this round yet.')}</p>`;
  }
  function roundBadges() {
    document.querySelectorAll('#rv-rounds [data-r]').forEach(b => {
      const n = S.comments.filter(c => c.round === +b.dataset.r).length;
      b.classList.toggle('cm', n > 0);
    });
  }
  async function addComment() {
    const text = $('rv-c-text').value.trim();
    if (!text || S.round === null) return;
    $('rv-c-add').disabled = true;
    try {
      const r = await fetch(C.comments_api, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                                             body: JSON.stringify({round: S.round, t: S.t, text})});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
      S.comments.push(d.comment); S.comments.sort((a, b) => a.round - b.round || a.t - b.t);
      $('rv-c-text').value = ''; comments(); roundBadges();
    } catch (e) { alertLine(e.message); }
    $('rv-c-add').disabled = false;
  }
  async function delComment(id) {
    try {
      const u = C.comments_api.replace('/comments?', `/comments/${encodeURIComponent(id)}?`);
      const r = await fetch(u, {method: 'DELETE', credentials: 'same-origin'});
      if (!r.ok) throw new Error((await r.json()).error || ('HTTP ' + r.status));
      S.comments = S.comments.filter(c => c.id !== id); comments(); roundBadges();
    } catch (e) { alertLine(e.message); }
  }
  function alertLine(msg) { $('rv-c-err').textContent = msg; setTimeout(() => { $('rv-c-err').textContent = ''; }, 5000); }

  // ------------------------------------------------------------------------------------------ controls (like the game's)
  function seek(t) { if (!S.d) return; S.t = Math.max(0, Math.min(S.d.end, t)); ui(true); }
  function play() { if (!S.d) return; if (S.t >= S.d.end) S.t = 0; S.playing = !S.playing; syncPlay(); }
  function setMode(m) {
    if (m === 'free' && S.mode === 'player' && !S.sight) behind(S.follow);
    S.mode = m;
    document.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
    ui(true);
  }
  function watch(i) { if (byI[i] === undefined) return; S.follow = i; S.sight = null; setMode('player'); }
  function cycle(dir) {                  // the next / previous player still alive (all of them once everyone's dead)
    const alive = ORDER.filter(p => aliveAt(p.i, S.t));
    const list = alive.length ? alive : ORDER;
    const k = list.findIndex(p => p.i === S.follow);
    watch(list[(k + dir + list.length) % list.length].i);
  }
  function setUi(on) {
    S.ui = on;
    for (const id of ['rv-hud', 'rv-tr', 'rv-bar']) $(id).hidden = !on;
    $('m3-radar').style.visibility = on ? '' : 'hidden';
    $('rv-hint').hidden = on;
    if (!on) setReport(false);
    pov();
  }
  function setReport(on) {
    S.report = on; $('rv-report').hidden = !on;
    if (on) tab(S.tab);
  }
  function tab(name) {
    S.tab = name;
    document.querySelectorAll('[data-tab]').forEach(b => { b.classList.toggle('on', b.dataset.tab === name); b.setAttribute('aria-selected', b.dataset.tab === name); });
    document.querySelectorAll('[data-pane]').forEach(p => { p.hidden = p.dataset.pane !== name; });
  }
  const typing = e => /INPUT|TEXTAREA|SELECT/.test(e.target.tagName || '') && e.target.type !== 'checkbox' && e.target.type !== 'range';
  const FLY_KEYS = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyE', 'KeyQ', 'ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight'];
  document.addEventListener('keydown', e => {
    if (typing(e)) return;
    const c = e.code;
    // 4.50: Ctrl flies down in the free camera like in the game; the browser's own Ctrl shortcuts (save, bookmark,
    // select all…) are kept away from WASD while it's held. Ctrl+W can't be stopped outside full screen.
    if (c === 'ControlLeft' || c === 'ControlRight') { if (S.mode === 'free') S.keys.add(c); return; }
    if (e.ctrlKey && S.mode === 'free' && /^Key[WASDEQ]$/.test(c)) { e.preventDefault(); S.keys.add(c); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (FLY_KEYS.includes(c)) {
      S.keys.add(c);
      if (S.mode === 'player' && /^Key[WASDEQ]$/.test(c)) { behind(S.follow); setMode('free'); }
      return;
    }
    if (c === 'KeyP') { e.preventDefault(); play(); }                       // 4.50: P plays in both camera modes
    else if (c === 'Space') { e.preventDefault(); if (S.mode === 'free') S.keys.add(c); else play(); }   // free camera: up
    else if (c === 'ArrowRight') { e.preventDefault(); seek(S.t + 5); }
    else if (c === 'ArrowLeft') { e.preventDefault(); seek(S.t - 5); }
    else if (c === 'KeyV') setMode(S.mode === 'player' ? 'free' : 'player');
    else if (c === 'KeyT') setUi(!S.ui);
    else if (c === 'KeyN') setReport(!S.report);
    else if (c === 'Escape' && S.report) setReport(false);
    else if (/^Digit[0-9]$/.test(c)) { const n = (+c.slice(5) + 9) % 10; if (ORDER[n]) watch(ORDER[n].i); }
    else if (c === 'Period' || c === 'PageDown') { const n = C.rounds.find(r => r.i > S.round && r.has); if (n) loadRound(n.i); }
    else if (c === 'Comma' || c === 'PageUp') { const n = [...C.rounds].reverse().find(r => r.i < S.round && r.has); if (n) loadRound(n.i); }
    else if (c === 'BracketRight' || c === 'BracketLeft') {
      const sp = [...$('rv-speed').options].map(o => +o.value), k = sp.indexOf(S.speed);
      S.speed = sp[Math.max(0, Math.min(sp.length - 1, k + (c === 'BracketRight' ? 1 : -1)))]; $('rv-speed').value = String(S.speed);
    }
  });
  document.addEventListener('keyup', e => S.keys.delete(e.code));
  window.addEventListener('blur', () => S.keys.clear());

  // the mouse on the view: drag to look (free camera); in player view a click is the next player, a right click the
  // previous one; the mouse's back and forward buttons do the same in both modes. The wheel flies forward and back.
  const cv = $('m3-canvas'), stage = $('m3-stage');
  let drag = null;
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('pointerdown', e => {
    if (e.button === 3 || e.button === 4) { e.preventDefault(); cycle(e.button === 4 ? 1 : -1); return; }
    drag = {x: e.clientX, y: e.clientY, moved: 0, button: e.button, id: e.pointerId};
    try { cv.setPointerCapture(e.pointerId); } catch (err) {}
    stage.classList.add('drag');
  });
  cv.addEventListener('pointermove', e => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
    if (S.mode !== 'free' && drag.moved > 6) { behind(S.follow); setMode('free'); }
    if (S.mode === 'free') { S.cam.yaw += dx * LOOK; S.cam.pitch = Math.max(-1.55, Math.min(1.4, S.cam.pitch - dy * LOOK)); }
  });
  const up = e => {
    if (!drag || e.pointerId !== drag.id) return;
    const click = drag.moved < 6, b = drag.button;
    drag = null; stage.classList.remove('drag');
    if (click && S.mode === 'player') cycle(b === 2 ? -1 : 1);
  };
  cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
  cv.addEventListener('wheel', e => {
    e.preventDefault();
    if (S.mode !== 'free') { behind(S.follow); setMode('free'); }
    const c = S.cam, d = -Math.sign(e.deltaY) * (e.shiftKey ? 6 : 2.5);
    c.x += Math.sin(c.yaw) * Math.cos(c.pitch) * d; c.y += Math.sin(c.pitch) * d; c.z += -Math.cos(c.yaw) * Math.cos(c.pitch) * d;
  }, {passive: false});

  $('rv-play').addEventListener('click', play);
  $('rv-back').addEventListener('click', () => seek(S.t - 5));
  $('rv-fwd').addEventListener('click', () => seek(S.t + 5));
  $('rv-time').addEventListener('input', e => seek(+e.target.value));
  $('rv-speed').addEventListener('change', e => { S.speed = +e.target.value || 1; });
  $('rv-names').addEventListener('change', e => { S.names = e.target.checked; });
  $('rv-util').addEventListener('change', e => { S.util = e.target.checked; });
  document.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => setMode(b.dataset.mode)));
  document.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => tab(b.dataset.tab)));
  $('rv-report-btn').addEventListener('click', () => setReport(!S.report));
  $('rv-report-x').addEventListener('click', () => setReport(false));
  $('rv-hint').addEventListener('click', () => setUi(true));
  $('rv-full').addEventListener('click', () => {
    const el = $('rv');
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (el.requestFullscreen) el.requestFullscreen().then(() => {
      // 4.50: in full screen the page may keep Ctrl+W & co. for itself (Chrome, Edge): Ctrl is "down" in the free camera
      try { if (navigator.keyboard && navigator.keyboard.lock) navigator.keyboard.lock(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE']).catch(() => {}); } catch (err) {}
    }).catch(() => {});
  });
  $('rv-rounds').addEventListener('click', e => { const b = e.target.closest('[data-r]'); if (b && !b.disabled) loadRound(+b.dataset.r); });
  document.addEventListener('click', e => {
    const p = e.target.closest('[data-p]'); if (p) { watch(+p.dataset.p); return; }
    const sg = e.target.closest('[data-sight]'); if (sg) { showSight(+sg.dataset.sight); return; }
    const k = e.target.closest('[data-t]');
    if (k && (k.closest('#rv-feed') || k.closest('#rv-clist') || k.closest('#rv-marks') || k.closest('#rv-deaths'))) { S.sight = null; seek(+k.dataset.t); return; }
    const del = e.target.closest('[data-del]'); if (del) delComment(del.dataset.del);
  });
  $('rv-c-add').addEventListener('click', addComment);
  $('rv-c-text').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addComment(); } });
  $('rv-c-text').addEventListener('focus', () => { if (S.playing) { S.playing = false; syncPlay(); } });

  const drawAll = (g, project, w, h, dpr) => { draw(g, project, w, h, dpr); drawSight(g, project, dpr); clipFrame(); };

  // ------------------------------------------------------------------------------------------ 5.58: round clips
  // The view as a video (MediaRecorder, WebM): 8 s before the moment you're at to 4 s after, at 1×, with the camera you
  // have (player view or free). Each frame is the 3D view and the names drawn on it, plus a line with the map, round,
  // score and time; saved as a file to share.
  const CLIP_BEFORE = 8, CLIP_AFTER = 4, CLIP_W = 1280;
  const clip = {rec: null, until: 0, canvas: null, g: null, chunks: [], url: ''};
  const clipType = () => {
    if (typeof MediaRecorder === 'undefined' || !HTMLCanvasElement.prototype.captureStream) return '';
    for (const t of ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm', 'video/mp4'])
      if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) return t;
    return '';
  };
  function clipFrame() {
    if (!clip.rec) return;
    const src = $('m3-canvas'), over = $('m3-over'), c = clip.canvas, g = clip.g;
    g.drawImage(src, 0, 0, c.width, c.height);
    g.drawImage(over, 0, 0, c.width, c.height);
    const k = c.width / 1280;
    g.fillStyle = 'rgba(13,14,23,.78)'; g.fillRect(12 * k, c.height - 46 * k, 520 * k, 34 * k);
    g.font = `650 ${17 * k}px system-ui, sans-serif`; g.fillStyle = '#e8e9f2'; g.textAlign = 'left';
    g.fillText(`${C.map} · ${T('Round')} ${S.round + 1} · ${$('rv-s-ours').textContent}–${$('rv-s-theirs').textContent} · ${fmt(S.t)} · Nexus`, 22 * k, c.height - 23 * k);
    if (S.t >= clip.until || !S.playing) stopClip();
  }
  function startClip() {
    const type = clipType();
    if (!type || !S.d || clip.rec) return;
    const src = $('m3-canvas');
    const w = Math.min(CLIP_W, src.width || CLIP_W), h = Math.round(w * (src.height || 720) / (src.width || 1280) / 2) * 2;
    clip.canvas = document.createElement('canvas'); clip.canvas.width = w; clip.canvas.height = h;
    clip.g = clip.canvas.getContext('2d');
    clip.chunks = [];
    const t0 = Math.max(0, S.t - CLIP_BEFORE);
    clip.until = Math.min(S.d.end, S.t + CLIP_AFTER);
    clip.from = t0;
    S.t = t0; S.speed = 1; $('rv-speed').value = '1'; S.playing = true; syncPlay(); ui(true);
    try {
      clip.rec = new MediaRecorder(clip.canvas.captureStream(30), {mimeType: type, videoBitsPerSecond: 3e6});
    } catch (e) { clip.rec = null; $('rv-clip-msg').textContent = e.message; return; }
    clip.rec.ondataavailable = e => { if (e.data && e.data.size) clip.chunks.push(e.data); };
    clip.rec.onstop = () => {
      const blob = new Blob(clip.chunks, {type: type.split(';')[0]});
      if (clip.url) URL.revokeObjectURL(clip.url);
      clip.url = URL.createObjectURL(blob);
      const a = $('rv-clip-dl'), ext = type.includes('mp4') ? 'mp4' : 'webm';
      a.href = clip.url; a.download = `nexus-${String(C.map || 'map').toLowerCase()}-r${S.round + 1}-${fmt(clip.from).replace(':', '-')}.${ext}`;
      a.hidden = false;
      $('rv-clip-msg').textContent = `${(blob.size / 1048576).toFixed(1)} MB`;
      $('rv-clip').disabled = false;
      clip.blob = blob; clip.round = S.round; clip.t = clip.from;
      if ($('rv-clip-share')) { $('rv-clip-share').hidden = false; $('rv-clip-dcl').hidden = false; }
    };
    clip.rec.start(250);
    $('rv-clip').disabled = true; $('rv-clip-dl').hidden = true;
    $('rv-clip-msg').textContent = T('Recording…');
  }
  function stopClip() {
    const r = clip.rec; clip.rec = null;
    if (r && r.state !== 'inactive') r.stop();
    if (S.playing) { S.playing = false; syncPlay(); }
  }
  // ------------------------------------------------------------------------------------------ 5.60: watch together
  // "Watch together" makes a link; whoever opens it follows you: the round, the time, play / pause, the speed and your
  // camera (player view or free). The host sends where he is a few times a second; the others ask as often and catch
  // up when they're off by more than a moment. Untick "Follow the host" to look around on your own.
  const W = {code: new URLSearchParams(location.search).get('watch') || '', host: false, follow: true, seq: -1,
             last: '', lastAt: 0, timer: 0, busy: false, pending: null};
  const watchApi = () => `/api/replay/${C.mid}/watch${W.code ? '/' + W.code : ''}?pid=${C.pid}`;
  function stateNow() {
    const c = S.cam;
    return {round: S.round, t: +S.t.toFixed(2), playing: S.playing, speed: S.speed, mode: S.mode, follow: S.follow,
            cam: {x: +c.x.toFixed(2), y: +c.y.toFixed(2), z: +c.z.toFixed(2), yaw: +c.yaw.toFixed(3), pitch: +c.pitch.toFixed(3)}};
  }
  async function watchCall(method, body) {
    const r = await fetch(watchApi(), {method, credentials: 'same-origin', headers: body ? {'Content-Type': 'application/json'} : {},
                                       body: body ? JSON.stringify(body) : undefined});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
    return d;
  }
  function watchInfo(d) {
    const box = $('rv-watch-info'); if (!box) return;
    const link = location.origin + location.pathname + `?watch=${W.code}`;
    box.hidden = false;
    if (W.host) {
      box.innerHTML = `<span>${esc(T('You host'))}</span> · <span>${esc(d.viewers)} ${esc(T(d.viewers === 1 ? 'watching' : 'watching'))}</span>` +
        (d.names && d.names.length ? ` <span class="muted">(${d.names.map(esc).join(', ')})</span>` : '') +
        ` <button type="button" class="btn sm ghost" id="rv-watch-copy">${esc(T('Copy the link'))}</button>`;
      const b = $('rv-watch-copy');
      if (b) b.onclick = () => { try { navigator.clipboard.writeText(link); b.textContent = T('Copied'); } catch (e) { prompt(T('The link'), link); } };
    } else {
      box.innerHTML = `<span>${esc(T('Host'))}: <b translate="no">${esc(d.host)}</b></span>` +
        ` <label><input type="checkbox" id="rv-watch-follow" ${W.follow ? 'checked' : ''}> ${esc(T('Follow the host'))}</label>` +
        (d.host_idle ? ` <button type="button" class="btn sm" id="rv-watch-take">${esc(T('Host from here'))}</button>` : '');
      const f = $('rv-watch-follow'); if (f) f.onchange = e => { W.follow = e.target.checked; };
      const tk = $('rv-watch-take'); if (tk) tk.onclick = take;
    }
  }
  function apply(st) {
    if (!st || !W.follow || W.host) return;
    if (st.round !== S.round) {
      if (W.pending === st.round) return;            // already loading it
      W.pending = st.round;
      loadRound(st.round, st.t).then(() => { W.pending = null; W.seq = -1; });
      return;
    }
    if (!S.d) return;
    const off = Math.abs(st.t - S.t);
    if (off > (st.playing ? 0.75 : 0.04)) S.t = Math.max(0, Math.min(S.d.end, st.t));
    if (S.playing !== st.playing) { S.playing = st.playing; syncPlay(); }
    if (S.speed !== st.speed) { S.speed = st.speed; $('rv-speed').value = String(st.speed); }
    if (st.mode === 'player' && st.follow !== null && st.follow !== undefined) { S.follow = st.follow; if (S.mode !== 'player') setMode('player'); }
    else { if (S.mode !== 'free') setMode('free'); Object.assign(S.cam, st.cam || {}); }
    ui(true);
  }
  async function watchTick() {
    if (!W.code || W.busy) return;
    W.busy = true;
    try {
      if (W.host) {
        const st = stateNow(), js = JSON.stringify(st), now = Date.now();
        if (S.round !== null && (js !== W.last || now - W.lastAt > 3000)) {
          const d = await watchCall('POST', {state: st});
          W.last = js; W.lastAt = now;
          if (!d.you_host) { W.host = false; }
          watchInfo(d);
        }
      } else {
        const d = await watchCall('GET');
        W.host = !!d.you_host;
        if (d.seq !== W.seq || (d.state && d.state.playing)) { W.seq = d.seq; apply(d.state); }
        watchInfo(d);
      }
    } catch (e) {
      const box = $('rv-watch-info'); if (box) { box.hidden = false; box.textContent = e.message; }
      if (/ended/.test(e.message)) { clearInterval(W.timer); W.code = ''; }
    } finally { W.busy = false; }
  }
  async function startWatch() {
    try {
      const d = await fetch(`/api/replay/${C.mid}/watch?pid=${C.pid}`, {method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify(stateNow())}).then(r => r.json());
      if (!d.code) throw new Error(d.error || 'error');
      W.code = d.code; W.host = true; W.last = '';
      try { history.replaceState(null, '', `?round=${S.round}&watch=${W.code}`); } catch (e) {}
      $('rv-watch').hidden = true;
      clearInterval(W.timer); W.timer = setInterval(watchTick, 350);
      watchTick();
    } catch (e) { const box = $('rv-watch-info'); if (box) { box.hidden = false; box.textContent = e.message; } }
  }
  async function take() {
    try { const d = await watchCall('POST', {take: true, state: stateNow()}); W.host = true; watchInfo(d); } catch (e) { /* the host is back */ }
  }
  if ($('rv-watch')) {
    $('rv-watch').addEventListener('click', startWatch);
    if (W.code) { $('rv-watch').hidden = true; W.timer = setInterval(watchTick, 400); }
  }

  // 5.62: share the clip with the team (kept with the match; to Discord's #clips if ticked)
  async function shareClip() {
    if (!clip.blob) return;
    const b = $('rv-clip-share'); b.disabled = true; $('rv-clip-msg').textContent = T('Sending…');
    try {
      const q = `pid=${C.pid}&round=${clip.round}&t=${clip.t.toFixed(1)}&discord=${$('rv-clip-dc').checked ? 1 : 0}`;
      const r = await fetch(`/api/replay/${C.mid}/clips?${q}`, {method: 'POST', credentials: 'same-origin', body: clip.blob,
                                                               headers: {'Content-Type': clip.blob.type || 'video/webm'}});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
      $('rv-clip-msg').textContent = T('Shared with the team.') + (d.discord === 'ok' ? ' ' + T('Posted to Discord.') : d.discord ? ' Discord: ' + T(d.discord) : '');
      b.hidden = true; $('rv-clip-dcl').hidden = true; clip.blob = null;
      loadClips();
    } catch (e) { $('rv-clip-msg').textContent = e.message; b.disabled = false; }
  }
  async function loadClips() {
    const box = $('rv-clips'); if (!box) return;
    try {
      const d = await fetch(`/api/replay/${C.mid}/clips?pid=${C.pid}`, {credentials: 'same-origin'}).then(r => r.json());
      const cs = d.clips || [];
      box.innerHTML = cs.length ? cs.map(c => `<li><a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(T('Round'))} ${esc(c.round + 1)} · ${esc(fmt(c.t))}</a>` +
        ` <span class="muted">${esc(c.by)} · ${esc(c.mb)} MB</span> <button type="button" class="btn sm ghost" data-t="${esc(c.t)}" data-cr="${esc(c.round)}">${esc(T('Go there'))}</button>` +
        (c.mine ? ` <button type="button" class="rv-del" data-clipdel="${esc(c.id)}" aria-label="${esc(T('Delete'))}">✕</button>` : '') + '</li>').join('')
        : `<li class="muted">${esc(T('No clips shared yet: ● Clip, then Share with the team.'))}</li>`;
    } catch (e) { /* the list stays as it was */ }
  }
  document.addEventListener('click', async e => {
    const go = e.target.closest('[data-cr]');
    if (go) { const r = +go.dataset.cr, t = +go.dataset.t; if (r === S.round) seek(t); else loadRound(r, t); return; }
    const del = e.target.closest('[data-clipdel]');
    if (del) { await fetch(`/api/replay/${C.mid}/clips/${encodeURIComponent(del.dataset.clipdel)}?pid=${C.pid}`, {method: 'DELETE', credentials: 'same-origin'}); loadClips(); }
  });
  if ($('rv-clip-share')) $('rv-clip-share').addEventListener('click', shareClip);
  loadClips();

  if ($('rv-clip')) {
    if (!clipType()) { $('rv-clip').disabled = true; $('rv-clip').title = T('This browser can\'t record video (MediaRecorder).'); }
    $('rv-clip').addEventListener('click', startClip);
  }
  const layer = {tick, draw: drawAll, radar, models, objects, ready: () => { if (!S.placed) { overview(); S.placed = true; } camera(); }};
  window.nexusMap3D.setLayer(layer);
  window.nexusMap3D.setOpt('labels', false);
  if (C.anims && window.nexusMap3D.anims) window.nexusMap3D.anims(C.anims);
  loadRound(C.start, C.start_t || 0);           // 5.52: ?t= a moment of the round (from a comms line)
  loadComments();
  setMode('free');
  window.nexusReplay = {state: () => ({round: S.round, t: S.t, mode: S.mode, cam: S.mode, follow: S.follow, playing: S.playing, ui: S.ui,
                                        report: S.report, players: S.d ? Object.keys(S.d.paths).length : 0, comments: S.comments.length}),
                        seek, loadRound, at, setMode, watch, play, setCam: m => setMode(m === 'follow' ? 'player' : 'free'),
                        models, keys: () => [...S.keys], cam: () => ({...S.cam}), place: c => { setMode('free'); Object.assign(S.cam, c); },
                        watch: () => ({...W}), applyWatch: apply, stateNow};   // for tests
})();
