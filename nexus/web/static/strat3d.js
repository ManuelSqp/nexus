// A strat on the 3D map (5.58): the board's steps (strat.js, coordinates 0..1000 on the minimap) placed on the map
// map3d.js draws. Agents are shown as their agents and run between two steps in a straight line at running speed;
// smokes, mollies and zones stand on the floor; paths, arrows and walls are drawn on the floor; texts and markers
// float above it. Free camera like the replay viewer (WASD, Space/Ctrl up and down, drag to look, the wheel moves
// forward), or behind one agent (Camera). P or Space plays, ← → change the step.
(function () {
  'use strict';
  const C = window.NEXUS_MAP3D;
  if (!C || !C.strat3d) return;
  const V = window.nexusMap3D, NM = window.NexusMotion;
  const $ = id => document.getElementById(id);
  const T = s => (window.vcT ? window.vcT(s) : s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const A11 = window.NX3D || {col: (n, f) => f, scale: 1};     // 5.69: colour-blind colours, bigger labels
  const COL = {us: A11.col('us', '#2dd4bf'), them: A11.col('them', '#ff4655'), you: A11.col('you', '#f6d24a'), smoke: '#c8d0dc', molly: '#ff8a3d', zone: '#a78bfa', wall: '#7dd3fc', mark: '#f2b84b', text: '#ffffff'};
  const RUN = 5.4, HOLD = 1.2, MIN_MOVE = 1.2, FLY = 9, FAST = 3, LOOK = 0.0045, EYE = 1.6;
  const PER_M = (C.assets && C.assets.map && C.assets.map.m) || 7;
  const STEPS = (C.strat && C.strat.steps) || [];
  const AG = {};
  for (const a of (C.assets && C.assets.agents) || []) AG[a.name] = a;
  const num = (v, d) => { const x = Number(v); return Number.isFinite(x) ? x : d; };
  const hex = h => { const n = parseInt(String(h || '#cccccc').slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
  const colOf = i => COL[i.c] || COL.us;
  const toM = (x, y) => [num(x, 0) / PER_M, num(y, 0) / PER_M];
  const shapeOf = i => { const a = AG[i.a]; const ab = a && (a.abilities || []).find(b => b.slot === i.s || b.name === i.s); return ab && ab.shape ? ab.shape : null; };
  const abR = (i, sh) => (i.r !== undefined && i.r !== null ? num(i.r, 0) : (sh && sh.r) || 0);
  const abLen = (i, sh) => (i.len !== undefined && i.len !== null ? num(i.len, 10) : (sh && sh.len) || 10);

  const S = {t: 0, playing: false, speed: 1, names: true, cam: {x: 0, y: 40, z: 0, yaw: 0, pitch: -1.1}, follow: null,
             keys: new Set(), built: false, tracks: [], times: [], end: 0, placed: false};

  // ------------------------------------------------------------------ the floor under a board point
  function floor(x, z, near) {
    let y = near !== undefined && near !== null ? V.floorAt(x, z, near + 0.5) : null;
    if (y === null || y === undefined) y = V.floorAt(x, z, 2);
    if (y === null || y === undefined) y = V.floorAt(x, z, 80);
    return y === null || y === undefined ? (near || 0) : y;
  }

  // ------------------------------------------------------------------ steps -> agent tracks and a timeline
  const keyOf = i => i.k || i.id;
  function pairUp(a, b) {                      // as the board's playback does (strat.js): same k, else the closest
    const used = new Set(), pairs = [], born = [];
    const byKey = new Map(a.map(i => [keyOf(i), i]));
    for (const i of b) {
      let m = byKey.get(i.k) || byKey.get(keyOf(i));
      if (m && (used.has(m.id) || m.t !== i.t)) m = null;
      if (!m) {
        let best = null, bd = Infinity;
        for (const o of a) {
          if (used.has(o.id) || o.t !== i.t || o.a !== i.a || (o.c || 'us') !== (i.c || 'us')) continue;
          const d = Math.hypot(num(o.x, 0) - num(i.x, 0), num(o.y, 0) - num(i.y, 0));
          if (d < bd) { bd = d; best = o; }
        }
        m = best;
      }
      if (m) { used.add(m.id); pairs.push([m, i]); } else born.push(i);
    }
    return {pairs, born};
  }
  function build() {
    const agents = STEPS.map(s => (s.items || []).filter(i => i.t === 'agent'));
    const trackOf = new Map();                 // item id (per step) -> track
    const tracks = [];
    const newTrack = (i, n) => { const tr = {i: tracks.length, agent: i.a || '?', label: i.label || '', c: i.c || 'us', pts: [], from: n, to: n}; tracks.push(tr); return tr; };
    agents[0] && agents[0].forEach(i => trackOf.set('0:' + i.id, newTrack(i, 0)));
    for (let n = 1; n < agents.length; n++) {
      const {pairs, born} = pairUp(agents[n - 1], agents[n]);
      for (const [a, b] of pairs) { const tr = trackOf.get((n - 1) + ':' + a.id); tr.to = n; if (b.label) tr.label = b.label; trackOf.set(n + ':' + b.id, tr); }
      for (const b of born) trackOf.set(n + ':' + b.id, newTrack(b, n));
    }
    // each step's spot per track (metres), and how long the move to the next step takes at running speed
    const spot = tracks.map(() => ({}));
    agents.forEach((list, n) => list.forEach(i => { const tr = trackOf.get(n + ':' + i.id); spot[tr.i][n] = toM(i.x, i.y); }));
    const times = [0];
    for (let n = 0; n + 1 < STEPS.length; n++) {
      let far = 0;
      for (const sp of spot) if (sp[n] && sp[n + 1]) far = Math.max(far, Math.hypot(sp[n + 1][0] - sp[n][0], sp[n + 1][1] - sp[n][1]));
      times.push(times[n] + HOLD + Math.max(MIN_MOVE, far / RUN));
    }
    S.times = times;
    S.moves = times.map((t, n) => (n + 1 < times.length ? times[n + 1] - t - HOLD : 0));
    S.end = times[times.length - 1] + HOLD * 2;
    for (const tr of tracks) {               // samples [t, x, y, z, yaw] for motion.js
      let y = null, yaw = 0;
      tr.steps = [];
      for (let n = tr.from; n <= tr.to; n++) {
        const [x, z] = spot[tr.i][n];
        y = floor(x, z, y);
        tr.steps.push({n, x, y, z});
        tr.pts.push([times[n], x, y, z, yaw]);
        const hold = n === tr.to ? (n + 1 < times.length ? times[n + 1] : S.end) : times[n] + HOLD;
        tr.pts.push([hold, x, y, z, yaw]);
        if (n < tr.to) {
          const [x2, z2] = spot[tr.i][n + 1], t0 = times[n] + HOLD, t1 = times[n + 1];
          const d = Math.hypot(x2 - x, z2 - z);
          if (d > 0.3) yaw = Math.atan2(x2 - x, -(z2 - z));
          tr.pts[tr.pts.length - 1][4] = yaw;
          if (tr.pts.length > 2) tr.pts[tr.pts.length - 2][4] = yaw;
          const k = Math.max(1, Math.ceil(d / 1.5));
          for (let q = 1; q < k; q++) {
            const f = q / k, px = x + (x2 - x) * f, pz = z + (z2 - z) * f;
            y = floor(px, pz, y);
            tr.pts.push([t0 + (t1 - t0) * f, px, y, pz, yaw]);
          }
        }
      }
      tr.pts.sort((a, b) => a[0] - b[0]);
    }
    if (NM && NM.prep) { const paths = {}; tracks.forEach(tr => { paths[tr.i] = tr.pts; }); NM.prep(paths); }
    S.tracks = tracks;
    S.built = true;
    // the board's other things per step, on the floor
    S.things = STEPS.map(s => (s.items || []).filter(i => i.t !== 'agent').map(i => {
      const [x, z] = toM(i.x, i.y);
      const o = {...i, mx: x, mz: z, my: floor(x, z)};
      if (i.pts) o.mpts = i.pts.map(p => { const [px, pz] = toM(p[0], p[1]); return [px, floor(px, pz), pz]; });
      if ('x2' in i) { const [x2, z2] = toM(i.x2, i.y2); o.m2 = [x2, floor(x2, z2), z2]; }
      return o;
    }));
    const ws = $('s3-walk');
    if (ws) for (const tr of tracks) {
      if (tr.c === 'them' || tr.steps.length < 2) continue;
      const o = document.createElement('option');
      o.value = String(tr.i); o.textContent = `${tr.agent}${tr.label ? ' · ' + tr.label : ''}`;
      ws.appendChild(o);
    }
    const sel = $('s3-cam');
    for (const tr of tracks) {
      const opt = document.createElement('option');
      opt.value = String(tr.i); opt.textContent = `${tr.agent}${tr.label ? ' · ' + tr.label : ''}${tr.c === 'them' ? ' (' + T('enemy') + ')' : ''}`;
      sel.appendChild(opt);
    }
    steps();
  }
  const stepAt = t => { let n = 0; for (let k = 0; k < S.times.length; k++) if (t >= S.times[k] - 1e-6) n = k; return n; };

  // ------------------------------------------------------------------ for map3d.js
  function models() {
    if (!S.built || !C.agents) return [];
    const out = [];
    for (const tr of S.tracks) {
      if (S.follow === tr.i) continue;
      const url = C.agents[tr.agent]; if (!url) continue;
      const p = NM.at(tr.pts, S.t); if (!p) continue;
      const c = hex(COL[tr.c] || COL.us).map(v => v * 0.85 + 0.1);
      const o = {key: 's' + tr.i, url, x: p[0], y: p[1], z: p[2], yaw: p[3], col: c};
      if (C.anims) {
        const m = NM.motion(tr.pts, S.t, p, NM.holdFor('Vandal'));
        o.anim = m.anim; o.y += m.lift; o.gun = (C.guns && C.guns.Vandal) || null; o.hold = NM.holdFor('Vandal');
      }
      out.push(o);
    }
    return out;
  }
  function objects() {                          // smokes as clouds, mollies and zones as discs (the walls hide them)
    if (!S.built) return [];
    const out = [];
    for (const i of S.things[stepAt(S.t)] || []) {
      const seed = (i.mx * 7.3 + i.mz * 3.1) % 50;
      if (i.t === 'smoke' || i.t === 'molly' || i.t === 'zone' || i.t === 'ab') {
        const sh = i.t === 'ab' ? shapeOf(i) : null, k = i.t === 'ab' ? (sh ? sh.k : (i.r ? 'old' : null)) : i.t;
        const r = i.t === 'ab' ? abR(i, sh) : num(i.r, 4.5);
        if (!(r > 0)) continue;
        if (k === 'smoke') out.push({x: i.mx, y: i.my + 2.4, z: i.mz, r, sc: [1, 0.9, 1], col: NM.utilColor({type: 'smoke', agent: i.a || ''}), a: 0.88, seed, block: true});
        else if (k === 'molly' || k === 'zone' || k === 'area' || k === 'old') {
          const col = hex(k === 'molly' ? COL.molly : k === 'zone' ? COL.zone : (AG[i.a] && AG[i.a].color) || colOf(i));
          out.push({x: i.mx, y: i.my + 0.06, z: i.mz, r, sc: [1, 0.035, 1], col, a: 0.55, seed, cloudy: false});
        }
      }
    }
    return out;
  }
  function line(g, project, pts, color, w, dash) {
    let open = false;
    g.beginPath();
    for (const [x, y, z] of pts) {
      const s = project(x, y + 0.1, z);
      if (!s) { open = false; continue; }
      if (!open) { g.moveTo(s.x, s.y); open = true; } else g.lineTo(s.x, s.y);
    }
    g.strokeStyle = color; g.lineWidth = w; g.setLineDash(dash || []); g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke(); g.setLineDash([]);
  }
  function label(g, project, x, y, z, text, color, dpr, size) {
    const s = project(x, y, z); if (!s) return;
    g.font = `700 ${(size || 13) * dpr * A11.scale}px system-ui, sans-serif`; g.textAlign = 'center';
    g.lineWidth = 3 * dpr; g.strokeStyle = 'rgba(0,0,0,.8)'; g.strokeText(text, s.x, s.y);
    g.fillStyle = color || '#fff'; g.fillText(text, s.x, s.y);
  }
  function draw(g, project, w, h, dpr) {
    if (!S.built) return;
    if (P.on || P.res) drawWalk(g, project, dpr);
    for (const i of S.things[stepAt(S.t)] || []) {
      const c = colOf(i);
      if (i.t === 'pen' && i.mpts && i.mpts.length > 1) line(g, project, i.mpts, c, 4 * dpr, i.dash ? [10 * dpr, 8 * dpr] : null);
      else if ((i.t === 'arrow' || i.t === 'wall') && i.m2) {
        line(g, project, [[i.mx, i.my, i.mz], i.m2], i.t === 'wall' ? COL.wall : c, (i.t === 'wall' ? 7 : 4) * dpr, i.dash ? [10 * dpr, 8 * dpr] : null);
        if (i.t === 'arrow') label(g, project, i.m2[0], i.m2[1] + 0.3, i.m2[2], '▲', c, dpr, 12);
      } else if (i.t === 'ab') {
        const sh = shapeOf(i), k = sh ? sh.k : null;
        if (k === 'strip' || k === 'wall' || k === 'lane') {
          const a = num(i.ang, 0) * Math.PI / 180, off = (sh.off || 0), len = abLen(i, sh);
          const pts = [];
          for (let d = off; d <= off + len + 1e-6; d += Math.max(0.5, len / 24)) {
            const x = i.mx + Math.cos(a) * d, z = i.mz + Math.sin(a) * d;
            pts.push([x, floor(x, z, i.my) + (k === 'wall' ? 1.2 : 0), z]);
          }
          line(g, project, pts, (AG[i.a] && AG[i.a].color) || c, (k === 'wall' ? 8 : 5) * dpr);
        }
        const ab = ((AG[i.a] || {}).abilities || []).find(b => b.slot === i.s);
        if (S.names && i.a) label(g, project, i.mx, i.my + 1.4, i.mz, ab && ab.name ? ab.name : i.a, '#e8e9f2', dpr, 11);
      } else if (i.t === 'text') label(g, project, i.mx, i.my + 1.8, i.mz, String(i.s || ''), c === COL.us ? '#fff' : c, dpr, 15);
      else if (i.t === 'mark' || i.t === 'num') label(g, project, i.mx, i.my + 1.6, i.mz, i.t === 'num' ? String(num(i.n, 1)) : (i.s || '!'), COL.mark, dpr, 17);
    }
    if (!S.names) return;
    for (const tr of S.tracks) {
      if (S.follow === tr.i) continue;
      const p = NM.at(tr.pts, S.t); if (!p) continue;
      label(g, project, p[0], p[1] + 2.3, p[2], tr.label ? `${tr.label} · ${tr.agent}` : tr.agent, COL[tr.c] || COL.us, dpr, 13);
    }
  }
  function radar(g, toR) {
    if (!S.built) return;
    for (const tr of S.tracks) {
      const p = NM.at(tr.pts, S.t); if (!p) continue;
      const [x, y] = toR(p[0], p[2]);
      g.fillStyle = COL[tr.c] || COL.us; g.strokeStyle = '#000'; g.lineWidth = 1.5;
      g.beginPath(); g.arc(x, y, 5, 0, 2 * Math.PI); g.fill(); g.stroke();
    }
  }

  // ------------------------------------------------------------------ time and camera
  function tick(dt) {
    if (P.on) { walkTick(dt); ui(); return; }
    if (S.built && S.playing) {
      S.t += dt * S.speed;
      if (S.t >= S.end) { S.t = S.end; S.playing = false; syncPlay(); }
    }
    if (S.follow === null) fly(dt);
    camera();
    ui();
  }
  function fly(dt) {
    const k = S.keys, c = S.cam, v = FLY * (k.has('ShiftLeft') || k.has('ShiftRight') ? FAST : 1) * dt;
    const fx = Math.sin(c.yaw) * Math.cos(c.pitch), fy = Math.sin(c.pitch), fz = -Math.cos(c.yaw) * Math.cos(c.pitch);
    const rx = Math.cos(c.yaw), rz = Math.sin(c.yaw);
    const f = (k.has('KeyW') ? 1 : 0) - (k.has('KeyS') ? 1 : 0), r = (k.has('KeyD') ? 1 : 0) - (k.has('KeyA') ? 1 : 0);
    const u = (k.has('KeyE') || k.has('Space') ? 1 : 0) - (k.has('KeyQ') || k.has('ControlLeft') || k.has('ControlRight') ? 1 : 0);
    c.x += (fx * f + rx * r) * v; c.y += (fy * f + u) * v; c.z += (fz * f + rz * r) * v;
  }
  function camera() {
    if (S.follow !== null && S.built) {
      const tr = S.tracks[S.follow], p = tr && NM.at(tr.pts, S.t);
      if (p) {
        V.view({x: p[0] - Math.sin(p[3]) * 5, y: p[1] + 3.2 - EYE, z: p[2] + Math.cos(p[3]) * 5, yaw: p[3], pitch: -0.35, fly: true});
        return;
      }
    }
    const c = S.cam;
    V.view({x: c.x, y: c.y - EYE, z: c.z, yaw: c.yaw, pitch: c.pitch, fly: true});
  }
  function overview() {                         // above the board's things, looking down at them
    const pts = [];
    for (const tr of S.tracks) for (const p of tr.pts) pts.push([p[1], p[2], p[3]]);
    for (const list of S.things || []) for (const i of list) pts.push([i.mx, i.my, i.mz]);
    const M = V.map();
    if (!pts.length && M && M.cells && M.cells.length) for (const c of M.cells) pts.push([(c[0] + 0.5) * M.cell, c[2], (c[1] + 0.5) * M.cell]);
    if (!pts.length) return;
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, y = 0;
    for (const [x, yy, z] of pts) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); y += yy; }
    const w = Math.max(25, x1 - x0, z1 - z0);
    Object.assign(S.cam, {x: (x0 + x1) / 2, y: y / pts.length + w * 0.75, z: (z0 + z1) / 2 + w * 0.5, yaw: 0, pitch: -0.95});
  }
  const fmt = t => `${Math.floor(Math.max(0, t) / 60)}:${String(Math.floor(Math.max(0, t) % 60)).padStart(2, '0')}`;
  let lastStep = -1;
  function ui() {
    if (!S.built) return;
    const n = stepAt(S.t);
    $('s3-time').textContent = `${fmt(S.t)} / ${fmt(S.end)}`;
    if (n === lastStep) return;
    lastStep = n;
    document.querySelectorAll('#s3-steps [data-step]').forEach(b => b.classList.toggle('on', +b.dataset.step === n));
    const st = STEPS[n] || {}, mv = S.moves[n - 1];
    $('s3-cap').innerHTML = `<b>${esc(n + 1)}/${esc(STEPS.length)} · ${esc(st.name || T('Step') + ' ' + (n + 1))}</b>` +
      (st.call ? `<span>${esc(st.call)}</span>` : '') +
      (n > 0 && mv ? `<span> · ${esc(T('{x} s from the step before').replace('{x}', mv.toFixed(1)))}</span>` : '');
  }
  function steps() {
    const box = $('s3-steps');
    box.innerHTML = STEPS.map((s, n) => `<button type="button" data-step="${n}">${esc(n + 1)}. ${esc(s.name || 'Step ' + (n + 1))}</button>`).join('');
    lastStep = -1; ui();
  }
  function seek(t) { S.t = Math.max(0, Math.min(S.end, t)); lastStep = -1; ui(); }
  function syncPlay() { $('s3-play').textContent = S.playing ? T('Pause') : T('Play'); }
  function play() {
    if (!S.built) return;
    if (!S.playing && S.t >= S.end - 0.01) S.t = 0;
    S.playing = !S.playing; syncPlay();
  }
  function goStep(d) { const n = Math.max(0, Math.min(STEPS.length - 1, stepAt(S.t) + d)); S.playing = false; syncPlay(); seek(S.times[n] || 0); }

  // ------------------------------------------------------------------ input
  const FLY_KEYS = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyE', 'KeyQ', 'ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight', 'Space'];
  const typing = e => /^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || '');
  document.addEventListener('keydown', e => {
    if (typing(e)) return;
    if (P.on && FLY_KEYS.includes(e.code)) { e.preventDefault(); S.keys.add(e.code); return; }
    if (e.code === 'KeyP' || (e.code === 'Space' && S.follow !== null)) { e.preventDefault(); play(); return; }
    if (e.code === 'ArrowLeft') { e.preventDefault(); goStep(-1); return; }
    if (e.code === 'ArrowRight') { e.preventDefault(); goStep(1); return; }
    if (FLY_KEYS.includes(e.code)) { if (S.follow === null) e.preventDefault(); S.keys.add(e.code); }
  });
  document.addEventListener('keyup', e => S.keys.delete(e.code));
  window.addEventListener('blur', () => S.keys.clear());
  const cv = $('m3-canvas');
  let drag = null;
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('pointerdown', e => { drag = {x: e.clientX, y: e.clientY, id: e.pointerId}; try { cv.setPointerCapture(e.pointerId); } catch (err) {} });
  cv.addEventListener('pointermove', e => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.x = e.clientX; drag.y = e.clientY;
    if (P.on) return;
    if (S.follow !== null) { freeFromFollow(); }
    S.cam.yaw += dx * LOOK; S.cam.pitch = Math.max(-1.55, Math.min(1.4, S.cam.pitch - dy * LOOK));
  });
  const up = e => { if (drag && e.pointerId === drag.id) drag = null; };
  cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
  cv.addEventListener('wheel', e => {
    e.preventDefault();
    if (S.follow !== null) freeFromFollow();
    const c = S.cam, d = -Math.sign(e.deltaY) * (e.shiftKey ? 6 : 2.5);
    c.x += Math.sin(c.yaw) * Math.cos(c.pitch) * d; c.y += Math.sin(c.pitch) * d; c.z += -Math.cos(c.yaw) * Math.cos(c.pitch) * d;
  }, {passive: false});
  function freeFromFollow() {                  // the free camera takes over where the follow camera was
    const tr = S.tracks[S.follow], p = tr && NM.at(tr.pts, S.t);
    if (p) Object.assign(S.cam, {x: p[0] - Math.sin(p[3]) * 5, y: p[1] + 3.2, z: p[2] + Math.cos(p[3]) * 5, yaw: p[3], pitch: -0.35});
    S.follow = null; $('s3-cam').value = 'free';
  }
  $('s3-play').addEventListener('click', play);
  $('s3-speed').addEventListener('change', e => { S.speed = +e.target.value || 1; });
  $('s3-names').addEventListener('change', e => { S.names = e.target.checked; });
  $('s3-cam').addEventListener('change', e => { S.follow = e.target.value === 'free' ? null : +e.target.value; });
  $('s3-steps').addEventListener('click', e => { const b = e.target.closest('[data-step]'); if (b) { S.playing = false; syncPlay(); seek(S.times[+b.dataset.step] || 0); } });

  // ------------------------------------------------------------------ 5.61: walk your route
  // Pick your agent and walk his route yourself (WASD, Shift walks, the mouse looks; click to start, Esc stops): the
  // others run theirs at the same time, the route is drawn on the floor, each step's spot is a ring. At the end: your
  // time against the route at rifle speed (5.4 m/s), and how far you were off the drawn route (on average, at most).
  const P = {on: false, tr: null, started: false, t: 0, next: 1, marks: [], dev: [], yaw: 0, pitch: 0, res: null, locked: false};
  const YAW = 0.07 * Math.PI / 180;
  const routeLen = tr => { let d = 0; for (let k = 1; k < tr.steps.length; k++) d += Math.hypot(tr.steps[k].x - tr.steps[k - 1].x, tr.steps[k].z - tr.steps[k - 1].z); return d; };
  function offRoute(tr, x, z) {               // metres from the drawn route (straight lines between the step spots)
    let best = Infinity;
    for (let k = 1; k < tr.steps.length; k++) {
      const a = tr.steps[k - 1], b = tr.steps[k], dx = b.x - a.x, dz = b.z - a.z, L = dx * dx + dz * dz;
      const f = L ? Math.max(0, Math.min(1, ((x - a.x) * dx + (z - a.z) * dz) / L)) : 0;
      best = Math.min(best, Math.hypot(a.x + dx * f - x, a.z + dz * f - z));
    }
    return best;
  }
  function walkStart() {
    const tr = S.tracks[+$('s3-walk').value];
    if (!tr || tr.steps.length < 2) return;
    const a = tr.steps[0], b = tr.steps[1];
    Object.assign(P, {on: true, tr, started: false, t: 0, next: 1, marks: [], dev: [], res: null,
                      yaw: Math.atan2(b.x - a.x, -(b.z - a.z)), pitch: 0});
    S.playing = false; syncPlay(); S.follow = tr.i; S.t = S.times[tr.from] || 0;
    V.view({x: a.x, y: a.y, z: a.z, yaw: P.yaw, pitch: 0, fly: false, vy: 0, ground: true});
    $('s3-walk-res').textContent = T('Click the view to start; Esc stops.');
    lock();
  }
  async function lock() {
    try { const p = cv.requestPointerLock(); if (p && p.then) await p; } catch (e) { /* a click on the view tries again */ }
  }
  function walkStop(msg) {
    P.on = false; S.keys.clear(); S.follow = null; $('s3-cam').value = 'free';
    if (document.pointerLockElement === cv) document.exitPointerLock();
    if (msg) $('s3-walk-res').textContent = msg;
  }
  function walkTick(dt) {
    const tr = P.tr;
    P.locked = document.pointerLockElement === cv;
    V.view({yaw: P.yaw, pitch: P.pitch, fly: false});
    if (P.locked) V.step(dt, [...S.keys]);
    const me = V.state().me, a = tr.steps[0];
    if (!P.started && Math.hypot(me.x - a.x, me.z - a.z) > 0.3) P.started = true;
    if (!P.started) return;
    P.t += dt;
    S.t = Math.min(S.end, (S.times[tr.from] || 0) + HOLD + P.t);          // the others run theirs meanwhile
    P.dev.push(offRoute(tr, me.x, me.z));
    const tg = tr.steps[P.next];
    if (Math.hypot(me.x - tg.x, me.z - tg.z) < 1.5) {
      P.marks.push(+P.t.toFixed(1));
      P.next += 1;
      if (P.next >= tr.steps.length) walkDone();
    }
    $('s3-walk-res').textContent = P.on ? `${T('Step')} ${P.next + 1}/${tr.steps.length} · ${P.t.toFixed(1)} s · ${T('off the route')} ${P.dev[P.dev.length - 1].toFixed(1)} m` : $('s3-walk-res').textContent;
  }
  function walkDone() {
    const tr = P.tr, ideal = routeLen(tr) / RUN;
    const avg = P.dev.reduce((s, x) => s + x, 0) / Math.max(1, P.dev.length), max = Math.max(0, ...P.dev);
    P.res = {t: P.t, ideal, avg, max};
    let best = null;
    try { const k = 'nexus.strat3d.' + (C.edit_url || '') + '.' + tr.agent; best = +localStorage.getItem(k) || null;
          if (!best || P.t < best) localStorage.setItem(k, String(P.t.toFixed(1))); } catch (e) {}
    if (C.walks_url) fetch(C.walks_url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                                       body: JSON.stringify({agent: tr.agent, t: P.t, ideal, avg, max})}).then(r => r.json()).then(showWalks).catch(() => {});
    walkStop(`${T('Done')}: ${P.t.toFixed(1)} s (${T('the route at rifle speed')}: ${ideal.toFixed(1)} s) · ${T('off the route')}: ` +
             `${avg.toFixed(1)} m ${T('on average')}, ${max.toFixed(1)} m ${T('at most')}` + (best ? ` · ${T('best so far')} ${Math.min(best, P.t).toFixed(1)} s` : ''));
  }
  function drawWalk(g, project, dpr) {
    const tr = P.tr; if (!tr) return;
    line(g, project, tr.steps.map(s => [s.x, s.y, s.z]), '#f6d24a', 5 * dpr, [12 * dpr, 8 * dpr]);
    tr.steps.forEach((s, k) => {
      const ring = [];
      for (let a = 0; a <= 24; a++) ring.push([s.x + Math.cos(a / 24 * 2 * Math.PI) * 1.5, s.y, s.z + Math.sin(a / 24 * 2 * Math.PI) * 1.5]);
      line(g, project, ring, k < P.next ? '#2dd4bf' : '#f6d24a', 3 * dpr);
      label(g, project, s.x, s.y + 1.2, s.z, `${T('Step')} ${s.n + 1}`, k < P.next ? '#2dd4bf' : '#f6d24a', dpr, 12);
    });
  }
  document.addEventListener('mousemove', e => {
    if (!P.on || document.pointerLockElement !== cv) return;
    const k = YAW * (+C.sens || 0.4);
    P.yaw += e.movementX * k; P.pitch = Math.max(-1.55, Math.min(1.55, P.pitch - e.movementY * k));
  });
  cv.addEventListener('click', () => { if (P.on && document.pointerLockElement !== cv) lock(); });
  document.addEventListener('pointerlockchange', () => { if (P.on && document.pointerLockElement !== cv) { S.keys.clear(); if (P.started) walkStop(T('Stopped.')); } });
  if ($('s3-walk-go')) $('s3-walk-go').addEventListener('click', walkStart);
  // 5.75: the utility timing drill: the strat plays at 1×; press U (or the button) when your agent's utility should go
  // out. Each press counts for the nearest of his utility moments (the step where it first shows), early or late.
  const TD = {on: false, targets: [], presses: [], agent: '', watch: null};
  function utilMoments(agent) {
    const out = [], seen = new Set();
    STEPS.forEach((s, n) => (s.items || []).forEach(i => {
      if (i.t === 'agent' || i.a !== agent || (i.c || 'us') !== 'us') return;
      const key = i.id || `${i.t}:${Math.round(i.x * 50)}:${Math.round(i.y * 50)}`;
      if (seen.has(key)) return;
      seen.add(key); out.push({t: S.times[n] || 0, what: i.t, step: n});
    }));
    return out;
  }
  function timingStart() {
    const tr = S.tracks[+$('s3-walk').value];
    if (!tr) return;
    const targets = utilMoments(tr.agent);
    if (!targets.length) { $('s3-walk-res').textContent = T('This agent has no utility in the strat.'); return; }
    Object.assign(TD, {on: true, targets, presses: [], agent: tr.agent});
    S.t = 0; S.speed = 1; S.playing = true; syncPlay();
    clearInterval(TD.watch); TD.watch = setInterval(() => { if (TD.on && !S.playing) timingEnd(); }, 250);   // only while it runs
    $('s3-walk-res').textContent = `${T('Press U when')} ${tr.agent} ${T('throws')} (${targets.length})`;
  }
  function timingPress() {
    if (!TD.on) return;
    TD.presses.push(S.t);
    $('s3-walk-res').textContent = `${T('Pressed at')} ${S.t.toFixed(1)} s`;
  }
  function timingEnd() {
    if (!TD.on) return;
    TD.on = false; clearInterval(TD.watch);
    const left = TD.targets.map(x => ({...x, hit: null}));
    for (const p of TD.presses) {
      let best = null;
      for (const x of left) if (x.hit == null && (best == null || Math.abs(x.t - p) < Math.abs(best.t - p))) best = x;
      if (best) best.hit = p;
    }
    const errs = left.filter(x => x.hit != null).map(x => x.hit - x.t);
    const ok = errs.filter(e => Math.abs(e) <= 1.5).length;
    $('s3-walk-res').textContent = `${T('Timing')}: ${ok}/${left.length} ${T('within 1.5 s')}` +
      left.map(x => x.hit == null ? ` · ${T(x.what)}: ${T('missed')}` : ` · ${T(x.what)}: ${(x.hit - x.t) >= 0 ? '+' : ''}${(x.hit - x.t).toFixed(1)} s`).join('');
  }
  document.addEventListener('keydown', e => { if (TD.on && e.key.toLowerCase() === 'u' && !e.target.closest('input, select, textarea')) { e.preventDefault(); timingPress(); } });
  if ($('s3-time-go')) $('s3-time-go').addEventListener('click', () => TD.on ? timingPress() : timingStart());
  // 5.62: the team's table: each one's best walk of each route (time, and how far off the route; off counts double)
  function showWalks(d) {
    const box = $('s3-walks'); if (!box || !d || !d.table) return;
    box.innerHTML = d.table.length ? d.table.map(a => `<div><b translate="no">${esc(a.agent)}</b> ` +
      a.rows.map((r, i) => `<span class="${r.me ? 'me' : ''}">${i + 1}. <span translate="no">${esc(r.who)}</span> ${esc(r.t.toFixed(1))} s · ${esc(r.avg.toFixed(1))} m ${esc(T('off'))}</span>`).join(' · ') +
      `</div>`).join('') : `<span class="muted">${esc(T('Nobody has walked a route of this strat yet.'))}</span>`;
  }
  if (C.walks_url) fetch(C.walks_url, {credentials: 'same-origin'}).then(r => r.json()).then(showWalks).catch(() => {});

  const layer = {tick, draw, radar, models, objects,
                 ready: () => { if (!S.built) build(); if (!S.placed) { overview(); S.placed = true; } camera(); }};
  V.setLayer(layer);
  V.setOpt('labels', false);
  if (C.anims && V.anims) V.anims(C.anims);
  if (!STEPS.length) $('s3-cap').textContent = T('This strat has no steps yet.');
  window.nexusStrat3D = {state: () => ({t: S.t, end: S.end, step: stepAt(S.t), tracks: S.tracks.length, built: S.built, playing: S.playing}),
                         seek, play, goStep, tracks: () => S.tracks.map(tr => ({agent: tr.agent, c: tr.c, pts: tr.pts.length})),
                         walk: () => ({on: P.on, next: P.next, t: P.t, res: P.res}), walkStart, press: c => S.keys.add(c), walkTick, offRoute: (i, x, z) => offRoute(S.tracks[i], x, z)};
})();
