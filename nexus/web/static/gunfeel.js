// 5.17: how the guns feel in the drills on maps (drill.js): recoil and spray, first-shot accuracy, the error from
// moving, counter-strafing, and the gun in your hand (the viewmodel). No page and no map in here: randomness comes in
// as a function, so tests run it in node.
//
// The numbers are Nexus's own, made from what's publicly known about how VALORANT's guns behave (the patch notes,
// the game's own "firing error" crosshair, and how sprays look on a wall): the first bullet of a rifle goes where you
// aim, the next few climb straight up, then the spray swings left and right while the cone grows; tapping lets the gun
// settle again; moving adds error until you're down to walking speed. Riot doesn't publish its spray patterns, so
// these feel close, not identical. They're all in PATTERNS below: change a number to tune a gun.
// 5.18: why a shot missed (your aim, moving, the spray), frame times (FPS and 1 % lows), the field of view at 4:3, and
// sensitivity from other games (the same cm per 360°).
// 5.19: enemies who shoot back, Iron to Radiant (how fast they react and aim, how often they hit, how many headshots).
// 5.20: boxes on the map for your own spots (drawn, and in the way of sight, shots and feet).
(function (root) {
  'use strict';
  const D2R = Math.PI / 180;
  const RUN = 6.75;                       // m/s: running with a rifle (drill.js uses the same)

  // the kind of each gun: how it moves, what it looks like in your hand
  const KIND = {Classic: 'pistol', Shorty: 'shotgun', Frenzy: 'pistol', Ghost: 'pistol', Sheriff: 'pistol', Bandit: 'pistol',
                Stinger: 'smg', Spectre: 'smg', Bucky: 'shotgun', Judge: 'shotgun', Bulldog: 'rifle', Guardian: 'rifle',
                Phantom: 'rifle', Vandal: 'rifle', Warden: 'rifle', Marshal: 'sniper', Outlaw: 'sniper', Operator: 'sniper',
                Ares: 'heavy', Odin: 'heavy'};
  // per kind: still accurate below this speed (m/s), the error at a full run (degrees), crouching, aiming down sights
  const MOVE = {pistol: {acc: 2.0, run: 3.0}, smg: {acc: 2.2, run: 2.4}, rifle: {acc: 1.75, run: 6.0},
                shotgun: {acc: 2.5, run: 1.5}, sniper: {acc: 1.2, run: 8.0}, heavy: {acc: 1.75, run: 4.0}};
  const CROUCH = 0.85, ADS = 0.8;

  // per gun (degrees, bullets, seconds):
  //   first  the cone of the first bullet, standing (scoped: the snipers' "scope")
  //   from   the bullet the climb starts at (0 = the second shot already climbs)
  //   climb  how far each bullet climbs, up to cap
  //   sway   after the cap: how far the spray swings left and right; every: bullets per swing
  //   grow   the cone grows this much per bullet, up to cone
  //   reset  seconds of not shooting for the gun to settle back to its first bullet
  //   scope  the cone of the first bullet when aiming down sights (snipers: 0, they're exact scoped)
  const PATTERNS = {
    Classic: {first: 0.4, from: 0, climb: 0.9, cap: 4, sway: 0.6, every: 4, grow: 0.25, cone: 1.6, reset: 0.25},
    Shorty: {first: 2.6, from: 0, climb: 0, cap: 0, sway: 0, every: 4, grow: 0, cone: 2.6, reset: 0.3},
    Frenzy: {first: 0.65, from: 0, climb: 0.55, cap: 4.5, sway: 1.4, every: 4, grow: 0.3, cone: 3.0, reset: 0.3},
    Ghost: {first: 0.3, from: 0, climb: 0.7, cap: 3.5, sway: 0.5, every: 4, grow: 0.2, cone: 1.4, reset: 0.25},
    Sheriff: {first: 0.25, from: 0, climb: 2.2, cap: 6, sway: 0.8, every: 3, grow: 0.4, cone: 2.0, reset: 0.4},
    Bandit: {first: 0.3, from: 0, climb: 1.4, cap: 5, sway: 0.7, every: 3, grow: 0.3, cone: 1.6, reset: 0.35},
    Stinger: {first: 0.6, from: 1, climb: 0.35, cap: 3.0, sway: 1.3, every: 5, grow: 0.25, cone: 3.2, reset: 0.3, scope: 0.35},
    Spectre: {first: 0.4, from: 1, climb: 0.3, cap: 2.8, sway: 1.1, every: 5, grow: 0.2, cone: 2.6, reset: 0.3, scope: 0.25},
    Bucky: {first: 2.6, from: 0, climb: 0, cap: 0, sway: 0, every: 4, grow: 0, cone: 2.6, reset: 0.4},
    Judge: {first: 2.25, from: 0, climb: 1.2, cap: 3.5, sway: 0.6, every: 3, grow: 0, cone: 2.25, reset: 0.35},
    Bulldog: {first: 0.3, from: 1, climb: 0.6, cap: 4.5, sway: 1.0, every: 5, grow: 0.15, cone: 2.0, reset: 0.33, scope: 0.2},
    Guardian: {first: 0.1, from: 0, climb: 1.8, cap: 5, sway: 0.5, every: 3, grow: 0.2, cone: 1.2, reset: 0.35, scope: 0.05},
    Phantom: {first: 0.2, from: 1, climb: 0.5, cap: 4.2, sway: 0.9, every: 6, grow: 0.15, cone: 2.2, reset: 0.3, scope: 0.15},
    Vandal: {first: 0.25, from: 2, climb: 0.6, cap: 5.5, sway: 1.2, every: 6, grow: 0.1, cone: 1.6, reset: 0.35, scope: 0.16},
    Warden: {first: 0.2, from: 0, climb: 1.5, cap: 5, sway: 0.5, every: 3, grow: 0.2, cone: 1.4, reset: 0.35, scope: 0.1},
    Marshal: {first: 0.75, from: 0, climb: 3, cap: 6, sway: 0, every: 4, grow: 0, cone: 0.75, reset: 0.6, scope: 0},
    Outlaw: {first: 1.0, from: 0, climb: 3, cap: 6, sway: 0, every: 4, grow: 0, cone: 1.0, reset: 0.5, scope: 0},
    Operator: {first: 5.0, from: 0, climb: 3, cap: 6, sway: 0, every: 4, grow: 0, cone: 5.0, reset: 1.2, scope: 0},
    Ares: {first: 1.0, from: 1, climb: 0.25, cap: 3.0, sway: 1.4, every: 7, grow: 0.3, cone: 3.5, reset: 0.4, scope: 0.8},
    Odin: {first: 1.25, from: 1, climb: 0.2, cap: 3.5, sway: 1.6, every: 8, grow: 0.25, cone: 4.0, reset: 0.45, scope: 1.0},
  };
  const kindOf = name => KIND[name] || 'rifle';
  const patternOf = name => PATTERNS[name] || PATTERNS.Classic;

  // how far into a spray you are (0: the next bullet is a first bullet), idle seconds after the last shot: holding the
  // trigger keeps the spray going (a shot every `every` seconds: the gun's fire rate); past that the gun settles back
  // in a straight line over reset seconds
  function settle(n, idle, name, every = 0.12) {
    const p = patternOf(name), rest = Math.max(0, idle - every * 1.5);
    if (!(n > 0) || rest >= p.reset) return 0;
    return Math.max(0, n * (1 - rest / p.reset));
  }

  // the pattern itself (no randomness): bullet n (0 = the first) -> [right, up] in degrees
  function spray(name, n) {
    const p = patternOf(name), k = Math.max(0, n - p.from);
    const up = Math.min(p.cap, k * p.climb);
    if (p.climb <= 0 || k * p.climb <= p.cap) return [0, up];
    const past = k - p.cap / p.climb;                 // bullets since the climb topped out
    return [p.sway * Math.sin(past / p.every * Math.PI), up];
  }

  // the error from moving (degrees): none at walking speed or slower, all of it at a full run
  function moveError(name, speed, crouch = false) {
    const m = MOVE[kindOf(name)];
    if (!(speed > m.acc)) return 0;
    const f = Math.min(1, (speed - m.acc) / (RUN - m.acc));
    return m.run * Math.pow(f, 0.9) * (crouch ? CROUCH : 1);
  }

  // the cone of the next bullet (degrees, no randomness): st = {n (into the spray), speed, crouch, ads}
  //   -> {cone, parts: {spread: the cone from the spray, move, base}, scoped}
  function cone(name, st) {
    const p = patternOf(name), n = Math.max(0, st.n || 0);
    const ads = !!st.ads, scoped = ads && p.scope !== undefined;
    const base = (scoped ? p.scope : p.first) * (st.crouch ? CROUCH : 1);
    const spread = Math.min(p.cone, n * p.grow) * (st.crouch ? CROUCH : 1) * (ads && !scoped ? ADS : 1);
    let move = moveError(name, st.speed || 0, st.crouch);
    if (scoped && kindOf(name) === 'sniper') move *= 1.5;          // a moving scope is worse, not better
    return {cone: base + spread + move, parts: {spread, move, base}, scoped, ads};
  }
  // one shot -> where it goes, as degrees off your crosshair, and why
  //   {right, up}: the offset; parts: {recoil: the pattern, spread, move, base}
  function shot(name, st, rnd = Math.random) {
    const c = cone(name, st), [sx, sy] = spray(name, Math.floor(Math.max(0, st.n || 0)));
    const a = rnd() * 2 * Math.PI, r = c.cone * Math.sqrt(rnd());
    const kick = c.ads && !c.scoped ? 0.85 : 1;
    return {right: sx * kick + Math.cos(a) * r, up: sy * kick + Math.sin(a) * r, cone: c.cone,
            parts: {recoil: Math.hypot(sx, sy) * kick, ...c.parts}};
  }
  // where the crosshair sits n bullets into a spray (n may be part-way back: in between two bullets)
  function rides(name, n) {
    if (!(n > 0)) return [0, 0];
    const lo = Math.floor(n), f = n - lo, a = spray(name, lo), b = spray(name, lo + 1);
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
  }
  // a run's shots by how far into the spray they were: the first bullet, bullets 2-4, 5 and on
  //   log: [{n, part}] -> {first, early, late: {n, hit (%), head (%)}} (null % with no shots)
  function sprayStats(log) {
    const g = {first: [0, 0, 0], early: [0, 0, 0], late: [0, 0, 0]};
    for (const s of log || []) {
      if (!s) continue;
      const k = !(s.n > 0) ? 'first' : s.n <= 3 ? 'early' : 'late';
      g[k][0]++;
      if (s.part && s.part !== 'miss') g[k][1]++;
      if (s.part === 'head') g[k][2]++;
    }
    const pct = (a, n) => (n ? Math.round(a / n * 1000) / 10 : null);
    return Object.fromEntries(Object.entries(g).map(([k, [n, h, hd]]) => [k, {n, hit: pct(h, n), head: pct(hd, n)}]));
  }

  // a look direction turned by [right, up] degrees -> a unit vector (yaw 0 looks along -z, like the drills)
  function aimed(yaw, pitch, right, up) {
    const y = yaw + right * D2R, pt = Math.max(-1.55, Math.min(1.55, pitch + up * D2R));
    return [Math.sin(y) * Math.cos(pt), Math.sin(pt), -Math.cos(y) * Math.cos(pt)];
  }

  // the visual kick of a shot: the gun jumps back and up, and the crosshair rides the pattern
  function kick(name) {
    const k = kindOf(name);
    return {pistol: {back: 0.035, up: 5}, smg: {back: 0.018, up: 2.5}, rifle: {back: 0.028, up: 3.5}, shotgun: {back: 0.07, up: 9},
            sniper: {back: 0.09, up: 11}, heavy: {back: 0.02, up: 2}}[k];
  }

  // ---------------------------------------------------------------- the gun in your hand
  // A simple gun made of boxes (Nexus's own shapes, no files from the game): per kind, in the gun's own frame
  // (x right, y up, z back towards you; metres), and the colour of each part. The hand and sleeve hold it.
  const C_GUN = [0.17, 0.18, 0.21], C_METAL = [0.34, 0.36, 0.4], C_ACC = [0.98, 0.3, 0.42], C_HAND = [0.76, 0.6, 0.5],
        C_SLEEVE = [0.12, 0.42, 0.4];
  // [cx, cy, cz, sx, sy, sz, colour]
  const SHAPES = {
    rifle: [[0, 0, 0, 0.055, 0.07, 0.42, C_GUN], [0, 0.01, -0.33, 0.026, 0.026, 0.26, C_METAL], [0, -0.075, -0.05, 0.04, 0.12, 0.06, C_GUN],
            [0, -0.07, 0.11, 0.04, 0.1, 0.045, C_GUN], [0, 0, 0.3, 0.05, 0.08, 0.2, C_GUN], [0, 0.05, 0.02, 0.02, 0.025, 0.14, C_ACC]],
    smg: [[0, 0, 0, 0.05, 0.065, 0.3, C_GUN], [0, 0.005, -0.22, 0.024, 0.024, 0.16, C_METAL], [0, -0.09, -0.02, 0.035, 0.15, 0.05, C_GUN],
          [0, -0.065, 0.09, 0.04, 0.09, 0.045, C_GUN], [0, -0.01, 0.21, 0.035, 0.05, 0.13, C_GUN], [0, 0.045, 0, 0.018, 0.02, 0.1, C_ACC]],
    pistol: [[0, 0.02, -0.04, 0.038, 0.045, 0.2, C_GUN], [0, 0.025, -0.15, 0.018, 0.018, 0.04, C_METAL], [0, -0.05, 0.04, 0.036, 0.11, 0.05, C_GUN],
             [0, 0.048, -0.04, 0.012, 0.012, 0.16, C_ACC]],
    shotgun: [[0, 0, 0, 0.065, 0.075, 0.38, C_GUN], [0, 0.015, -0.33, 0.035, 0.035, 0.3, C_METAL], [0, -0.03, -0.22, 0.045, 0.04, 0.12, C_GUN],
              [0, -0.07, 0.1, 0.04, 0.1, 0.045, C_GUN], [0, -0.01, 0.3, 0.05, 0.08, 0.2, C_GUN], [0, 0.05, 0, 0.02, 0.02, 0.12, C_ACC]],
    sniper: [[0, 0, 0, 0.055, 0.07, 0.5, C_GUN], [0, 0.01, -0.45, 0.024, 0.024, 0.4, C_METAL], [0, 0.085, -0.02, 0.05, 0.05, 0.26, C_METAL],
             [0, -0.07, 0.12, 0.04, 0.1, 0.045, C_GUN], [0, 0, 0.34, 0.05, 0.08, 0.22, C_GUN], [0, 0.085, -0.16, 0.054, 0.054, 0.02, C_ACC]],
    heavy: [[0, 0, 0, 0.09, 0.1, 0.48, C_GUN], [0, 0, -0.4, 0.05, 0.05, 0.32, C_METAL], [0, -0.11, -0.04, 0.06, 0.12, 0.14, C_GUN],
            [0, -0.08, 0.14, 0.045, 0.1, 0.05, C_GUN], [0, 0.065, 0, 0.025, 0.025, 0.2, C_ACC]],
  };
  const HANDS = [[0, -0.1, 0.12, 0.06, 0.06, 0.09, C_HAND], [0, -0.16, 0.24, 0.085, 0.085, 0.26, C_SLEEVE]];
  const SUPPORT = [[0, -0.06, -0.17, 0.06, 0.05, 0.08, C_HAND], [-0.05, -0.12, -0.05, 0.08, 0.08, 0.26, C_SLEEVE]];
  function shape(name) {
    const k = kindOf(name);
    return SHAPES[k].concat(HANDS, k === 'pistol' ? SUPPORT.map(b => [b[0], b[1] - 0.01, b[2] + 0.17, b[3], b[4], b[5], b[6]]) : SUPPORT);
  }
  // where the gun sits in front of your eyes (camera frame: x right, y up, -z ahead), hip and down the sights
  const HIP = {x: 0.15, y: -0.16, z: -0.52}, SIGHTS = {x: 0, y: -0.075, z: -0.68};

  // the boxes posed in front of the camera -> [{col, P: [x, z, y, …] per vertex, N: the same for normals}] (the
  // agent shader of map3d.js reads (x, z, y): q.x right, q.z up, q.y back). pose: {ads (0..1), back, up (degrees),
  // bobX, bobY, left (true: left-handed)}
  function posed(name, pose = {}) {
    const a = Math.max(0, Math.min(1, pose.ads || 0)), hand = pose.left ? -1 : 1;
    const ox = (HIP.x + (SIGHTS.x - HIP.x) * a) * hand + (pose.bobX || 0), oy = HIP.y + (SIGHTS.y - HIP.y) * a + (pose.bobY || 0);
    const oz = HIP.z + (SIGHTS.z - HIP.z) * a + (pose.back || 0);
    const pitch = (pose.up || 0) * D2R, cp = Math.cos(pitch), sp = Math.sin(pitch);
    const yaw = -0.06 * (1 - a) * hand, cy = Math.cos(yaw), sy = Math.sin(yaw);
    const rot = ([x, y, z]) => {                       // the muzzle up by pitch (around x), then a little inward (around y)
      const y1 = y * cp + z * sp, z1 = -y * sp + z * cp;
      return [x * cy + z1 * sy, y1, -x * sy + z1 * cy];
    };
    const groups = new Map();
    for (const [cx, cy0, cz, sx, sy0, sz, col] of shape(name)) {
      const key = col.join(',');
      if (!groups.has(key)) groups.set(key, {col, P: [], N: []});
      const g = groups.get(key), hx = sx / 2, hy = sy0 / 2, hz = sz / 2;
      for (const [n, u, v] of [[[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], [[0, 1, 0], [0, 0, 1], [1, 0, 0]],
                               [[0, -1, 0], [1, 0, 0], [0, 0, 1]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [0, 1, 0], [1, 0, 0]]]) {
        const c = [cx * hand + n[0] * hx, cy0 + n[1] * hy, cz + n[2] * hz];
        const du = [u[0] * hx, u[1] * hy, u[2] * hz], dv = [v[0] * hx, v[1] * hy, v[2] * hz];
        const corner = (s, t) => [c[0] + du[0] * s + dv[0] * t, c[1] + du[1] * s + dv[1] * t, c[2] + du[2] * s + dv[2] * t];
        const q = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)];
        const nn = rot(n);
        for (const k of [0, 1, 2, 0, 2, 3]) {
          const w = rot(q[k]);
          g.P.push(w[0] + ox, w[2] + oz, w[1] + oy);
          g.N.push(nn[0], nn[2], nn[1]);
        }
      }
    }
    return [...groups.values()];
  }

  // ---------------------------------------------------------------- 5.18: why a shot missed, frame times, settings
  // A missed shot -> 'aim' (your crosshair wasn't on him: further off than the gun's error could explain), 'moving'
  // (the error from moving was the bigger part) or 'spray' (the recoil and the cone); null for a hit or a shot with
  // nobody in view. s: a shotLog entry ({part, off, cone, recoil, move, spread, base})
  const ON_HEAD = 1.2;                    // degrees: a crosshair this close counts as on him (a head, a bit of body)
  function why(s) {
    if (!s || s.part !== 'miss' || s.off === null || s.off === undefined) return null;
    const gun = (s.recoil || 0) + (s.cone || 0);
    if (s.off > ON_HEAD + gun) return 'aim';
    return (s.move || 0) >= (s.recoil || 0) + (s.spread || 0) + (s.base || 0) ? 'moving' : 'spray';
  }
  // a run's misses by why -> {shots, hits, aim, moving, spray} (counts)
  function whyShare(log) {
    const out = {shots: 0, hits: 0, aim: 0, moving: 0, spray: 0};
    for (const s of log || []) {
      if (!s) continue;
      out.shots++;
      if (s.part && s.part !== 'miss') out.hits++;
      const w = why(s);
      if (w) out[w]++;
    }
    return out;
  }
  // frame times (ms) -> {fps (the average), low1 (the "1 % low": the average of the slowest 1 % of frames), worst (ms)}
  function fpsStats(ms) {
    const xs = (ms || []).filter(x => x > 0 && Number.isFinite(x));
    if (!xs.length) return {fps: null, low1: null, worst: null};
    const mean = xs.reduce((a, b) => a + b, 0) / xs.length, slow = xs.slice().sort((a, b) => b - a);
    const k = Math.max(1, Math.round(xs.length / 100)), m1 = slow.slice(0, k).reduce((a, b) => a + b, 0) / k;
    return {fps: Math.round(1000 / mean), low1: Math.round(1000 / m1), worst: Math.round(slow[0] * 10) / 10};
  }
  // the vertical field of view for a horizontal one (degrees) at an aspect ratio: VALORANT keeps 103° across, so a
  // 4:3 picture shows more up and down, and stretched to a 16:9 screen everything looks wider
  const vfov = (hfov, aspect) => 2 * Math.atan(Math.tan(hfov * D2R / 2) / aspect) / D2R;
  const hfov = (vf, aspect) => 2 * Math.atan(Math.tan(vf * D2R / 2) * aspect) / D2R;

  // degrees turned per mouse count at sensitivity 1 (the games' own "yaw"); the same cm per 360° in every game
  const YAW = {valorant: 0.07, cs2: 0.022, apex: 0.022, kovaaks: 0.022, overwatch: 0.0066, cod: 0.0066, destiny2: 0.0066,
               rivals: 0.0066, finals: 0.0066, fortnite: 0.005555, r6: 0.00572957795};
  const GAMES = [['cs2', 'Counter-Strike 2 / CS:GO'], ['apex', 'Apex Legends'], ['overwatch', 'Overwatch 2'],
                 ['cod', 'Call of Duty (MW3, Warzone, BO6)'], ['destiny2', 'Destiny 2'], ['fortnite', 'Fortnite'],
                 ['r6', 'Rainbow Six Siege'], ['rivals', 'Marvel Rivals'], ['finals', 'The Finals'], ['kovaaks', "KovaaK's"]];
  function convert(sens, from, to = 'valorant') {
    if (!(sens > 0) || !YAW[from] || !YAW[to]) return null;
    return Math.round(sens * YAW[from] / YAW[to] * 1000) / 1000;
  }
  const cm360 = (sens, dpi, game = 'valorant') => (sens > 0 && dpi > 0 && YAW[game]
    ? Math.round(360 / (YAW[game] * sens) / dpi * 25.4) / 10 : null);

  // 5.164.0: the VALORANT sens at which this many mouse counts turn you by deg (the swipe test in gearcheck.js)
  const sensFor = (counts, deg = 180) => (counts > 0 ? Math.round(deg / (YAW.valorant * counts) * 1000) / 1000 : null);

  // ---------------------------------------------------------------- 5.19: enemies who shoot back
  // Per rank: react (s from seeing you to starting to aim; the same as stats/drills.py SKILLS), aim (s to put the
  // crosshair on you after that), hit (how often a shot hits you at 10 m, both standing), head (of the hits: to the
  // head), control (how well they hold a spray: 1 = every bullet as good as the first)
  const SKILLS = {
    iron: {react: 0.75, aim: 0.35, hit: 0.32, head: 0.1, control: 0.4},
    bronze: {react: 0.65, aim: 0.3, hit: 0.38, head: 0.14, control: 0.48},
    silver: {react: 0.56, aim: 0.26, hit: 0.44, head: 0.18, control: 0.55},
    gold: {react: 0.48, aim: 0.22, hit: 0.5, head: 0.22, control: 0.62},
    platinum: {react: 0.42, aim: 0.18, hit: 0.56, head: 0.27, control: 0.68},
    diamond: {react: 0.36, aim: 0.15, hit: 0.62, head: 0.32, control: 0.74},
    ascendant: {react: 0.31, aim: 0.12, hit: 0.68, head: 0.38, control: 0.8},
    immortal: {react: 0.27, aim: 0.1, hit: 0.74, head: 0.45, control: 0.86},
    radiant: {react: 0.22, aim: 0.08, hit: 0.82, head: 0.55, control: 0.92},
  };
  // the chance one of his shots hits you: ctx = {dist (m), you (your speed), him (his speed), n (his bullet in the
  // spray, 0 = the first), gun (his)}
  function botHitChance(skill, ctx) {
    const k = SKILLS[skill] || SKILLS.gold, d = Math.max(0, ctx.dist || 0);
    const far = Math.max(0.45, Math.min(1, 1 - Math.max(0, d - 10) / 60));            // further: harder
    const you = 1 - 0.35 * Math.min(1, Math.max(0, ctx.you || 0) / RUN);              // you moving: harder to hit
    const his = 1 / (1 + moveError(ctx.gun || 'Vandal', ctx.him || 0) * 0.8);          // him moving: his shots go wide
    const n = Math.max(0, ctx.n || 0);
    const spray = n < 3 ? 1 : Math.max(0.35, 1 - (n - 2) * 0.09 * (1 - k.control));    // deep in a spray: worse
    return Math.max(0, Math.min(0.97, k.hit * far * you * his * spray));
  }
  // one of his shots -> 'head' | 'body' | 'legs' | null (a miss)
  function botShot(skill, ctx, rnd = Math.random) {
    if (rnd() >= botHitChance(skill, ctx)) return null;
    const k = SKILLS[skill] || SKILLS.gold, r = rnd();
    return r < k.head ? 'head' : r > 0.92 ? 'legs' : 'body';
  }
  // how he fires: a spray up close, taps further out (or with a gun that's no good in a spray); -> seconds to the next
  function botNext(gunName, rate, dist) {
    const k = kindOf(gunName), tap = dist > 18 || k === 'sniper' || k === 'pistol' || k === 'shotgun';
    return tap ? Math.max(1 / rate, patternOf(gunName).reset * 0.9) : 1 / rate;
  }

  // 5.20: boxes on the map (your own spots' cover, and the enemies in the Creator) -> [{col, P, N}] in the agent
  // shader's order (x, z, y; map3d.js drawBoxes). items: [{c: [x, y, z] (the middle of its floor), s: [w, h, d], col}]
  const FACES = [[[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], [[0, 1, 0], [0, 0, 1], [1, 0, 0]],
                 [[0, -1, 0], [1, 0, 0], [0, 0, 1]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [0, 1, 0], [1, 0, 0]]];
  function worldBoxes(items) {
    const groups = new Map();
    for (const it of items || []) {
      const key = it.col.join(',');
      if (!groups.has(key)) groups.set(key, {col: it.col, P: [], N: []});
      const g = groups.get(key), h = [it.s[0] / 2, it.s[1] / 2, it.s[2] / 2], m = [it.c[0], it.c[1] + h[1], it.c[2]];
      for (const [n, u, v] of FACES) {
        const c = [m[0] + n[0] * h[0], m[1] + n[1] * h[1], m[2] + n[2] * h[2]];
        const corner = (a, b) => [0, 1, 2].map(k => c[k] + u[k] * h[k] * a + v[k] * h[k] * b);
        const q = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)];
        for (const k of [0, 1, 2, 0, 2, 3]) { g.P.push(q[k][0], q[k][2], q[k][1]); g.N.push(n[0], n[2], n[1]); }
      }
    }
    return [...groups.values()];
  }
  // where a ray (origin o, unit direction d) first meets one of the boxes ([{c, s}]), up to maxT -> [t, index] or null
  function boxRay(boxes, o, d, maxT = Infinity) {
    let best = null;
    (boxes || []).forEach((b, i) => {
      const lo = [b.c[0] - b.s[0] / 2, b.c[1], b.c[2] - b.s[2] / 2], hi = [b.c[0] + b.s[0] / 2, b.c[1] + b.s[1], b.c[2] + b.s[2] / 2];
      let t0 = 0, t1 = maxT;
      for (let k = 0; k < 3; k++) {
        if (Math.abs(d[k]) < 1e-12) { if (o[k] < lo[k] || o[k] > hi[k]) return; continue; }
        let ta = (lo[k] - o[k]) / d[k], tb = (hi[k] - o[k]) / d[k];
        if (ta > tb) [ta, tb] = [tb, ta];
        t0 = Math.max(t0, ta); t1 = Math.min(t1, tb);
        if (t0 > t1) return;
      }
      if (best === null || t0 < best[0]) best = [t0, i];
    });
    return best;
  }

  const api = {KIND, MOVE, PATTERNS, RUN, worldBoxes, boxRay, kindOf, patternOf, settle, spray, moveError, cone, shot, rides, sprayStats, aimed, kick,
               shape, posed, ON_HEAD, why, whyShare, fpsStats, vfov, hfov, YAW, GAMES, convert, cm360, sensFor,
               SKILLS, botHitChance, botShot, botNext};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.NexusGunFeel = api;
})(typeof window !== 'undefined' ? window : this);
