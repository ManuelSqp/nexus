// Aim drills on the real maps (Practice › Aim on maps; web/drills.py, stats/drills.py), in the 3D map of map3d.js
// with the game's animated agents (4.50). Valorant's numbers: 0.07° per mouse count × sens, 103° wide view, the
// gun's magazine, fire rate, reload, damage and zoom; hits on the agent's skeleton (head, body and arms, legs);
// walls and smokes in the way. Your own keys (keys.js); Esc always stops.
//
// Modes (C.mode):
//   death  (4.51) your death as a drill: you stand where you died, your killer comes out on his real path from the
//          replay with his gun, the round's smokes and walls where they were; beat his time.
//   hold   (4.52) hold an angle: enemies peek from the real corner (wide swing, jiggle, crouch, jump, two at once);
//          kill each before he has you for his reaction time (the difficulty).
//   attack (4.52) you peek: you move (your keys, Valorant's speeds and stopping) and take the spot from the
//          defenders on their usual places; shots while moving go wide, the drill shows how fast you stopped.
//   track  (4.52) an enemy strafes (ADAD) where fights happen; stay on his head for 30 s.
//   clear  (4.52) walk the attackers' route onto a site; each hiding place is checked as it opens (your crosshair
//          on it, at head height?), some have an enemy.
//   entry  (4.54) first onto a site: the attackers' route in, defenders on the places they hid (one of them swings
//          you when you get close); take the site.
//   retake (4.54) the spike is down: come in on the defenders' real way back, kill the attackers on their post-plant
//          places and defuse (hold your key; half a defuse stays) before it goes off.
//   postplant (4.54) you play the spike after the plant: the retakers come in on their real routes, at their real
//          speed; kill each before he has you, and before anyone defuses.
// 4.56: the enemies use their utility (hold, attack, entry, retake, post-plant): what their side really threw around
// these fights in your replays (one round's worth a rep), at its real time: smokes and walls block sight, a flash
// blinds you if you look at it, mollies burn you (you have 150), slows slow you, recon and traps reveal you (they
// pre-aim: quicker, and they don't need to be looking your way).
// 4.58: your own abilities (hold, attack, entry, retake, post-plant; the agent you pick on the spot): C, Q and E on
// your keys, quick-cast where you aim (stats/kits.py says what each one is): smokes and walls block their sight,
// a flash blinds whoever looks at it (you too), a molly burns them (and you), a concuss / nearsight / tether stops
// them fighting you for a moment, recon and traps reveal them, a dash / teleport / anchor moves you.
// 4.72: retakes like in the game: the attackers hold a crossfire on the spike, one of them shifts after a few
// seconds, and a defuse is heard (whoever can't see you peeks the spike: tap it to bait them). After a lost duel
// (every drill) a few seconds of replay from your killer's eyes: what he saw of you, and why you lost it
// (drillai.js: the attackers' plan, the replay's path and the reasons).
// 4.77: crosshair placement ("place"): you're walked along the attackers' route onto the site (only your mouse to
// think about); every hiding place shows a head the moment it comes into view, and where your crosshair was right
// then counts (degrees off, above or below). A rep: the median of them (drillai.js placeError, placeSummary).
// 4.81: lineups ("lineup"): practice: each rep starts a few metres from one of your saved lineups; walk to its spot,
// aim and throw (your shoot key): how far you stood from the spot and how many degrees your aim was off. Record
// (C.record): walk anywhere, aim, and your shoot key saves where you stand and look as the lineup.
// 4.94: walk the map ("walk"): the map's callouts on the real map. Each rep names one ("Go to B Main"); walk there
// with your keys. It counts the moment you're in its area (or within a few metres of its point); after 20 s it shows
// on the minimap, after 60 s the rep is missed and you're put there. Each rep starts where the last one ended, so it's
// a walk through the map. No shooting, no reading against the clock: the callout stays on the screen.
// The spots and routes come from the fights in all replays of the map (stats/drills.py spots()).
// 5.17: the guns feel like guns (gunfeel.js): recoil and spray (the crosshair rides it, the gun settles when you tap),
// first-shot accuracy, the error from moving per kind of gun, counter-strafing (the opposite key brakes harder than
// letting go), and the gun in your hand (Options: show it, left-handed; the crosshair can show the firing error).
// Every shot is kept (shotLog: how far into the spray, how fast you moved, how far your crosshair was off his head).
// 5.18: the live error graph (each shot: the gun's error from moving and from the spray, and how far off your
// crosshair was; why each miss happened), an FPS meter with 1 % lows, and video settings: render scale, 4:3
// stretched (103° across, like the game), the gun's field of view.
// 5.19: they shoot back (O.skill, Iron to Radiant): after their reaction and aim time they fire their gun at you, a
// spray up close and taps further out; how often they hit depends on their skill, the distance, and how fast you and
// they move; you have 150 (a headshot from a rifle is enough). Two more ways to peek: strafe (ADAD at the corner,
// stopping to shoot) and rush (he runs at you).
// 5.20: your own spots. "create": the Creator on a real map: walk it, aim, and your shoot key puts a box, a tall box,
// a wall (across your view) or an enemy with a role (holds, peeks, strafes, rushes) where you aim, or marks where you
// stand; right click takes away what you aim at; Esc to name and save it. "custom": your spot as a drill: the boxes
// block sight, shots and feet (peekers hide behind them), each enemy plays his role.
// 5.21: your own crosshair (the Aim trainer's: from VALORANT with the Nexus app), drawn like the game (crosshair.js);
// with "firing error" its lines open up.
// 5.22: the game's own gun in your hand (its model from the server, the boxes only until it's loaded or when there's
// none), and the enemies drawn like the game shows them: a neutral body with a glow in your enemy highlight colour
// (Options: "Enemies in one solid colour" for the old look).
(function () {
  'use strict';
  const C = window.NEXUS_MAP3D;
  if (!C || !C.drill) return;
  const MODE = C.mode || 'death', D = C.drill, SP = C.spot || null, O = C.opts || {};
  const NM = window.NexusMotion, KB = window.NexusKeys, AI = window.NexusDrillAI;
  const GF = window.NexusGunFeel;            // 5.17
  const $ = id => document.getElementById(id);
  const T = s => (window.vcT ? window.vcT(s) : s);
  const V = () => window.nexusMap3D;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const D2R = Math.PI / 180, YAW = 0.07, VFOV = 70.53;
  const EYE = 1.85, EYE_CROUCH = 1.35, MAP_EYE = 1.6;   // your eyes above your feet; map3d.js adds MAP_EYE
  const HEAD_R = 0.14, BODY_R = 0.2, ARM_R = 0.07, LEG_R = 0.1;
  const WATCH = 0.35;                       // "watch how he did it": this fast
  // 4.87: your enemy colour (the trainer's Target colours), else the red
  const hexRgb = hx => /^#[0-9a-f]{6}$/i.test(hx || '') ? [1, 3, 5].map(i => parseInt(hx.slice(i, i + 2), 16) / 255) : null;
  const ENEMY = hexRgb((C.targets || {}).enemy) || [0.86, 0.3, 0.36];
  const HEAD_ON = hexRgb((C.targets || {}).color) || [1, 0.22, 0.28];
  // moving like Valorant (m/s): running, walking, crouching; how fast you speed up and stop (5.17: COUNTER when you
  // press the opposite key: a counter-strafe); above ACCURATE a rifle's shots go wide (gunfeel.js: per kind of gun;
  // without it, up to SPREAD degrees at full speed)
  const RUN = 6.75, WALK = 3.6, CROUCH = 2.4, ACCEL = 40, STOP = 55, COUNTER = 90, ACCURATE = 1.75, SPREAD = 6;
  const CS_S = 0.35;                        // s: a shot this soon after a counter-strafe counts as one
  const CREATE = MODE === 'create', CUSTOM = MODE === 'custom';   // 5.20: the Creator, your own spot as a drill
  const RANGE = MODE === 'range';                                  // 5.26: the practice range
  const MOVING = MODE === 'attack' || MODE === 'clear' || MODE === 'entry' || MODE === 'retake' || MODE === 'lineup' || MODE === 'walk' || CREATE || CUSTOM || RANGE;
  const MY = C.myspot || null;
  const BOXES = ((MY && MY.boxes) || []).map(b => ({c: b.c.slice(), s: b.s.slice()}));
  const BOTS = ((MY && MY.bots) || []).map(b => ({p: b.p.slice(), yaw: b.yaw, role: b.role, crouch: !!b.crouch}));
  const TOOLS = ['box', 'tall', 'wall', 'hold', 'peek', 'strafe', 'rush', 'stand'];
  const TOOL_NAME = {box: 'Box', tall: 'Tall box', wall: 'Wall', hold: 'Holds', peek: 'Peeks', strafe: 'Strafes', rush: 'Rushes', stand: 'Your spot'};
  const BOX_COL = [0.5, 0.53, 0.6], ROLE_COL = {hold: [1, 0.82, 0.4], peek: [1, 0.42, 0.55], strafe: [0.69, 0.59, 0.99], rush: [1, 0.6, 0.3]};
  const WALKS = MODE === 'walk';            // 4.94: walk the map
  const WALK_HINT = 20, WALK_OUT = 60, WALK_NEAR = 3.5, WALK_MIN = 14;   // s, s, m (there), m (a target this far at least)
  const SPIKE = MODE === 'retake' || MODE === 'postplant';
  const PLACE = MODE === 'place';
  const PLACE_SPEED = 3.6, PLACE_SHOW = 1.4;   // walked at walking speed; a head stays this long (or until shot)
  const ROUTE = MODE === 'clear' || MODE === 'entry' || PLACE;     // the modes on an attackers' route
  const LINEUP = MODE === 'lineup', RECORD = LINEUP && !!C.record;
  const LU_POS = 0.6;                       // metres: further from the spot than this, the lineup is missed
  const DEG = PLACE || LINEUP;              // reps in degrees, lower is better
  const LU = (C.lineups || []).slice().sort(() => Math.random() - 0.5);
  const NFOES = O.foes || 2, DEFUSE = O.defuse || 7;
  const canvas = $('m3-canvas');
  let keys = KB.normalize(C.keys, C.defaults);
  // 5.17: gun (your gun in your hand), left (left-handed), fe (the crosshair shows the firing error)
  // 5.18: graph (the live error graph), fps (the meter), res (render scale), stretch (4:3 stretched)
  // 5.23.1: no field of view of its own for the gun any more: VALORANT has none, the gun is drawn with the game's
  const opt = {speed: 1, heads: true, reps: O.reps || 10, replay: true, gun: true, left: false, fe: false,
               graph: true, fps: false, res: 1, stretch: false, myxh: true, solid: false, arms: ''};   // 5.21: myxh; 5.22: solid; 5.23: arms
  const SHARED = ['heads', 'replay', 'gun', 'left', 'fe', 'graph', 'fps', 'res', 'stretch', 'myxh', 'solid', 'arms'];   // kept for every kind of drill (the rest: your deaths only)
  if (MODE === 'death') try { Object.assign(opt, JSON.parse(localStorage.getItem('nexus.drill') || '{}')); } catch (e) {}
  else try {
    const o = JSON.parse(localStorage.getItem('nexus.drill') || '{}');
    opt.heads = o.heads !== false; opt.replay = o.replay !== false;
    opt.gun = o.gun !== false; opt.left = o.left === true; opt.fe = o.fe === true;
    opt.graph = o.graph !== false; opt.fps = o.fps === true; opt.stretch = o.stretch === true; opt.myxh = o.myxh !== false; opt.solid = o.solid === true;
    if ([0.5, 0.75, 1].includes(o.res)) opt.res = o.res;
    if (typeof o.arms === 'string') opt.arms = o.arms;
  } catch (e) {}
  delete opt.vmfov;                         // 5.23.1: saved by older versions, no longer an option
  const saveOpt = () => {
    try {
      const old = JSON.parse(localStorage.getItem('nexus.drill') || '{}');
      const mine = Object.fromEntries(SHARED.map(k => [k, opt[k]]));
      localStorage.setItem('nexus.drill', JSON.stringify(MODE === 'death' ? opt : Object.assign(old, mine)));
    } catch (e) {}
  };
  const REPLAY_S = 3, REPLAY_SPEED = 0.75, TRAIL_S = 4;   // the death replay: the last 3 s, a bit slowed down
  const ME_COL = [0.18, 0.77, 0.7];
  // 5.26: the gun in your hands can change (the range: 1 your gun, 2 your sidearm)
  let gun = C.gun;
  const HP = C.hp || 150, PRIMARY = C.gun, SIDE = C.sidearm || null;
  // 5.23: the game's first-person view (stats/fprig.py): {idles: {gun: URL}, arms: {agent: URL}}
  const FP = C.fp || {idles: {}, arms: {}};
  const GUN_STATS = C.gun_stats || {};      // 5.22: every gun's numbers (C.guns: their models, once the server has them)
  // 5.19: the enemies' skill: they shoot back (null: the classic drill, they get you after their reaction time)
  const SKILL = GF && O.skill && GF.SKILLS[O.skill] && MODE !== 'death' && MODE !== 'track' && MODE !== 'place' ? O.skill : null;
  const react = SKILL ? GF.SKILLS[SKILL].react : O.react || 0.6;
  const UTIL = !!O.util && MODE !== 'death';
  const ENEMY_SIDE = {hold: 'a', attack: 'd', entry: 'd', retake: 'a', postplant: 'd'}[MODE] || null;
  const HP_ME = 150;                        // 100 + heavy shields
  // molly damage a second (close to the game's); anything else that burns: DPS_DEFAULT
  const DPS = {Brimstone: 60, Phoenix: 60, 'KAY/O': 60, Killjoy: 45, Viper: 24, Raze: 55, Gekko: 40, Tejo: 50, Vyse: 40};
  const DPS_DEFAULT = 40, SLOW = 0.5, REVEAL_REACT = 0.6, SOLID_A = 1.8;
  const KIT = O.kit || null, AGENT = O.agent || '';
  const SLOT_OF = {ab_c: 'C', ab_q: 'Q', ab_e: 'E'};
  const AGENTS = Object.keys(C.agents || {});
  const RIFLES = ['Vandal', 'Phantom', 'Vandal', 'Phantom', 'Spectre', 'Sheriff'];
  // 5.47: the daily challenge: each enemy of the day (the first, the second, …) comes from the same random numbers for
  // everyone (mulberry32, seeded with the day and his number); otherwise Math.random
  const seeded = s => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  let rnd = Math.random;
  const pick = a => a[Math.floor(rnd() * a.length)];
  const S = {phase: 'loading', R: null, t: 0, t0: 0, reps: [], foes: [], yaw: 0, pitch: 0, ammo: gun.mag, reload: 0,
             next: 0, firing: false, ads: false, first: null, firsts: {head: 0, body: 0, legs: 0, miss: 0}, offs: [],
             flash: 0, until: 0, msg: '', lastT: 0, paused: false, saved: false, held: new Set(), dead: false,
             me: {x: 0, y: 0, z: 0, vx: 0, vz: 0, crouch: false, still: 0}, styles: {}, shots: [], track: null,
             hides: [], deaths: 0, kills: 0, spike: null, defusing: false, lefts: [],
             U: [], hp: HP_ME, revealed: 0, slowed: false, burnt: 0, utilReps: 0, teamUtil: 0,
             kit: {}, anchor: {}, tp: null, fast: 0, fastMult: 1, casts: 0, toast: '', toastT: 0,
             trail: [], rp: null, heard: false,
             spray: 0, lastShot: -9, kick: {back: 0, up: 0}, adsT: 0, shotLog: [], bob: 0,   // 5.17
             frames: [], lastFrame: 0,                                                       // 5.18
             hurt: 0, hits: [], hpLeft: [],                                                  // 5.19
             tool: 0, stand: null, boxVer: 0, dirty: false, spotId: MY ? MY.id : ''};        // 5.20

  // ------------------------------------------------------------------------------------------ where you stand
  function home() {                       // where a rep starts: [x, y, z, yaw]
    if (MODE === 'death') return D.me;
    if (CREATE) return S.stand || C.start;                 // 5.20: the Creator: your spot (or the map's start)
    if (CUSTOM) return [...MY.stand, MY.yaw];
    if (LINEUP) return RECORD || !LU.length ? C.start : lineupStart(curLU());
    if (WALKS) return S.walkFrom || C.start || walkStart();
    if (RANGE) return C.start || walkStart();          // 5.26: the map's start
    if (MODE === 'attack') return SP._start || [...SP.start, SP.start_yaw];
    if (ROUTE) {
      const i = SP._from || 0, p = SP.route[i];
      return [p[0], p[1], p[2], yawTo(p, SP.route[Math.min(SP.route.length - 1, i + 4)])];
    }
    if (MODE === 'retake') {                // the start of the way back in, looking along it
      const R = myRoute(), p = R[0], q = R.find(x => Math.hypot(x[0] - p[0], x[2] - p[2]) > 2) || SP.plant;
      return [p[0], p[1], p[2], yawTo(p, q)];
    }
    if (MODE === 'postplant') return SP._posts[S.reps.length % SP._posts.length];
    return SP._stand || [...SP.hold, SP.hold_yaw];
  }
  // retake: one of the defenders' ways back in, rep by rep
  const myRoute = () => SP.routes[S.reps.length % SP.routes.length].path;
  // post-plant: the places attackers played the spike from (the three most used, rep by rep), looking where the
  // retakers first show up
  function postStands() {
    return SP.posts.slice(0, 3).map(p => {
      const e = [p[0], p[1] + EYE, p[2]];
      let q = null;
      for (const r of SP.routes) { q = r.path.find(x => V().visible(e, [x[0], x[1] + 1.6, x[2]])); if (q) break; }
      return [p[0], p[1], p[2], yawTo(p, q || SP.routes[0].path[SP.routes[0].path.length - 1])];
    });
  }
  // attacking: start on the attackers' route, as close as can be but out of the defenders' sight
  function attackStart() {
    const defs = SP.defs.slice(0, 3), unseen = p => defs.every(d => !V().visible([d[0], d[1] + 1.75, d[2]], [p[0], p[1] + 1.85, p[2]]) &&
                                                                       !V().visible([d[0], d[1] + 1.75, d[2]], [p[0], p[1] + 1.1, p[2]]));
    const pts = [SP.start, ...SP.route.slice().reverse()];
    const p = pts.find(unseen) || SP.route[0] || SP.start;
    return [p[0], p[1], p[2], yawTo(p, SP.hold)];
  }
  // clear a site: start on the route as late as can be while no hiding place can be seen yet
  function clearStart() {
    const R = SP.route;
    for (let i = R.length - 1; i >= 0; i--) {
      const e = [R[i][0], R[i][1] + EYE, R[i][2]];
      if (SP.hides.every(h => !V().visible(e, [h[0], h[1] + 1.95, h[2]]))) return Math.max(0, i - 2);  // a step back
    }
    return 0;
  }
  // entry: only hiding places you can see from somewhere on the way in (one you'd never find isn't a fair fight)
  function fairHides() {
    const R = SP.route.slice(SP._from || 0), out = [];
    SP.hides.forEach((h, i) => {
      const head = [h[0], h[1] + 1.6, h[2]];
      if (R.some(q => V().visible([q[0], q[1] + EYE, q[2]], head))) out.push(i);
    });
    return out.length ? out : SP.hides.map((h, i) => i);
  }
  // hold, track: where the defender stood may be right behind a box (he crouched, or the replay's position is a bit
  // off): stand where the corners can be seen, as close as can be, looking at the first one
  function stand() {
    const h = [...SP.hold, SP.hold_yaw];
    const opens = (x, y, z) => SP.peeks.filter(P => V().visible([x, y + EYE, z], [P[0], P[1] + 1.6, P[2]]));
    let best = [opens(h[0], h[1], h[2]), h];
    for (const r of [0.5, 1, 1.5, 2, 3]) {
      if (best[0].length) break;
      for (let k = 0; k < 12; k++) {
        const a = k / 12 * 2 * Math.PI, x = h[0] + Math.cos(a) * r, z = h[2] + Math.sin(a) * r, y = floor(x, z, h[1]);
        if (y === null || Math.abs(y - h[1]) > 0.5 || V().blocked(x, z, y)) continue;
        const o = opens(x, y, z);
        if (o.length > best[0].length) best = [o, [x, y, z, h[3]]];
      }
    }
    const [o, at] = best;
    if (o.length) at[3] = yawTo(at, o[0]);
    return at;
  }
  const eyeH = () => (S.me.crouch ? EYE_CROUCH : EYE);
  const eye = () => [S.me.x, S.me.y + eyeH(), S.me.z];
  const look = () => [Math.sin(S.yaw) * Math.cos(S.pitch), Math.sin(S.pitch), -Math.cos(S.yaw) * Math.cos(S.pitch)];
  const zoom = () => (S.ads ? gun.zoom || 1 : 1);
  const speed = () => Math.hypot(S.me.vx, S.me.vz);

  // ------------------------------------------------------------------------------------------ geometry
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const add = (a, b, k) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const norm = v => { const L = Math.hypot(...v) || 1; return [v[0] / L, v[1] / L, v[2] / L]; };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const angleTo = (p, from = eye(), dir = look()) => Math.acos(Math.max(-1, Math.min(1, dot(dir, norm(sub(p, from)))))) / D2R;
  const yawTo = (a, b) => Math.atan2(b[0] - a[0], -(b[2] - a[2]));
  function rayCapsule(o, d, a, b, r) {      // -> distance along the ray to the capsule a–b (radius r), or null
    const u = sub(b, a), cc = dot(u, u) || 1e-9;
    let best = null;
    for (let i = 0; i <= 8; i++) {          // closest approach: a few steps along the segment, then refined
      const s = i / 8, q = add(a, u, s), t = Math.max(0, dot(sub(q, o), d)), p = add(o, d, t), dd = dot(sub(p, q), sub(p, q));
      if (best === null || dd < best[1]) best = [t, dd, s];
    }
    let [t, dd] = best;
    for (let k = 0; k < 3; k++) {
      const p = add(o, d, t);
      const s = Math.max(0, Math.min(1, dot(sub(p, a), u) / cc));
      const q = add(a, u, s);
      t = Math.max(0, dot(sub(q, o), d));
      const p2 = add(o, d, t); dd = dot(sub(p2, q), sub(p2, q));
    }
    if (dd > r * r) return null;
    return Math.max(0, t - Math.sqrt(r * r - dd));
  }
  const floor = (x, z, y) => {               // 5.20: on top of a box you can step onto, too
    let f = V().floorAt(x, z, y + 0.6);
    for (const b of BOXES) {
      const top = b.c[1] + b.s[1];
      if (Math.abs(x - b.c[0]) <= b.s[0] / 2 && Math.abs(z - b.c[2]) <= b.s[2] / 2 && top <= y + 0.6 && (f === null || top > f)) f = top;
    }
    return f === null ? null : f;
  };
  // 5.20: your own spot's boxes in the way: of sight and shots (boxBetween), of your feet (inBox: a box you can't step on)
  const boxBetween = (a, b) => {
    if (!BOXES.length) return false;
    const v = sub(b, a), L = Math.hypot(...v);
    return L > 1e-6 && GF.boxRay(BOXES, a, [v[0] / L, v[1] / L, v[2] / L], L) !== null;
  };
  const inBox = (x, z, y) => BOXES.some(b => Math.abs(x - b.c[0]) < b.s[0] / 2 + 0.3 && Math.abs(z - b.c[2]) < b.s[2] / 2 + 0.3 &&
                                              b.c[1] < y + 1.8 && b.c[1] + b.s[1] > y + 0.6);

  // ------------------------------------------------------------------------------------------ the enemies
  // A foe: {key, agent, url, weapon, path ([t, x, y, z, yaw] samples, like a replay's), seen (when you could first
  // see him), sees (since when he has you), dead {t, wall}, hp, style, fov (defenders only see ahead)}
  const foeAt = (f, t) => NM.atClamped(f.path, t);
  function hitboxes(f) {                    // [[part, a, b, r], …] on the map
    const b = V().bones && V().bones(f.key);
    const p = foeAt(f, f.dead ? f.dead.t : S.t);
    if (!b || !b.Head) {                    // no animations: a standing body
      const x = p[0], y = p[1], z = p[2];
      return [['head', [x, y + 1.97, z], [x, y + 1.97, z], HEAD_R], ['body', [x, y + 1.05, z], [x, y + 1.7, z], BODY_R],
              ['legs', [x, y + 0.1, z], [x, y + 0.95, z], LEG_R * 1.6]];
    }
    const up = sub(b.Head, b.Neck), n = Math.hypot(...up) || 1, hc = add(b.Head, up, 0.09 / n);
    const out = [['head', hc, hc, HEAD_R], ['body', b.Pelvis, b.Spine4, BODY_R], ['body', b.Spine4, b.Neck, BODY_R * 0.8]];
    for (const s of ['L', 'R']) {
      out.push(['body', b[s + '_Shoulder'], b[s + '_Elbow'], ARM_R], ['body', b[s + '_Elbow'], b[s + '_Hand'], ARM_R]);
      out.push(['legs', b[s + '_Hip'], b[s + '_Knee'], LEG_R], ['legs', b[s + '_Knee'], b[s + '_Foot'], LEG_R * 0.85]);
    }
    return out.filter(h => h[1] && h[2]);
  }
  const utilList = () => (S.R ? S.R.util || [] : S.U);       // a death drill: the round's; else their utility (4.56)
  function smokes() { return NM.utilObjects(utilList(), S.t, C.util_col).filter(o => o.block); }
  function throughSmoke(a, b) {             // a line from a to b goes through a smoke or a wall
    const d = sub(b, a), L = Math.hypot(...d) || 1, u = [d[0] / L, d[1] / L, d[2] / L];
    for (const s of smokes()) {
      const r = s.r * Math.max(...(s.sc || [1, 1, 1])) * 0.92, c = [s.x, s.y, s.z];
      const t = Math.max(0, Math.min(L, dot(sub(c, a), u))), p = add(a, u, t);
      if (dot(sub(p, c), sub(p, c)) < r * r) return true;
    }
    return false;
  }
  const clear = (a, b) => V().visible(a, b) && !throughSmoke(a, b) && !boxBetween(a, b);
  const hiding = f => (f.appear !== undefined && S.t < f.appear) || (f.gone !== undefined && S.t >= f.gone && !f.dead);   // not there (yet / any more)
  function seenBy(f) {                      // can you see him (head or chest)?
    if (hiding(f)) return false;
    const hb = hitboxes(f), hd = hb[0], chest = hb.find(h => h[0] === 'body');
    return (hd && clear(eye(), hd[1])) || (chest && clear(eye(), chest[2]));
  }
  function seesMe(f) {                      // can he see you (from his eyes, ahead of him when he holds a spot)?
    if (hiding(f)) return false;
    if (S.t < (f.blind || 0) || S.t < (f.daze || 0)) return false;    // flashed, concussed, caught (4.58)
    const p = foeAt(f, S.t), e = [p[0], p[1] + 1.75, p[2]];
    if (f.fov && !(S.t < S.revealed)) {        // revealed: they know where you are
      const d = norm([S.me.x - p[0], 0, S.me.z - p[2]]), fwd = [Math.sin(p[3]), 0, -Math.cos(p[3])];
      if (dot(d, fwd) < Math.cos(f.fov * D2R)) return false;
    }
    return clear(e, eye()) || clear(e, [S.me.x, S.me.y + 1.1, S.me.z]);
  }
  function prepPath(path) {
    const floors = path.map(r => r[6]);                  // our paths know the floor (crouching = lower than it)
    NM.prep({p: path});
    path.forEach((r, k) => { if (floors[k] !== undefined) r[6] = floors[k]; });
    return path;
  }
  function foe(i, path, extra = {}) {
    const agent = extra.agent || pick(AGENTS.length ? AGENTS : ['']);
    prepPath(path);
    return Object.assign({key: 100 + i, agent, url: (C.agents || {})[agent], weapon: pick(RIFLES), path, seen: null,
                          sees: null, dead: null, hp: HP}, extra);
  }
  const still = (p, yaw, crouch = false) => {           // a defender holding a place (crouched: lower, see motion.js)
    const y = p[1] - (crouch ? 0.45 : 0);
    return [[-1, p[0], y, p[2], yaw, 0, p[1]], [999, p[0], y, p[2], yaw, 0, p[1]]];
  };
  const seeFrom = (a, p) => V().visible(a, p) && !boxBetween(a, p);
  // a peek out of the corner at P: where he hides (behind cover, a few metres to the side), where the corner opens,
  // and his path for the style
  function peekPath(P, style, delay) {
    const H = eye(), dx = P[0] - H[0], dz = P[2] - H[2], L = Math.hypot(dx, dz) || 1;
    const u = [-dz / L, dx / L];                        // to the side
    const hidden = q => !seeFrom(H, [q[0], q[1] + 1.8, q[2]]) && !seeFrom(H, [q[0], q[1] + 1.1, q[2]]);
    let Q = null;
    for (const s of [0.6, 1, 1.5, 2, 2.5, 3, 4, 5]) {
      for (const sg of [1, -1]) {
        const x = P[0] + u[0] * s * sg, z = P[2] + u[1] * s * sg, y = floor(x, z, P[1]);
        if (y === null || V().blocked(x, z, y)) continue;
        if (hidden([x, y, z])) { Q = [x, y, z]; break; }
      }
      if (Q) break;
    }
    if (!Q) {                                            // no side cover: back off behind the corner
      for (const s of [1, 2, 3, 4, 6]) {
        const x = P[0] + dx / L * s, z = P[2] + dz / L * s, y = floor(x, z, P[1]);
        if (y !== null && hidden([x, y, z])) { Q = [x, y, z]; break; }
      }
    }
    if (!Q) Q = P.slice();
    const od = norm([P[0] - Q[0], 0, P[2] - Q[2]]);
    let E = Q.slice();                                    // where he first shows
    for (let s = 0; s < 6; s += 0.1) {
      const x = Q[0] + od[0] * s, z = Q[2] + od[2] * s, y = floor(x, z, E[1]);
      if (y === null) break;
      E = [x, y, z];
      if (!hidden(E)) break;
    }
    const out = [];
    let t = 0, cur = Q.slice();
    const push = (p, dy = 0) => out.push([t, p[0], p[1] + dy, p[2], yawTo(p, H), 0, p[1]]);
    const go = (to, sp, dyf = null) => {                   // in a line at sp m/s (dyf(k): a height on the way)
      const d = Math.hypot(to[0] - cur[0], to[2] - cur[2]), n = Math.max(1, Math.ceil(d / (sp * 0.05)));
      for (let i = 1; i <= n; i++) {
        const k = i / n, x = cur[0] + (to[0] - cur[0]) * k, z = cur[2] + (to[2] - cur[2]) * k;
        const y = floor(x, z, cur[1]) ?? cur[1];
        t += d / sp / n; push([x, y, z], dyf ? dyf(k) : 0);
      }
      cur = [to[0], floor(to[0], to[2], cur[1]) ?? to[1], to[2]];
    };
    const wait = s => { t += s; push(cur); };
    const past = m => { const x = E[0] + od[0] * m, z = E[2] + od[2] * m, y = floor(x, z, E[1]); return y === null ? E.slice() : [x, y, z]; };
    t = -1; push(Q); t = delay; push(Q);
    if (style === 'jiggle') { go(past(0.45), RUN); go(Q, RUN); wait(0.3 + rnd() * 0.4); go(past(2.2), RUN); }
    else if (style === 'crouch') go(past(0.9), CROUCH, () => -0.45);
    else if (style === 'jump') { go(past(1.3), RUN, k => 1.1 * Math.sin(Math.PI * k)); go(Q, RUN); wait(0.4); go(past(2.2), RUN); }
    else if (style === 'strafe') {                         // 5.19: out, then ADAD at the corner (stopping to shoot)
      go(past(1.2), RUN);
      for (let i = 0; i < 10; i++) { wait(0.18 + rnd() * 0.3); go(past(i % 2 ? 1.3 : 0.35), RUN); }
    } else if (style === 'rush') {                         // 5.19: out, and straight at you, at a run
      go(past(1.6), RUN);
      const dx2 = H[0] - cur[0], dz2 = H[2] - cur[2], L2 = Math.hypot(dx2, dz2) || 1;
      let to = null;
      for (let s = 0.5; s <= L2 - 3; s += 0.5) {
        const x = cur[0] + dx2 / L2 * s, z = cur[2] + dz2 / L2 * s, y = floor(x, z, cur[1]);
        if (y === null || V().blocked(x, z, y)) break;
        to = [x, y, z];
      }
      if (to) go(to, RUN);
    } else go(past(2.2), RUN);                            // wide swing
    if (style === 'crouch') { t += 30; push(cur, -0.45); } else wait(30);
    return out;
  }
  // tracking: he strafes left and right (ADAD) across the line to the spot, as far as the floor and your view go
  function trackPath(P, secs) {
    const H = eye(), dx = P[0] - H[0], dz = P[2] - H[2], L = Math.hypot(dx, dz) || 1, u = [-dz / L, dx / L];
    const reach = sg => {
      let ok = 0;
      for (let s = 0.25; s <= 3.5; s += 0.25) {
        const x = P[0] + u[0] * s * sg, z = P[2] + u[1] * s * sg, y = floor(x, z, P[1]);
        if (y === null || V().blocked(x, z, y) || !seeFrom(H, [x, y + 1.8, z])) break;
        ok = s;
      }
      return ok;
    };
    let lo = -reach(-1), hi = reach(1);
    if (hi - lo < 1.5) { lo = -1.5; hi = 1.5; }          // no room on the map: strafe anyway
    const top = {easy: 3.0, medium: 5.0, hard: RUN, pro: RUN}[O.diff] || 5.0;
    const seg = {easy: [0.5, 1.1], medium: [0.3, 0.8], hard: [0.2, 0.6], pro: [0.15, 0.45]}[O.diff] || [0.3, 0.8];
    const out = [], dt = 1 / 30;
    let s = 0, v = 0, dir = 1, left = 0;
    for (let t = 0; t <= secs + 0.5; t += dt) {
      if (left <= 0) { dir = Math.random() < 0.8 ? -dir : dir; left = seg[0] + Math.random() * (seg[1] - seg[0]); }
      if (s >= hi - 0.05) dir = -1;
      if (s <= lo + 0.05) dir = 1;
      const target = dir * top, a = Math.sign(target) === Math.sign(v) || v === 0 ? ACCEL : STOP;
      v += Math.max(-a * dt, Math.min(a * dt, target - v));
      s = Math.max(lo, Math.min(hi, s + v * dt)); left -= dt;
      const x = P[0] + u[0] * s, z = P[2] + u[1] * s, y = floor(x, z, P[1]) ?? P[1];
      out.push([t, x, y, z, yawTo([x, y, z], H)]);
    }
    return out;
  }

  // post-plant: a retaker on his real way in (a point every half second, at his real speed), then straight to the
  // spike and down on it to defuse; f.at: when he gets there
  function retakePath(R, delay) {
    const out = [], row = (t, p, yaw, dy = 0) => out.push([t, p[0], p[1] + dy, p[2], yaw, 0, p[1]]);
    let yaw = yawTo(R[0], R.find(q => Math.hypot(q[0] - R[0][0], q[2] - R[0][2]) > 1) || SP.plant);
    row(-1, R[0], yaw);
    R.forEach((q, i) => {
      const n = R[i + 1];
      if (n && Math.hypot(n[0] - q[0], n[2] - q[2]) > 0.05) yaw = yawTo(q, n);
      row(delay + i * 0.5, q, yaw);
    });
    let t = delay + (R.length - 1) * 0.5, cur = R[R.length - 1].slice();
    const P = SP.plant, d = Math.hypot(P[0] - cur[0], P[2] - cur[2]), n = Math.max(1, Math.ceil(d / (RUN * 0.1)));
    yaw = yawTo(cur, P);
    for (let i = 1; i <= n; i++) {
      const k = i / n, x = cur[0] + (P[0] - cur[0]) * k, z = cur[2] + (P[2] - cur[2]) * k;
      t += d / RUN / n; row(t, [x, floor(x, z, cur[1]) ?? cur[1], z], yaw);
    }
    const at = t, end = [P[0], floor(P[0], P[2], cur[1]) ?? P[1], P[2]];
    row(t + 0.3, end, yaw, -0.45); row(t + 60, end, yaw, -0.45);
    return [out, at];
  }
  // entry: the defender who swings you when you get close (he heard you): out of his place towards you, at a run
  function swing(f, delay = 0) {          // 4.72: delay: he reacts to a sound first
    const p = foeAt(f, S.t), dx = S.me.x - p[0], dz = S.me.z - p[2], L = Math.hypot(dx, dz) || 1;
    const fl = floor(p[0], p[2], p[1]) ?? p[1];
    const before = (f.path || []).filter(r => r[0] < S.t).map(r => r.slice(0, 7));   // kept for the death replay
    const out = [...(before.length ? before : [[-1, p[0], fl, p[2], p[3], 0, fl]]), ...(delay > 0 ? [[S.t, p[0], p[1], p[2], p[3], 0, fl]] : []),
                 [S.t + delay, p[0], fl, p[2], yawTo(p, eye()), 0, fl]];
    let cur = [p[0], fl, p[2]], t = S.t + delay;
    for (let s = 0.2; s <= 2.4; s += 0.2) {
      const x = p[0] + dx / L * s, z = p[2] + dz / L * s, y = floor(x, z, cur[1]);
      if (y === null || V().blocked(x, z, y)) break;
      t += 0.2 / RUN; cur = [x, y, z];
      out.push([t, x, y, z, yawTo(cur, eye()), 0, y]);
    }
    out.push([t + 60, cur[0], cur[1], cur[2], yawTo(cur, eye()), 0, cur[1]]);
    f.path = prepPath(out); f.swing = 'done';
  }

  // 4.72 retake: an attacker who shifts: on his place until at, then walks (quietly) to the other place and holds
  // there, looking where retakers come from
  function shiftPath(from, to, at, R, crouch) {
    const y0 = from[1] - (crouch ? 0.45 : 0), yaw0 = yawTo(from, nearestOn(R, from));
    const out = [[-1, from[0], y0, from[2], yaw0, 0, from[1]], [at, from[0], y0, from[2], yaw0, 0, from[1]]];
    const d = Math.hypot(to[0] - from[0], to[2] - from[2]), n = Math.max(1, Math.ceil(d / 0.2)), yaw = yawTo(from, to);
    let t = at, cur = from.slice();
    for (let i = 1; i <= n; i++) {
      const k = i / n, x = from[0] + (to[0] - from[0]) * k, z = from[2] + (to[2] - from[2]) * k, y = floor(x, z, cur[1]);
      if (y === null || V().blocked(x, z, y)) break;
      t += d / n / WALK; cur = [x, y, z];
      out.push([t, x, y, z, yaw, 0, y]);
    }
    const look = yawTo(cur, nearestOn(R, cur));
    out.push([t + 0.3, cur[0], cur[1], cur[2], look, 0, cur[1]], [t + 999, cur[0], cur[1], cur[2], look, 0, cur[1]]);
    return out;
  }
  // a defuse is heard: whoever can't see you peeks the spike (a moment to react, then a swing at a run)
  function heard() {
    S.heard = true;
    for (const f of S.foes) if (!f.dead && f.swing !== 'done' && !seesMe(f)) swing(f, 0.25 + Math.random() * 0.45);
  }

  // ---- 4.81: lineups
  const curLU = () => LU[S.reps.length % LU.length];
  const lookDir = (yaw, pitch) => [Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)];
  // ------------------------------------------------------------------------------------------ 4.94: walk the map
  function walkCallouts() {
    const M = V().map();
    return ((M && M.callouts) || []).filter(c => c && c.label && Number.isFinite(c.x) && Number.isFinite(c.z) &&
      !/spawn/i.test(c.label));
  }
  function walkStart() {                    // the attackers' spawn (the map's own start), looking at the map's middle
    const M = V().map() || {}, st = M.start || [0, 0, 0];
    const cs = walkCallouts(), mx = cs.reduce((a, c) => a + c.x, 0) / (cs.length || 1), mz = cs.reduce((a, c) => a + c.z, 0) / (cs.length || 1);
    return [st[0], st[1], st[2], cs.length ? yawTo(st, [mx, st[1], mz]) : 0];
  }
  function walkTarget() {                   // somewhere at least 14 m away, not one of the last ones
    const all = walkCallouts(), me = S.me, here = V().zoneAt ? V().zoneAt(me.x, me.y, me.z) : '';
    S.walkSeen = S.walkSeen || [];
    let pool = all.filter(c => c.label !== here && Math.hypot(c.x - me.x, c.z - me.z) >= WALK_MIN && !S.walkSeen.includes(c.label));
    if (!pool.length) { S.walkSeen = []; pool = all.filter(c => c.label !== here && Math.hypot(c.x - me.x, c.z - me.z) >= WALK_MIN); }
    if (!pool.length) pool = all.filter(c => c.label !== here);
    const c = pool[Math.floor(Math.random() * pool.length)] || null;
    if (c) S.walkSeen.push(c.label);
    return c;
  }
  function walkThere(c) {
    const me = S.me;
    if (V().zoneAt && V().zoneAt(me.x, me.y, me.z) === c.label) return true;
    return Math.hypot(c.x - me.x, c.z - me.z) <= WALK_NEAR && Math.abs((c.y ?? me.y) - me.y) < 2.5;
  }
  function walkTick() {
    const c = S.walkTo;
    if (!c) { failRep(T('No callouts on this map')); return; }
    if (walkThere(c)) {
      S.reps.push(S.t); (S.walkLog = S.walkLog || []).push({label: c.label, t: S.t});
      S.walkFrom = [S.me.x, S.me.y, S.me.z, S.yaw];
      endRep(S.t, `${c.label}:`);
    } else if (S.t > WALK_OUT) {
      (S.walkLog = S.walkLog || []).push({label: c.label, t: null});
      const y = floor(c.x, c.z, c.y ?? S.me.y) ?? c.y ?? S.me.y;
      S.walkFrom = [c.x, y, c.z, S.yaw];                // you're put there: the next one starts from it
      failRep(`${T('Out of time: it was here')} (${c.label})`);
    }
  }
  function lineupStart(l) {                 // a few metres behind the spot, looking somewhere near it
    const st = l.stand, f = lookDir(l.yaw, 0);
    for (const d of [7, 5, 3]) {
      const x = st[0] - f[0] * d, z = st[2] - f[2] * d, y = floor(x, z, st[1]);
      if (y !== null && Math.abs(y - st[1]) < 2 && !V().blocked(x, z, y) && clear([x, y + EYE, z], [st[0], st[1] + EYE, st[2]]))
        return [x, y, z, yawTo([x, y, z], st) + (Math.random() - 0.5) * 1.2];
    }
    return [st[0], st[1], st[2], l.yaw + Math.PI * (Math.random() < 0.5 ? 0.5 : -0.5)];
  }
  function lineupThrow() {
    if (RECORD) { saveLineup(); return; }
    const l = curLU();
    if (!l) return;
    const pos = Math.hypot(S.me.x - l.stand[0], S.me.z - l.stand[2]);
    const a = lookDir(S.yaw, S.pitch), b = lookDir(l.yaw, l.pitch);
    const aim = Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))) * 180 / Math.PI;
    S.luShow = l;
    S.luErr = (S.luErr || []).concat([{name: l.name, pos, aim}]);
    if (pos > LU_POS) { S.reps.push(null); endRep(null, `${pos.toFixed(1)} m ${T('off the spot')}`); return; }
    const v = Math.round(aim * 10) / 10;
    S.reps.push(v);
    endRep(v);
  }
  async function saveLineup() {             // record: where you stand and look now
    const body = {id: S.luId || '', map: C.map, name: C.record.name, agent: C.record.agent, ability: C.record.ability,
                  stand: [S.me.x, S.me.y, S.me.z].map(v => Math.round(v * 100) / 100), yaw: S.yaw, pitch: S.pitch,
                  crouch: !!S.me.crouch};
    try {
      const r = await fetch(C.lineups_api, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || r.status);
      S.luId = d.id;
      S.msg = `<b class="good">${esc(T('Saved'))}: ${esc(C.record.name)}</b> <span class="muted small">${esc(T('click again to save it over'))} · <a href="${esc(C.list)}">${esc(T('back to your lineups'))}</a></span>`;
    } catch (e) { S.msg = `<b class="bad">${esc(T('Not saved'))}: ${esc(e.message)}</b>`; }
  }

  // ------------------------------------------------------------------------------------------ loading
  async function load() {
    try {
      if (MODE === 'death') {
        const r = await fetch(C.round_api, {credentials: 'same-origin'});
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
        NM.prep(d.paths);
        S.R = d;
        if (!d.paths[D.killer]) throw new Error(T('The killer isn\'t in this round\'s replay.'));
      }
      // the map, and its walls from the game's files (line of sight: where they hide, where you can see them)
      const t0 = performance.now();
      await new Promise(res => {
        const w = () => {
          const M = V().map(), walls = M && (!(M.game && M.mesh) || V().game() || performance.now() - t0 > 90000);
          return M && M.cells && walls ? res() : setTimeout(w, 100);
        };
        w();
      });
      if (MODE === 'hold' || MODE === 'track') SP._stand = stand();
      if (MODE === 'attack') SP._start = attackStart();
      if (ROUTE) SP._from = clearStart();
      if (MODE === 'entry') SP._fair = fairHides();
      if (MODE === 'postplant') SP._posts = postStands();
      place(home());
      S.phase = 'ready';
      panel();
    } catch (e) {
      S.phase = 'error';
      panel(e.message);
    }
  }
  function place(h) {
    S.me = {x: h[0], y: h[1], z: h[2], vx: 0, vz: 0, crouch: false, still: 0};
    S.yaw = h[3]; S.pitch = 0;
  }

  // ------------------------------------------------------------------------------------------ shooting
  function shoot() {
    if (WALKS) return;                                               // 4.94: nothing to shoot
    if (CREATE) { if (S.phase === 'run') put(); return; }            // 5.20: the Creator: put something there
    if (LINEUP && S.phase === 'run') { lineupThrow(); return; }      // 4.81: the throw
    if (S.phase !== 'run' || S.dead || S.defusing) return;
    const now = performance.now() / 1000;
    if (S.reload > now || now < S.next) return;
    if (S.ammo <= 0) { startReload(); return; }
    S.ammo--; S.next = now + 1 / gun.rate;
    const o = eye(), sp = speed();
    let d = look(), err = null;
    const off = aimOff();                                  // 5.17: your crosshair (not the bullet) off his head
    if (GF) {                                              // 5.17: the gun's pattern, its cone, your movement
      S.spray = GF.settle(S.spray, now - S.lastShot, gun.name, 1 / gun.rate);
      err = GF.shot(gun.name, {n: S.spray, speed: sp, crouch: S.me.crouch, ads: S.ads});
      d = GF.aimed(S.yaw, S.pitch, err.right, err.up);
      const k = GF.kick(gun.name);
      S.kick.back = k.back; S.kick.up = k.up;
    } else if (sp > ACCURATE) {                            // moving: the shot goes wide
      const cone = Math.min(SPREAD, (sp - ACCURATE) / (RUN - ACCURATE) * SPREAD) * D2R * (S.me.crouch ? 0.6 : 1);
      const a = Math.random() * 2 * Math.PI, r = Math.tan(Math.sqrt(Math.random()) * cone);
      const side = norm(cross(d, [0, 1, 0])), up = norm(cross(side, d));
      d = norm(add(add(d, side, Math.cos(a) * r), up, Math.sin(a) * r));
    }
    const cs = S.t - (S.me.cs ?? -99) < CS_S && sp <= ACCURATE;   // 5.17: stopped by a counter-strafe
    if (MOVING) S.shots.push({sp, still: S.me.still, cs});
    let hit = null;
    for (const f of S.foes) {
      if (f.dead || hiding(f)) continue;
      for (const [part, a, b, r] of hitboxes(f)) {
        const t = rayCapsule(o, d, a, b, r);
        if (t !== null && (hit === null || t < hit[2])) hit = [f, part, t];
      }
    }
    if (hit) {                                             // a wall in the way?
      // 4.70.1: the wall you see (the drawn map, along the shot); the see-through grid only when that can't tell
      // (the grid only ever errs toward "blocked", so the drawn map is asked only then: it costs a draw)
      if (!V().visible(o, add(o, d, Math.max(0, hit[2] - 0.05)))) {
        const wall = V().wallAlong ? V().wallAlong(o, d) : null;
        if (wall === null || wall < hit[2] - 0.02) hit = null;
      }
      const bx = hit && BOXES.length ? GF.boxRay(BOXES, o, d, hit[2]) : null;   // 5.20: a box of your spot in the way
      if (bx && bx[0] < hit[2] - 0.02) hit = null;
    }
    if (hit && RANGE && O.strict && sp > ACCURATE) { hit = null; S.range.moving = (S.range.moving || 0) + 1; }   // 5.35
    const part = hit ? hit[1] : 'miss';
    if (RANGE && S.range) { S.range.shots++; if (hit) { S.range.hits++; if (part === 'head') S.range.heads++; } }   // 5.26
    if (!S.first) { S.first = part; S.firsts[part]++; }
    if (MODE !== 'track' && S.shotLog.length < 2000)      // 5.17: every shot, for the error graph and the results
      S.shotLog.push({t: S.t, n: err ? Math.round(S.spray) : 0, part, sp: Math.round(sp * 100) / 100, off, cs,
                      ...(err ? {cone: err.cone, ...err.parts} : {})});
    if (GF) { S.spray += 1; S.lastShot = now; }
    marker(part, err ? err.parts.move > 0.05 : MOVING && sp > ACCURATE);
    if (!hit || MODE === 'track') return;
    const f = hit[0];
    f.hp -= gun[part] || 0;
    if (part === 'head' ? (opt.heads || f.hp <= 0) : (!opt.heads && f.hp <= 0)) kill(f);
  }
  // 5.19: he shoots back: once he has had you for his reaction and aim time, a shot each time his gun allows (a spray
  // up close, taps further out); each one hits or not (gunfeel.js botShot: his skill, the distance, how fast you and
  // he move, how deep in his spray he is). -> true when you're dead
  function fire(f) {
    if (f.sees === null || S.dead) return false;
    const sk = GF.SKILLS[SKILL], wait = react * (S.t < S.revealed ? REVEAL_REACT : 1) + sk.aim;
    if (S.t - f.sees < wait) return false;
    const wpn = GUN_STATS[f.weapon] || gun;              // 5.22: C.guns is the models' addresses on a server with the game's files
    if (f.nextShot === null || f.nextShot === undefined) { f.nextShot = f.sees + wait; f.spray = 0; }
    while (S.t >= f.nextShot) {
      const p = foeAt(f, S.t), q = foeAt(f, Math.max(0, S.t - 0.1)) || p;
      const dist = Math.hypot(p[0] - S.me.x, p[1] - S.me.y, p[2] - S.me.z), him = Math.hypot(p[0] - q[0], p[2] - q[2]) / 0.1;
      const part = GF.botShot(SKILL, {dist, you: speed(), him, n: f.spray || 0, gun: wpn.name});
      const next = GF.botNext(wpn.name, wpn.rate, dist);
      f.spray = next > 1 / wpn.rate + 1e-6 ? 0 : (f.spray || 0) + 1;
      f.nextShot += next; f.shotAt = S.t; f.shots = (f.shots || 0) + 1;
      if (!part) continue;
      const dmg = wpn[part] || 0;
      if (RANGE && S.t < S.range.safe) continue;           // 5.26: just back up: a moment before they hit again
      S.hp -= dmg; S.hurt = performance.now() / 1000; S.hits.push({part, dmg, by: f.key});
      if (S.hp <= 0 && RANGE) { rangeDown(part); return true; }
      if (S.hp <= 0) { S.hp = 0; failRep(part === 'head' ? T('Headshot: he got you') : null, f); return true; }
    }
    return false;
  }
  // 5.17: how far your crosshair was off the nearest enemy's head (degrees), or null with nobody in view
  function aimOff() {
    let best = null;
    for (const f of S.foes) {
      if (f.dead || hiding(f) || f.seen === null || !seenBy(f)) continue;   // in view right now
      const hd = hitboxes(f)[0];
      if (!hd) continue;
      const a = angleTo(hd[1]);
      if (best === null || a < best) best = a;
    }
    return best === null ? null : Math.round(best * 100) / 100;
  }
  function startReload() {
    const now = performance.now() / 1000;
    if (S.reload > now || S.ammo >= gun.mag) return;
    S.reload = now + gun.reload; S.firing = false;
  }
  function kill(f) {
    f.dead = {t: S.t, wall: performance.now() / 1000};
    S.kills++;
    if (RANGE) {                              // 5.26: time to kill (from when you could see him); the next one comes
      S.range.ttk.push(Math.max(0, S.t - (f.seen ?? f.born ?? S.t)));
      const p = foeAt(f, S.t);                // 5.35: where (the minimap and the results)
      S.range.marks.push({k: 'kill', x: p[0], z: p[2], at: zoneOf(p[0], p[1], p[2]), t: S.t});
      return;
    }
    if (!S.foes.every(x => x.dead)) return;
    if (MODE === 'death' || MODE === 'hold' || CUSTOM) {
      const seen = Math.min(...S.foes.map(x => (x.seen ?? x.dead.t)));
      const mine = Math.max(0, S.t - seen);
      S.reps.push(Math.round(mine * 1000) / 1000);
      if (MODE === 'hold') for (const x of S.foes) (S.styles[x.style] = S.styles[x.style] || []).push(mine);
      endRep(mine);
    } else if (MODE === 'attack' || MODE === 'entry') {
      S.reps.push(Math.round(S.t * 1000) / 1000);
      endRep(S.t, T(MODE === 'entry' ? 'Site taken' : 'Spot taken'));
    } else if (MODE === 'postplant') {      // how fast you got each of them once he could be seen
      const mine = avg(S.foes.map(x => Math.max(0, x.dead.t - (x.seen ?? x.dead.t))));
      S.reps.push(Math.round(mine * 1000) / 1000);
      endRep(mine);
    } else if (MODE === 'retake') S.msg = `<b class="good">${esc(T('All down: defuse the spike'))}</b>`;
  }

  // ------------------------------------------------------------------------------------------ 5.26: the range
  // Walk a real map as long as the session runs (O.secs); O.bots enemies at once, each one somewhere in front of you
  // (6 to 30 m away, on the floor, where you can see him), playing one of O.roles: holding still, a wide peek from the
  // nearest cover, ADAD at the corner or a rush. Killed: the next one comes. With SKILL they shoot back: down, you're
  // back up at once (a moment's grace), it counts as a death. Kept: the time to each kill, shots, hits and headshots.
  function rangeSpot() {
    const H = eye(), me = S.me;
    for (let k = 0; k < 80; k++) {
      const a = S.yaw + (rnd() - 0.5) * (k < 50 ? 1.6 : 3.6), d = 6 + rnd() * 24;
      const x = me.x + Math.sin(a) * d, z = me.z - Math.cos(a) * d, y = floor(x, z, me.y + 3);
      if (y === null || Math.abs(y - me.y) > 5 || V().blocked(x, z, y) || inBox(x, z, y)) continue;
      if (!seeFrom(H, [x, y + 1.5, z])) continue;
      if (S.foes.some(f => !f.dead && !hiding(f) && Math.hypot(foeAt(f, S.t)[0] - x, foeAt(f, S.t)[2] - z) < 3)) continue;
      return [x, y, z];
    }
    return null;
  }
  function rangeFoe() {
    if (O.seed) rnd = seeded((O.seed + S.range.n * 7919) | 0);    // 5.47: the day's n-th enemy
    const P = rangeSpot();
    if (!P) return null;
    const R = S.range, role = pick(O.roles && O.roles.length ? O.roles : ['hold']), at = S.t + 0.25 + rnd() * 0.5;
    // 5.35: jiggle, crouch and jump peeks; a late swing (a wide swing after a wait)
    const late = role === 'late' ? 1 + rnd() * 1.5 : 0;
    const f = role === 'hold' ? foe(R.n, still(P, yawTo(P, eye()), rnd() < 0.25), {fov: 60, style: 'hold', appear: at})
      : foe(R.n, peekPath(P, role === 'peek' || role === 'late' ? 'wide' : role, at + late), {style: role === 'late' ? 'wide' : role, appear: at + late});
    R.n++;
    f.born = at; f.harmless = !SKILL;
    return f;
  }
  function rangeTick() {
    const R = S.range;
    if (S.t >= (O.secs || 120)) { rangeEnd(); return; }
    for (const f of S.foes) {                 // too old or too far away, never shot: he goes, another one comes
      if (f.dead || f.gone !== undefined) continue;
      const p = foeAt(f, S.t);
      if (S.t - f.born > 25 || Math.hypot(p[0] - S.me.x, p[2] - S.me.z) > 50) f.gone = S.t;
    }
    S.foes = S.foes.filter(f => (f.dead ? S.t - f.dead.t < 1.5 : f.gone === undefined || S.t < f.gone));
    const live = S.foes.filter(f => !f.dead).length;
    if (live < (O.bots || 3) && S.t >= R.next) {
      const f = rangeFoe();
      if (f) S.foes.push(f);
      R.next = S.t + (f ? 0.35 + rnd() * 0.6 : 0.4);
    }
    rangeRecord();
  }
  // 5.47: the session from above: where you went and where they were, 4 times a second (for the replay after it)
  function rangeRecord() {
    const R = S.range, rec = R.rec || (R.rec = {me: [], foes: {}, t: -1});
    if (S.t - rec.t < 0.25) return;
    rec.t = S.t;
    rec.me.push([S.t, S.me.x, S.me.z, S.yaw, S.me.y]);
    for (const f of S.foes) {
      if (f.dead || hiding(f)) continue;
      const p = foeAt(f, S.t), id = f.born.toFixed(2);
      (rec.foes[id] = rec.foes[id] || []).push([S.t, p[0], p[2]]);
    }
  }
  function zoneOf(x, y, z) { try { return (V().zoneAt && V().zoneAt(x, y, z)) || ''; } catch (e) { return ''; } }
  function rangePlaces(k) {                 // 5.35: the places with the most kills / deaths
    const n = {};
    for (const m of S.range.marks) if (m.k === k && m.at) n[m.at] = (n[m.at] || 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1]).slice(0, 3);
  }
  function rangeDown(part) {
    S.range.marks.push({k: 'death', x: S.me.x, z: S.me.z, at: zoneOf(S.me.x, S.me.y, S.me.z), t: S.t});     // 5.35
    S.deaths++; S.hp = HP_ME; S.range.safe = S.t + 1.5; S.flash = 0;
    S.msg = `<b class="bad">${esc(T(part === 'head' ? 'Headshot: he got you' : 'He got you'))}</b> · ${esc(T('back up'))}`;
    for (const f of S.foes) { f.sees = null; f.nextShot = null; }
    setTimeout(() => { if (S.phase === 'run' && RANGE) S.msg = ''; }, 1600);
  }
  function rangeEnd() {
    const R = S.range;
    S.reps = R.ttk.length ? R.ttk.slice(-50).map(v => Math.round(Math.min(30, v) * 1000) / 1000) : [null];
    endRep(R.ttk.length ? median(R.ttk) : null, T('Time'));
  }
  function rangeLine() {
    const R = S.range;
    if (!R) return '–';
    return `${S.kills} · ${R.shots ? Math.round(R.hits / R.shots * 100) : 0} % · ${R.hits ? Math.round(R.heads / R.hits * 100) : 0} %`;
  }
  function switchGun(which) {               // 1 your gun, 2 your sidearm; each keeps its magazine
    const g = which === 'sidearm' ? SIDE : PRIMARY;
    if (!RANGE || !g || g === gun || S.phase !== 'run') return;
    S.mags = S.mags || {};
    S.mags[gun.name] = S.ammo;                         // a reload stops (like the game)
    gun = g;
    S.ammo = S.mags[g.name] ?? g.mag; S.reload = 0; S.firing = false; S.ads = false; S.spray = 0;
    S.next = performance.now() / 1000 + 0.45;          // drawing it
    hud(true);
  }

  // ------------------------------------------------------------------------------------------ the reps
  function startRep() {
    S.t = MODE === 'death' ? D.t0 : 0; S.lastT = S.t; S.t0 = S.t;
    place(home());
    S.dead = false; S.ammo = gun.mag; S.reload = 0; S.next = 0; S.first = null; S.flash = 0; S.msg = '';
    S.spray = 0; S.lastShot = -9; S.kick = {back: 0, up: 0}; S.hits = []; S.hurt = 0;
    S.foes = []; S.spike = null; S.defusing = false; S.heard = false; S.trail = []; S.rp = null;
    S.U = []; S.hp = HP_ME; S.revealed = 0; S.slowed = false;
    resetKit();
    const uset = chooseUtil();
    if (MODE === 'death') {
      S.foes = [foe(0, S.R.paths[D.killer], {key: D.killer, agent: D.killer_agent, weapon: D.weapon, replay: true})];
    } else if (WALKS) {                       // 4.94: where to go
      S.walkTo = walkTarget();
      S.msg = S.walkTo ? `${esc(T('Go to'))} <b translate="no">${esc(S.walkTo.label)}</b>` : '';
    } else if (LINEUP) {                      // 4.81: what to find
      S.luShow = null;
      const l = !RECORD && curLU();
      S.msg = RECORD ? `<b>${esc(C.record.name)}</b> · ${esc(C.record.agent)} ${esc(C.record.ability)} · ${esc(T('stand and aim, then your shoot key saves it'))}`
        : l ? `<b>${esc(l.name)}</b> · ${esc(l.agent)} ${esc(l.ability)}${l.crouch ? ' · ' + esc(T('crouched')) : ''}` : '';
    } else if (MODE === 'hold') {
      const styles = (O.styles || ['wide']).filter(s => s !== 'two');
      const two = (O.styles || []).includes('two') && SP.peeks.length > 1 && (!styles.length || Math.random() < 0.35);
      const open = SP.peeks.filter(P => seeFrom(eye(), [P[0], P[1] + 1.6, P[2]]));   // the corners you can see
      const from = (open.length ? open : SP.peeks).slice().sort(() => Math.random() - 0.5);
      const delay = Math.max(0.6 + Math.random() * 1.8, lead(uset));      // time for a flash before the peek
      for (let i = 0; i < (two ? 2 : 1); i++) {
        const style = pick(styles.length ? styles : ['wide']), at = delay + i * (0.15 + Math.random() * 0.4);
        S.foes.push(foe(i, peekPath(from[i % from.length], style, at), {style: two ? 'two' : style, appear: at}));
      }
    } else if (MODE === 'track') {
      S.track = {secs: 30, head: 0, body: 0, all: 0, bins: []};
      const P = SP.peeks.find(q => seeFrom(eye(), [q[0], q[1] + 1.6, q[2]])) || SP.peeks[0];
      S.foes = [foe(0, trackPath(P, 30), {style: 'track', harmless: true})];
    } else if (MODE === 'attack') {
      S.foes = SP.defs.slice(0, Math.min(3, SP.defs.length))
        .map((p, i) => foe(i, still(p, yawTo(p, SP.start), Math.random() < 0.3), {fov: 52}));
    } else if (MODE === 'entry') {
      const order = SP._fair.slice().sort(() => Math.random() - 0.5).slice(0, Math.min(NFOES, SP._fair.length));
      S.foes = order.map((i, k) => foe(k, still(SP.hides[i], yawTo(SP.hides[i], nearestOnRoute(SP.hides[i])), Math.random() < 0.3), {fov: 60}));
      if (S.foes.length) pick(S.foes).swing = 'wait';
    } else if (MODE === 'retake') {           // 4.72: a crossfire on the spike, one of them shifts (drillai.js)
      const R = myRoute(), plan = AI.retakePlan(SP.posts.slice(0, 6), SP.plant, Math.min(NFOES, SP.posts.length), (a, b) => V().visible(a, b));
      S.foes = plan.map((x, k) => {
        const crouch = !x.shift && Math.random() < 0.35;
        return foe(k, x.shift ? shiftPath(x.post, x.shift, x.at, R, false) : still(x.post, yawTo(x.post, nearestOn(R, x.post)), crouch),
                   {fov: 60, cross: x.cross, shifts: !!x.shift});
      });
      S.spike = {left: SP.left, prog: 0, half: false};
    } else if (CUSTOM) {                      // 5.20: your own spot: each enemy plays his role, the peekers one after another
      let at = 0.5 + Math.random() * 1.2;
      S.foes = BOTS.map((b, i) => {
        if (b.role === 'hold') return foe(i, still(b.p, yawTo(b.p, eye()), b.crouch), {fov: 60, style: 'hold'});
        const delay = at;
        at += 0.4 + Math.random() * 1.6;
        return foe(i, peekPath(b.p, b.role === 'peek' ? 'wide' : b.role, delay), {style: b.role, appear: delay});
      });
    } else if (RANGE) {                       // 5.26: enemies keep coming, in front of you
      gun = PRIMARY; S.mags = {}; S.ammo = gun.mag;
      S.range = {ttk: [], shots: 0, hits: 0, heads: 0, n: 0, next: 0.6, safe: 0, marks: [], moving: 0};
      S.msg = `${esc(T('Enemies keep coming in front of you'))}${SIDE ? ` · <b>${esc(keyName('primary'))}</b> ${esc(T('your gun'))} · <b>${esc(keyName('sidearm'))}</b> ${esc(T('your sidearm'))}` : ''}`;
    } else if (CREATE) {                      // 5.20: building: nobody here
      S.msg = toolBar();
    } else if (MODE === 'postplant') {
      S.spike = {left: SP.left};
      for (let k = 0; k < NFOES; k++) {
        const R = SP.routes[k % SP.routes.length].path, delay = k ? 0.5 + Math.random() * 2.5 + (k >= SP.routes.length ? 1.2 : 0) : Math.random();
        const [path, at] = retakePath(R, delay);
        S.foes.push(foe(k, path, {fov: 70, at}));
      }
    }
    placeUtil(uset);
    if (PLACE) {                            // 4.77: a head on every hiding place, there once it comes into view
      S.walk = {d: 0, R: SP.route.slice(SP._from || 0), end: null};
      S.hides = SP.hides.map(p => ({p, open: null, off: null, up: null}));
      S.foes = SP.hides.map((p, i) => foe(i, still(p, yawTo(p, nearestOnRoute(p)), Math.random() < 0.3),
                                         {fov: 0, harmless: true, hide: i, appear: Infinity}));
    }
    if (MODE === 'clear') {
      const order = SP.hides.map((p, i) => i).sort(() => Math.random() - 0.5);
      const busy = new Set(order.slice(0, Math.min(2, SP.hides.length)));
      // hiding places you can already see from the start don't count (you can't hold them all at once)
      S.hides = SP.hides.map((p, i) => ({p, open: clear(eye(), [p[0], p[1] + 1.95, p[2]]) ? -1 : null, off: null, busy: busy.has(i)}));
      S.foes = SP.hides.map((p, i) => [p, i]).filter(([, i]) => busy.has(i))
        .map(([p, i], k) => foe(k, still(p, yawTo(p, nearestOnRoute(p)), Math.random() < 0.3), {fov: 60, hide: i}));
    }
    S.phase = 'count'; S.until = performance.now() / 1000 + 0.7;
    panel();
  }
  // ------------------------------------------------------------------------------------------ their utility (4.56)
  // One round's worth of what both sides threw around these fights (spot.util: [[type, agent, side, seconds from
  // the fight (after a plant: from the plant), how long, x, y, z], …] a set); now and then a round without.
  // 4.65: your team's utility from the same round too: their flashes and stuns hit the enemies, their smokes block
  // sight both ways, their recon reveals the enemies, their mollies burn the enemies (and you, if you stand in them).
  function chooseUtil() {
    if (!UTIL || !SP) return null;
    const sets = (SP.util || []).filter(s => s.length);
    if (!sets.length || Math.random() < 0.15) return null;
    S.utilReps++;
    return pick(sets);
  }
  function lead(set) {                      // hold: the peek waits for a flash thrown just before it
    let l = 0;
    for (const u of set || []) if (u[0] === 'flash' && u[3] <= 0 && u[3] > -4) l = Math.max(l, -u[3] + 0.5);
    return Math.min(5, l);
  }
  function placeUtil(set) {
    if (!set) return;
    const ref = SPIKE ? SP.plant : MODE === 'hold' ? SP.hold : MODE === 'attack' ? SP.defs[0] : SP.route[SP.route.length - 1];
    for (const u of set) {
      const y = u[6] !== null ? (floor(u[5], u[7], u[6]) ?? u[6]) : (floor(u[5], u[7], ref[1]) ?? ref[1]);
      const it = {type: u[0], agent: u[1], rel: u[3], dur: u[4], x: u[5], y, z: u[7], t0: Infinity, t1: null, arm: false};
      if (u[2] !== ENEMY_SIDE) {            // 4.65: a teammate's: works on them like yours (TEAM_UTIL: blind, daze)
        Object.assign(it, {mine: true, team: true}, TEAM_UTIL[u[0]] || {});
        S.teamUtil++;
      }
      if (SPIKE || MODE === 'hold') {       // at its real time: from the plant (the spike's time), or from the peek
        it.t0 = SPIKE ? u[3] - (SPIKE_S - SP.left) : (S.foes.length ? S.foes[0].appear : 1) + 0.35 + u[3];
        it.t1 = u[4] === null ? null : it.t0 + u[4];
        if ((it.type === 'flash' && it.t0 < 0) || (it.t1 !== null && it.t1 < 0)) continue;
      } else it.arm = true;                 // attack, entry: when you get there (the fight is where they are)
      S.U.push(it);
    }
  }
  const SPIKE_S = O.spike || 45;
  const AREA_UTIL = new Set(['smoke', 'wall', 'damage', 'slow']);
  const TEAM_UTIL = {flash: {blind: 1.6}, stun: {r: 4.5, daze: 2.5}, trap: {daze: 2.5, used: false}, damage: {dps: 40}};
  function utilTarget() { return MODE === 'attack' ? SP.defs[0] : MODE === 'entry' ? SP.route[SP.route.length - 1] : null; }
  function utilTick(dt) {
    if (!S.U.length) return;
    const T0 = utilTarget(), toGo = T0 ? Math.hypot(T0[0] - S.me.x, T0[2] - S.me.z) : Infinity;
    let slowed = false;
    for (const u of S.U) {
      if (u.arm && toGo <= Math.max(0, -u.rel) * RUN * 0.8 + 4) {
        u.arm = false; u.t0 = S.t + Math.max(0.05, u.rel); u.t1 = u.dur === null ? null : u.t0 + u.dur;
      }
      if (!NM.live(u, S.t)) continue;
      const dh = Math.hypot(u.x - S.me.x, u.z - S.me.z), dy = Math.abs(u.y - S.me.y);
      if (u.type === 'damage' && dh < NM.R_UTIL.damage && dy < 2.5) {          // yours burns you too
        S.hp -= (u.dps || DPS[u.agent] || DPS_DEFAULT) * dt; S.burnt = S.t;
        if (u.mine) for (const f of S.foes) {                                    // and them
          if (f.dead || hiding(f)) continue;
          const p = foeAt(f, S.t);
          if (Math.hypot(u.x - p[0], u.z - p[2]) < NM.R_UTIL.damage && Math.abs(u.y - p[1]) < 2.5) { f.hp -= (u.dps || DPS_DEFAULT) * dt; if (f.hp <= 0) kill(f); }
        }
      } else if (u.mine) continue;              // your own recon and traps don't reveal you
      else if (u.type === 'slow' && dh < NM.R_UTIL.slow && dy < 2.5) slowed = true;
      else if (u.type === 'recon' && dh < 30 && S.t - u.t0 < 4 && V().visible([u.x, u.y + 1, u.z], eye())) S.revealed = Math.max(S.revealed, S.t + 1.5);
      else if (u.type === 'trap' && dh < 2.5 && dy < 2.5) S.revealed = Math.max(S.revealed, S.t + 3);
    }
    for (const u of S.U) {                    // your molly where they stand (out of your own reach above)
      if (!u.mine || u.type !== 'damage' || !NM.live(u, S.t)) continue;
      if (Math.hypot(u.x - S.me.x, u.z - S.me.z) < NM.R_UTIL.damage && Math.abs(u.y - S.me.y) < 2.5) continue;
      for (const f of S.foes) {
        if (f.dead || hiding(f)) continue;
        const p = foeAt(f, S.t);
        if (Math.hypot(u.x - p[0], u.z - p[2]) < NM.R_UTIL.damage && Math.abs(u.y - p[1]) < 2.5) { f.hp -= (u.dps || DPS_DEFAULT) * dt; if (f.hp <= 0) kill(f); }
      }
    }
    S.slowed = slowed;
    if (S.hp <= 0) { S.hp = 0; failRep(T('Burnt in their utility')); }
  }
  function utilIntro() {                    // what they'll throw (and what you have), on the start screen
    const mine = KIT ? `<p class="small">${esc(T('You play'))} <b translate="no">${esc(AGENT)}</b>: ${['C', 'Q', 'E'].filter(k => KIT[k]).map(s => `<kbd>${esc(keyName({C: 'ab_c', Q: 'ab_q', E: 'ab_e'}[s]))}</kbd> <span translate="no">${esc(KIT[s].name)}</span> ×${KIT[s].charges}`).join(' · ')} — ${esc(T('quick-cast where you aim; no ultimates.'))}</p>` : '';
    return mine + theirs();
  }
  function theirs() {
    if (!UTIL || !SP) return '';
    const n = (SP.util || []).filter(s => s.some(u => u[2] === ENEMY_SIDE)).length;
    const own = (SP.util || []).filter(s => s.some(u => u[2] !== ENEMY_SIDE)).length;   // 4.65: your team's
    return (n ? `<p class="muted small">${esc(T('They use their utility, as in'))} ${n} ${esc(T(n === 1 ? 'round of your replays' : 'rounds of your replays'))}: ${esc(T('smokes and walls block sight, look away from flashes, mollies burn (you have 150), recon and traps reveal you.'))}</p>` : '')
      + (own ? `<p class="muted small">${esc(T('Your team uses theirs too, from the same rounds'))} (${own}): ${esc(T('their flashes and stuns hit the enemies, their recon shows them, their smokes block both sides.'))}</p>` : '');
  }
  const wallAt = (x, z) => S.U.some(u => u.type === 'wall' && NM.live(u, S.t) && Math.hypot(u.x - x, u.z - z) < 1.0);

  // ------------------------------------------------------------------------------------------ your abilities (4.58)
  function resetKit() {
    S.kit = {}; S.anchor = {}; S.tp = null; S.fast = 0; S.fastMult = 1;
    for (const k of ['C', 'Q', 'E'].filter(k => (KIT || {})[k])) S.kit[k] = KIT[k].charges;
  }
  function toast(msg) { S.toast = msg; S.toastT = performance.now() / 1000; }
  // where you aim: the first wall along your view (or the range; through walls for a few), on the floor below it
  function aimPoint(range, through = false) {
    const e = eye(), d = look();
    let last = e;
    for (let s = 0.5; s <= range; s += 0.5) {
      const p = add(e, d, s);
      if (!through && (!V().visible(e, p) || boxBetween(e, p))) break;
      last = p;
    }
    const y = floor(last[0], last[2], last[1]);
    return [last[0], y ?? Math.max(S.me.y, last[1] - EYE), last[2]];
  }
  function cast(slot) {
    const a = KIT && KIT[slot];
    if (!a || S.phase !== 'run' || S.dead || S.defusing) return;
    if (a.kind === 'anchor' && S.anchor[slot]) {             // the second press: back to the marker
      const p = S.anchor[slot];
      if (Math.hypot(p[0] - S.me.x, p[2] - S.me.z) > a.range) { toast(T('Too far from your marker')); return; }
      S.me.x = p[0]; S.me.y = p[1]; S.me.z = p[2]; S.me.vx = 0; S.me.vz = 0; S.anchor[slot] = null;
      return;
    }
    if (!(S.kit[slot] > 0)) { toast(`${a.name}: ${T('none left')}`); return; }
    S.kit[slot]--; S.casts++;
    const mk = (type, p, t0, dur, extra = {}) => S.U.push({type, agent: AGENT, x: p[0], y: p[1], z: p[2], t0,
      t1: dur === null ? null : t0 + dur, mine: true, arm: false, rel: 0, dur, ...extra});
    switch (a.kind) {
      case 'smoke': mk('smoke', aimPoint(a.range), S.t + 0.6, a.dur); break;
      case 'flash': case 'flash_wall': mk('flash', aimPoint(a.range, a.kind === 'flash_wall'), S.t + (a.delay || 0.5), 0.5, {blind: a.dur}); break;
      case 'damage': mk('damage', aimPoint(a.range), S.t + 0.7, a.dur, {dps: a.dps}); break;
      case 'stun': mk('stun', aimPoint(a.range), S.t + 0.6, 0.8, {r: a.r, daze: a.dur}); break;
      case 'recon': mk('recon', aimPoint(a.range), S.t + 0.6, a.dur); break;
      case 'trap': mk('trap', aimPoint(a.range), S.t + 0.3, null, {daze: a.dur, used: false}); break;
      case 'wall': {                          // across your view: a row of pieces
        const p = aimPoint(a.range), rx = Math.cos(S.yaw), rz = Math.sin(S.yaw);
        for (let k = -3; k <= 3; k++) mk('wall', [p[0] + rx * k * 1.2, p[1], p[2] + rz * k * 1.2], S.t + 0.3, a.dur);
        break;
      }
      case 'dash': {                          // the way you're moving (or looking), up to dist, not through walls
        const m = S.me, sp = Math.hypot(m.vx, m.vz);
        const dx = sp > 0.5 ? m.vx / sp : Math.sin(S.yaw), dz = sp > 0.5 ? m.vz / sp : -Math.cos(S.yaw);
        for (let s = 0.25; s <= a.dist; s += 0.25) {
          const x = m.x + dx * 0.25, z = m.z + dz * 0.25, y = floor(x, z, m.y);
          if (y === null || V().blocked(x, z, y) || wallAt(x, z)) break;
          m.x = x; m.z = z; m.y = y;
        }
        break;
      }
      case 'teleport': S.tp = {t: S.t + (a.delay || 0.8), p: aimPoint(a.range)}; break;
      case 'anchor': S.anchor[slot] = [S.me.x, S.me.y, S.me.z]; toast(`${a.name}: ${T('press again to go back')}`); break;
      case 'speed': S.fast = S.t + a.dur; S.fastMult = a.mult || 1.25; break;
    }
  }
  function myTick() {                         // what your abilities do to them
    if (S.tp && S.t >= S.tp.t) { const p = S.tp.p; S.me.x = p[0]; S.me.y = p[1]; S.me.z = p[2]; S.me.vx = 0; S.me.vz = 0; S.tp = null; }
    for (const u of S.U) {
      if (!u.mine) continue;
      const pops = u.t0 > S.lastT && u.t0 <= S.t, at = [u.x, u.y + 1.2, u.z];
      for (const f of S.foes) {
        if (f.dead || hiding(f)) continue;
        const p = foeAt(f, S.t), e = [p[0], p[1] + 1.6, p[2]];
        if (u.type === 'flash' && pops && V().visible(e, at)) {           // looking at it: blind
          const d = norm([at[0] - e[0], 0, at[2] - e[2]]), fwd = [Math.sin(p[3]), 0, -Math.cos(p[3])];
          if (dot(d, fwd) > Math.cos(80 * D2R)) { f.blind = S.t + u.blind; f.sees = null; }
        } else if (u.type === 'stun' && pops && Math.hypot(p[0] - u.x, p[2] - u.z) < u.r && Math.abs(p[1] - u.y) < 3) {
          f.daze = S.t + u.daze; f.sees = null;
        } else if (u.type === 'recon' && NM.live(u, S.t) && Math.hypot(p[0] - u.x, p[2] - u.z) < 30 && V().visible([u.x, u.y + 1, u.z], e)) {
          f.rev = S.t + 1.2;
        } else if (u.type === 'trap' && NM.live(u, S.t) && !u.used && Math.hypot(p[0] - u.x, p[2] - u.z) < 2.5 && Math.abs(p[1] - u.y) < 2.5) {
          f.rev = S.t + u.daze + 1; f.daze = S.t + u.daze; f.sees = null; u.used = true; u.t1 = S.t + 1;
        }
      }
    }
  }
  function kitHtml() {                        // your abilities, next to the ammo
    if (!KIT) return '';
    const parts = ['C', 'Q', 'E'].filter(k => KIT[k]).map(s => {
      const a = KIT[s], key = keyName({C: 'ab_c', Q: 'ab_q', E: 'ab_e'}[s]), n = S.kit[s] ?? a.charges;
      const back = a.kind === 'anchor' && S.anchor[s];
      return `<span class="${n > 0 || back ? '' : 'muted'}"><kbd>${esc(key)}</kbd> ${esc(a.name)} ${back ? '↩' : '×' + n}</span>`;
    });
    const t = S.toast && performance.now() / 1000 - S.toastT < 2 ? ` <span class="warn">${esc(S.toast)}</span>` : '';
    return `<div class="dr-kit">${parts.join(' ')}${t}</div>`;
  }

  // ------------------------------------------------------------------------------------------ 5.20: the Creator
  const r2 = v => Math.round(v * 100) / 100;
  function toolBar() {
    return TOOLS.map((t, i) => `<span class="${i === S.tool ? 'dr-tool on' : 'dr-tool'}"><kbd>${i + 1}</kbd> ${esc(T(TOOL_NAME[t]))}</span>`).join(' ') +
      ` <span class="muted small">· ${esc(T('click: put it there · right click: take away · Esc: save'))}</span>`;
  }
  function setTool(i) {
    S.tool = ((i % TOOLS.length) + TOOLS.length) % TOOLS.length;
    S.msg = toolBar(); hud(true);
  }
  function changed() { S.boxVer++; S.dirty = true; hud(true); }
  function put() {                            // the tool where you aim
    const t = TOOLS[S.tool];
    if (t === 'stand') { S.stand = [r2(S.me.x), r2(S.me.y), r2(S.me.z), S.yaw]; S.dirty = true; toast(T('Your spot: here, looking this way')); return; }
    const p = aimPoint(60).map(r2);
    if (t === 'box' || t === 'tall' || t === 'wall') {
      if (BOXES.length >= (C.max_boxes || 40)) { toast(T('That\'s as many boxes as a spot takes')); return; }
      const across = Math.abs(Math.sin(S.yaw)) > Math.abs(Math.cos(S.yaw));       // looking along x: the wall runs along z
      const size = t === 'box' ? [1, 1, 1] : t === 'tall' ? [1.2, 2.2, 1.2] : across ? [0.4, 3, 4] : [4, 3, 0.4];
      BOXES.push({c: p, s: size});
    } else {
      if (BOTS.length >= (C.max_bots || 8)) { toast(T('That\'s as many enemies as a spot takes')); return; }
      const st = S.stand || C.start;
      BOTS.push({p, yaw: yawTo(p, st), role: t, crouch: !!S.me.crouch});
    }
    changed();
  }
  function takeAway() {                       // the box you aim at, else the enemy nearest your crosshair (within 3°)
    const e = eye(), d = look(), bx = GF.boxRay(BOXES, e, d, 80);
    let best = null, ba = 3;
    BOTS.forEach((b, i) => {
      const a = angleTo([b.p[0], b.p[1] + 1, b.p[2]]);
      const t = dot(sub([b.p[0], b.p[1] + 1, b.p[2]], e), d);
      if (a < ba && (!bx || t < bx[0])) { ba = a; best = i; }
    });
    if (best !== null) BOTS.splice(best, 1);
    else if (bx) BOXES.splice(bx[1], 1);
    else return;
    changed();
  }
  function creatorPanel(el) {
    el.hidden = false;
    const name = (MY && MY.name) || '';
    el.innerHTML = `<h2>${esc(T('Creator'))} <span class="muted" translate="no">· ${esc(C.map)}</span></h2>
      <p>${esc(T(INTRO.create))}</p>
      <p class="small">${BOTS.length} ${esc(T(BOTS.length === 1 ? 'enemy' : 'enemies'))} · ${BOXES.length} ${esc(T(BOXES.length === 1 ? 'box' : 'boxes'))}${S.stand ? '' : ` · <span class="muted">${esc(T('you start where the map starts until you mark your spot (8)'))}</span>`}</p>
      <p><label>${esc(T('Name'))} <input id="cr-name" maxlength="60" value="${esc(S.name ?? name)}" placeholder="${esc(T('A Main: two peekers, one holds'))}"></label></p>
      <p><button type="button" class="btn primary" data-a="go">${esc(T(S.phase === 'ready' ? 'Start building · click' : 'Build on'))}</button>
        <button type="button" class="btn" data-a="save" ${BOTS.length ? '' : 'disabled'}>${esc(T('Save'))}</button>
        ${S.spotId && C.play ? `<a class="btn ghost" href="${esc(C.play.replace('SID', S.spotId))}">${esc(T('Try it'))}</a>` : ''}
        <a href="${esc(C.list)}">${esc(T('Your spots'))}</a></p>
      <p class="small" id="cr-saved">${BOTS.length ? '' : esc(T('Put at least one enemy (4 to 7) to save it.'))}</p>`;
    const inp = $('cr-name');
    if (inp) inp.addEventListener('input', () => { S.name = inp.value; S.dirty = true; });
  }
  async function saveSpot() {
    const out = $('cr-saved'), st = S.stand || C.start;
    const body = {id: S.spotId || '', map: C.map, name: (S.name ?? (MY && MY.name)) || '', stand: [st[0], st[1], st[2]], yaw: st[3] || 0,
                  bots: BOTS, boxes: BOXES};
    try {
      const r = await fetch(C.save_api, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
      S.spotId = d.id; S.dirty = false;
      panel();
      const el = $('cr-saved'); if (el) el.innerHTML = `<b class="good">${esc(T('Saved.'))}</b>`;
    } catch (e) { if (out) out.innerHTML = `<b class="bad">${esc(T('Not saved'))}: ${esc(e.message)}</b>`; }
  }
  if (CREATE) window.addEventListener('beforeunload', e => { if (S.dirty) { e.preventDefault(); e.returnValue = ''; } });
  function nearestOn(R, p) {                // where an enemy looks: the nearest bit of a route (not on top of him)
    let best = R[0], bd = Infinity;
    for (const q of R) { const d = Math.hypot(q[0] - p[0], q[2] - p[2]); if (d < bd && d > 3) { bd = d; best = q; } }
    return best;
  }
  const nearestOnRoute = p => nearestOn(SP.route, p);
  function endRep(mine, label) {
    S.phase = 'between'; S.firing = false;
    if (SKILL && mine !== null && !S.dead) S.hpLeft.push(Math.max(0, Math.round(S.hp)));     // 5.19: what you had left
    const his = MODE === 'death' ? D.his : MODE === 'hold' || MODE === 'postplant' ? react : null;
    if (mine === null) S.msg = `<b class="bad">${esc(label || T('He got you'))}</b>`;
    else if (MODE === 'track') S.msg = `<b class="good">${Math.round(mine)} % ${esc(T('on his head'))}</b>`;
    else if (MODE === 'clear') S.msg = `<b class="good">${Math.round(mine)} % ${esc(T('crosshair placement'))}</b>`;
    else if (PLACE) S.msg = `<b class="${mine <= AI.ON_IT * 2 ? 'good' : 'bad'}">${mine.toFixed(1)}° ${esc(T('off their heads (median)'))}</b>`;
    else if (LINEUP) S.msg = `<b class="${mine <= AI.ON_IT ? 'good' : 'bad'}">${mine.toFixed(1)}° ${esc(T('off the lineup'))}</b>`;
    else if (MODE === 'retake') S.msg = `<b class="good">${esc(T('Defused'))} · ${Math.max(0, S.spike.left).toFixed(1)} s ${esc(T('left on the spike'))}</b>`;
    else if (his !== null && his !== undefined) S.msg = mine < his ? `<b class="good">${esc(T('Faster than him'))} · ${mine.toFixed(2)} s</b>` : `<b class="bad">${esc(T('Slower than him'))} · ${mine.toFixed(2)} s</b>`;
    else if (CUSTOM) S.msg = `<b class="good">${esc(T('Cleared'))} · ${mine.toFixed(2)} s</b>`;   // 5.20
    else if (RANGE) S.msg = `<b class="good">${S.kills} ${esc(T(S.kills === 1 ? 'kill' : 'kills'))} · ${mine.toFixed(2)} s ${esc(T('to kill'))}</b>`;   // 5.26
    else S.msg = `<b class="good">${esc(label || '')} ${mine.toFixed(2)} s</b>`;
    S.until = performance.now() / 1000 + (mine === null ? 1.3 : 1.6);
    hud(true);
  }
  function failRep(label, killer = null) {
    if (S.phase !== 'run') return;
    S.dead = true; S.deaths++;
    S.reps.push(MODE === 'clear' ? placement() : null);
    const onSpike = S.defusing;
    endRep(null, label || (onSpike ? T('Killed on the spike') : null));
    if (killer && opt.replay && AI) startReplay(killer, onSpike);
  }
  // ------------------------------------------------------------------------------------------ the death replay (4.72)
  // The last seconds again from your killer's eyes (a bit slowed down): you as an agent, where he looked, and why
  // you lost it. Your next key skips it.
  function startReplay(f, onSpike) {
    const t1 = S.t, t0 = Math.max(S.t0, t1 - REPLAY_S);
    if (S.trail.length < 2 || t1 - t0 < 0.3) return;
    const at = AI.trailAt(S.trail, t1), prev = AI.trailAt(S.trail, t1 - 0.15) || at;
    const moving = at && prev && at[0] > prev[0] ? Math.hypot(at[1] - prev[1], at[3] - prev[3]) / (at[0] - prev[0]) : 0;
    const why = AI.deathFacts({moving: MOVING ? moving : null, accurate: ACCURATE, defusing: onSpike, youSaw: f.seen,
                               heSaw: f.sees, reloading: S.reload > performance.now() / 1000});
    const mine = MODE === 'death' ? D.agent : AGENT;          // a death drill: the agent you played
    const myAgent = (C.agents || {})[mine] ? mine : (AGENTS.find(a => a !== f.agent) || AGENTS[0] || '');
    S.rp = {f, t0, t1, path: prepPath(AI.trailPath(S.trail)), url: (C.agents || {})[myAgent] || null,
            had: f.sees !== null ? Math.max(0, t1 - f.sees) : null};
    S.phase = 'replay'; S.t = t0;
    S.msg = `<b class="bad">${esc(T('His view'))}</b>` + (S.rp.had !== null ? ` · ${esc(T('he had you for'))} ${S.rp.had.toFixed(2)} s` : '') +
      (why.length ? ` · ${why.map(w => esc(T(w))).join(' · ')}` : '') + ` <span class="muted small">(${esc(keyName('next'))} ${esc(T('skip'))})</span>`;
    hud(true);
  }
  function replayTick(dt) {
    S.t += dt * REPLAY_SPEED;
    if (S.t >= S.rp.t1 + 0.35) endReplay();
  }
  function endReplay() {
    if (S.phase !== 'replay') return;
    S.t = S.rp.t1; S.phase = 'between'; S.until = performance.now() / 1000 + 0.4;
  }
  function replayCam() {                   // from his eyes, onto your chest
    const p = foeAt(S.rp.f, S.t), me = NM.atClamped(S.rp.path, S.t) || [S.me.x, S.me.y, S.me.z];
    const e = [p[0], p[1] + 1.6, p[2]], to = [me[0], me[1] + 1.3, me[2]], v = sub(to, e), L = Math.hypot(...v) || 1;
    V().view({x: e[0], y: e[1] - MAP_EYE, z: e[2], yaw: Math.atan2(v[0], -v[2]), pitch: Math.asin(v[1] / L), fly: true, fov: vfovNow(), ...screen()});
  }
  function placement() {                    // % of the opened hiding places your crosshair was on (within 7°)
    const op = S.hides.filter(h => h.off !== null);
    return op.length ? Math.round(op.filter(h => h.off <= 7).length / op.length * 1000) / 10 : 0;
  }
  function afterRep() {
    if (S.reps.length >= opt.reps) done();
    else startRep();
  }
  function restart() {
    S.reps = []; S.firsts = {head: 0, body: 0, legs: 0, miss: 0}; S.offs = []; S.saved = false; S.styles = {}; S.histHasMe = false; S.placed = []; S.luErr = [];
    S.shots = []; S.deaths = 0; S.kills = 0; S.shotLog = []; S.hpLeft = []; startRep();
  }
  function watch() {
    if (MODE !== 'death' || !S.R) return;
    startRep(); S.phase = 'watch'; S.msg = esc(T('Watching how he did it (slowed down)'));
    panel();
  }

  // ------------------------------------------------------------------------------------------ the clock
  const holds = a => (keys[a] || []).some(k => k && S.held.has(k));
  function move(dt) {                       // your feet: Valorant's speeds, speeding up and stopping
    const m = S.me, has = holds;
    m.crouch = has('crouch');
    if (S.defusing) { m.vx = 0; m.vz = 0; m.still += dt; return; }          // down on the spike
    const max = (m.crouch ? CROUCH : has('walk') ? WALK : RUN) * (S.slowed ? SLOW : 1) * (S.t < S.fast ? S.fastMult : 1);
    const f = [Math.sin(S.yaw), -Math.cos(S.yaw)], r = [Math.cos(S.yaw), Math.sin(S.yaw)];
    let wx = 0, wz = 0;
    if (has('forward')) { wx += f[0]; wz += f[1]; }
    if (has('back')) { wx -= f[0]; wz -= f[1]; }
    if (has('right')) { wx += r[0]; wz += r[1]; }
    if (has('left')) { wx -= r[0]; wz -= r[1]; }
    const L = Math.hypot(wx, wz);
    const tx = L ? wx / L * max : 0, tz = L ? wz / L * max : 0;
    const dvx = tx - m.vx, dvz = tz - m.vz, dv = Math.hypot(dvx, dvz);
    const counter = L > 0 && tx * m.vx + tz * m.vz < 0;   // 5.17: the opposite key: a counter-strafe brakes harder
    if (counter && Math.hypot(m.vx, m.vz) > ACCURATE) m.cs = S.t;
    const a = counter ? COUNTER : Math.hypot(tx, tz) < Math.hypot(m.vx, m.vz) ? STOP : ACCEL;
    if (dv > 1e-6) { const s = Math.min(dv, a * dt); m.vx += dvx / dv * s; m.vz += dvz / dv * s; }
    if (!L) m.still += dt; else m.still = 0;
    const nx = m.x + m.vx * dt, nz = m.z + m.vz * dt;
    const ok = (x, z) => !V().blocked(x, z, m.y) && !wallAt(x, z) && !inBox(x, z, m.y);
    if (ok(nx, nz)) { m.x = nx; m.z = nz; } else if (ok(nx, m.z)) { m.x = nx; m.vz = 0; } else if (ok(m.x, nz)) { m.z = nz; m.vx = 0; } else { m.vx = 0; m.vz = 0; }
    const fl = floor(m.x, m.z, m.y);
    if (fl !== null) m.y = fl;
  }
  function tick(dt) {
    const fnow = performance.now();                                   // 5.18: frame times for the FPS meter
    if (S.lastFrame && fnow - S.lastFrame < 1000) { S.frames.push(fnow - S.lastFrame); if (S.frames.length > 2400) S.frames.splice(0, 1200); }
    S.lastFrame = fnow;
    if (S.phase === 'loading' || S.phase === 'error') { camera(); return; }
    const now = performance.now() / 1000;
    if (S.phase === 'count' && now >= S.until) { S.phase = 'run'; panel(); }
    if (S.phase === 'between' && now >= S.until) afterRep();
    if (S.phase === 'replay') replayTick(dt);
    if (S.phase === 'run' || S.phase === 'watch') {
      S.lastT = S.t;
      S.t += dt * (S.phase === 'watch' ? WATCH : (MODE === 'death' ? opt.speed : 1));
      if (MOVING && S.phase === 'run') move(dt);
      if (S.phase === 'run') {                 // 4.72: your last seconds, for the death replay
        const tr = S.trail, last = tr[tr.length - 1];
        if (!last || S.t - last[0] >= 1 / 30) tr.push([S.t, S.me.x, S.me.y, S.me.z, S.yaw, S.me.crouch || S.defusing ? 1 : 0]);
        while (tr.length > 2 && tr[0][0] < S.t - TRAIL_S) tr.shift();
      }
      for (const f of S.foes) {
        if (f.dead) continue;
        if (f.seen === null && seenBy(f)) {
          f.seen = S.t;
          if (S.phase === 'run' && MODE !== 'track') S.offs.push(angleTo(hitboxes(f)[0][1]));
        }
        if (MODE === 'death' || f.harmless || S.phase !== 'run') continue;
        if (seesMe(f)) { if (f.sees === null) f.sees = S.t; } else { f.sees = null; f.nextShot = null; f.spray = 0; }
        if (SKILL) { if (fire(f)) break; continue; }                     // 5.19: he shoots back
        if (f.sees !== null && S.t - f.sees >= react * (S.t < S.revealed ? REVEAL_REACT : 1)) { failRep(null, f); break; }
      }
      if (MODE === 'death' && S.phase === 'run' && !S.foes[0].dead && S.t >= D.t_kill) {
        if (S.foes[0].sees === null) S.foes[0].sees = D.t_kill - (D.his ?? react);
        failRep(null, S.foes[0]);
      }
      if (MODE === 'death' && S.phase === 'watch' && S.t >= D.t_kill) { S.phase = 'between'; S.msg = ''; S.until = now + 0.8; }
      if (MODE === 'track' && S.phase === 'run') trackTick(dt);
      if (MODE === 'clear' && S.phase === 'run') clearTick();
      if (PLACE && S.phase === 'run') placeTick(dt);
      if (MODE === 'attack' && S.phase === 'run' && S.t > 60) failRep(T('Out of time'));
      if (WALKS && S.phase === 'run') walkTick();
      if (MODE === 'entry' && S.phase === 'run') entryTick();
      if (SPIKE && S.phase === 'run') spikeTick(dt);
      if (MODE === 'hold' && S.phase === 'run' && S.t > 40) failRep(T('Out of time'));
      if (CUSTOM && S.phase === 'run' && S.t > 45) failRep(T('Out of time'));
      if (RANGE && S.phase === 'run') rangeTick();
      if ((UTIL || KIT) && S.phase === 'run') { utilTick(dt); if (KIT) myTick(); }
      flashes();
      if (S.phase === 'run' && S.firing && gun.auto) shoot();
    }
    if (S.reload && now >= S.reload) { S.reload = 0; S.ammo = gun.mag; }
    S.flash = Math.max(0, S.flash - dt / 1.6);
    S.kick.back *= Math.exp(-dt * 16); S.kick.up *= Math.exp(-dt * 12);          // 5.17: the gun settles back
    S.adsT += ((S.ads ? 1 : 0) - S.adsT) * Math.min(1, dt * 12);
    S.bob += dt * speed();
    camera();
    xhair();
    hud();
  }
  // 5.17: the crosshair rides the spray (and settles with the gun); with "firing error" its lines open to the cone
  const XH = $('dr-xh'), XHL = XH ? [...XH.children] : [];
  function xhair() {
    if (!XH) return;
    if (!GF) { myCrosshair(0); return; }
    const n = S.phase === 'run' ? GF.settle(S.spray, performance.now() / 1000 - S.lastShot, gun.name, 1 / gun.rate) : 0;
    const [r, u] = GF.rides(gun.name, n);
    const h = canvas.clientHeight || 1, w = canvas.clientWidth || 1, vf = vfovNow() / zoom();
    const half = Math.tan(vf * D2R / 2), halfX = Math.tan(GF.hfov(vf, opt.stretch ? 4 / 3 : w / h) * D2R / 2);   // 5.18
    const px = deg => Math.tan(deg * D2R) / half * h / 2, pxX = deg => Math.tan(deg * D2R) / halfX * w / 2;
    XH.style.transform = r || u ? `translate(${pxX(r).toFixed(1)}px, ${(-px(u)).toFixed(1)}px)` : '';
    const fe = opt.fe ? px(GF.cone(gun.name, {n, speed: speed(), crouch: S.me.crouch, ads: S.ads}).cone) : 0;
    if (myCrosshair(fe)) return;                          // 5.21: yours
    const t = fe > 0.5 ? [`translateX(${-fe}px)`, `translateX(${fe}px)`, `translateY(${-fe}px)`, `translateY(${fe}px)`] : ['', '', '', ''];
    XHL.forEach((el, i) => { el.style.transform = t[i]; });
  }
  // 5.21: your crosshair on a canvas in device pixels (like the game: its sizes are screen pixels), drawn again only
  // when the firing error opens it by another pixel
  const VM_TUNE = {};                       // for tests: the gun's pose, changed by hand
  const XC = window.NexusCrosshair, MYXH = C.crosshair && XC ? C.crosshair : null;
  let xhCanvas = null, xhKey = '';
  function myCrosshair(fe) {
    if (!MYXH || !opt.myxh) {
      if (xhCanvas) xhCanvas.hidden = true;
      XHL.forEach(el => { el.hidden = false; });
      return false;
    }
    if (!xhCanvas) { xhCanvas = document.createElement('canvas'); xhCanvas.className = 'dr-xhc'; XH.appendChild(xhCanvas); }
    XHL.forEach(el => { el.hidden = true; });
    xhCanvas.hidden = false;
    const dpr = window.devicePixelRatio || 1, sp = Math.round(fe * dpr), key = `${sp}:${dpr}`;
    if (key !== xhKey) {
      xhKey = key;
      const R = XC.reach(MYXH) + sp, size = 2 * R + 1;
      xhCanvas.width = size; xhCanvas.height = size;
      Object.assign(xhCanvas.style, {width: size / dpr + 'px', height: size / dpr + 'px', left: -(R + 0.5) / dpr + 'px', top: -(R + 0.5) / dpr + 'px'});
      const c = xhCanvas.getContext('2d');
      c.clearRect(0, 0, size, size);
      XC.draw(c, MYXH, R, R, 1, sp);
    }
    return true;
  }
  // 5.17: your gun in your hand (gunfeel.js posed(), drawn by map3d.js): it kicks with each shot, bobs as you run,
  // comes up to your eyes when you aim down sights (a scoped sniper: the scope only) and dips while you reload
  function viewmodel() {
    if (!GF || !opt.gun || WALKS || LINEUP || CREATE || S.dead || !['ready', 'count', 'run', 'between', 'hold'].includes(S.phase)) return null;
    const sniper = GF.kindOf(gun.name) === 'sniper';
    if (sniper && S.adsT > 0.5) return null;
    const rel = S.reload > performance.now() / 1000 ? 1 : 0, sp = Math.min(1, speed() / RUN);
    const bobX = Math.sin(S.bob * 1.7) * 0.012 * sp, bobY = -Math.abs(Math.cos(S.bob * 1.7)) * 0.01 * sp - rel * 0.05;
    const a = sniper ? 0 : S.adsT, hand = opt.left ? -1 : 1;
    // 5.22: the game's gun (map3d.js draws it when its model is there): the grip low and to the side, up to your eyes
    // when you aim down sights; kicks back and up, dips while you reload
    // (5.22.1: placed from the real Phantom: low right, turned so you see its side, the muzzle short of the crosshair)
    const pose = {x: 0.22 * (1 - a) * hand + bobX, y: -0.22 * (1 - a) - 0.012 * a + bobY, z: -0.55 + 0.27 * a + S.kick.back,
                  pitch: (S.kick.up - rel * 18) * D2R + 0.04 * (1 - a), yaw: 0.3 * (1 - a) * hand, sights: a, left: opt.left};
    Object.assign(pose, VM_TUNE);
    // 5.23: with the game's first-person files the arms and the idle hold it instead (map3d.js drawFirstPerson())
    const idle = (FP.idles || {})[gun.name];
    const fp = idle ? {idle, arms: armsUrl(), t: performance.now() / 1000, ads: a, back: S.kick.back, up: S.kick.up, rel,
                       bob: [bobX, bobY], left: opt.left, tune: VM_TUNE} : null;
    return {fov: vfovNow(), aspect: opt.stretch ? 4 / 3 : 0, gun: typeof (C.guns || {})[gun.name] === 'string' ? C.guns[gun.name] : null, pose,
            fp, groups: GF.posed(gun.name, {ads: a, back: S.kick.back, up: S.kick.up - rel * 18, bobX, bobY, left: opt.left})};
  }
  // 5.23: whose arms: the one picked in the options, else the agent you play here (a death: that round's; your
  // abilities: the one you picked), else the one you play most, else Jett
  function armsUrl() {
    const arms = FP.arms || {};
    for (const a of [opt.arms, MODE === 'death' && D ? D.agent : '', AGENT, C.my_agent, 'Jett']) if (a && arms[a]) return arms[a];
    const k = Object.keys(arms).sort();
    return k.length ? arms[k[0]] : null;
  }
  function trackTick(dt) {
    const tr = S.track, f = S.foes[0], o = eye(), d = look();
    let on = null;
    for (const [part, a, b, r] of hitboxes(f)) { const t = rayCapsule(o, d, a, b, r); if (t !== null && (on === null || part === 'head')) on = part; }
    tr.all += dt; if (on === 'head') tr.head += dt; if (on) tr.body += dt;
    const i = Math.floor(S.t);
    tr.bins[i] = tr.bins[i] || [0, 0]; tr.bins[i][0] += dt; if (on === 'head') tr.bins[i][1] += dt;
    if (S.t >= tr.secs) {
      const pct = tr.all ? tr.head / tr.all * 100 : 0;
      S.reps.push(Math.round(pct * 10) / 10);
      endRep(pct);
    }
  }
  function clearTick() {
    for (const h of S.hides) {                // each hiding place, the moment it opens
      if (h.open !== null) continue;
      const head = [h.p[0], h.p[1] + 1.95, h.p[2]];
      if (Math.hypot(head[0] - S.me.x, head[2] - S.me.z) < 40 && clear(eye(), head)) { h.open = S.t; h.off = angleTo(head); }
    }
    const end = SP.route[SP.route.length - 1];
    const allOpen = S.hides.every(h => h.open !== null), atEnd = Math.hypot(end[0] - S.me.x, end[2] - S.me.z) < 2.5;
    if (((allOpen || atEnd) && S.foes.every(f => f.dead)) || S.t > 75) {
      const pct = placement();
      S.reps.push(pct);
      endRep(pct);
    }
  }
  // 4.77: walked along the route; each head counts the moment it comes into view
  function placeTick(dt) {
    const w = S.walk, at = AI.routeAt(w.R, w.d += PLACE_SPEED * dt);
    S.me.x = at[0]; S.me.y = at[1]; S.me.z = at[2]; S.me.vx = 0; S.me.vz = 0;   // carried: your shots stay accurate
    if (at[4] && w.end === null) w.end = S.t;
    for (const h of S.hides) {
      if (h.open !== null) continue;
      const f = S.foes.find(x => x.hide === S.hides.indexOf(h)), hd = f && hitboxes(f)[0];
      const head = hd ? hd[1] : [h.p[0], h.p[1] + 1.95, h.p[2]];
      if (Math.hypot(head[0] - S.me.x, head[2] - S.me.z) < 40 && clear(eye(), head)) {
        const e = AI.placeError(eye(), S.yaw, S.pitch, head);
        h.open = S.t; h.off = e.off; h.up = e.up; h.side = e.side;
        if (f) { f.appear = S.t; f.gone = S.t + PLACE_SHOW; }
      }
    }
    if (w.end !== null && S.t - w.end > 0.8) {
      const sm = AI.placeSummary(S.hides.filter(h => h.off !== null));
      S.placed = (S.placed || []).concat(S.hides.filter(h => h.off !== null).map(h => ({off: h.off, up: h.up})));
      if (sm.median === null) { S.reps.push(null); endRep(null, T('No hiding place came into view')); return; }
      const v = Math.round(sm.median * 10) / 10;
      S.reps.push(v);
      endRep(v);
    }
  }
  function entryTick() {
    const end = SP.route[SP.route.length - 1], onSite = Math.hypot(end[0] - S.me.x, end[2] - S.me.z) < 3;
    for (const f of S.foes) {                 // he heard you coming: he swings (on the site, whoever's still hiding)
      if (f.dead || f.swing === 'done' || (f.swing !== 'wait' && !(onSite && f.seen === null))) continue;
      const p = foeAt(f, S.t);
      if (onSite || Math.hypot(p[0] - S.me.x, p[2] - S.me.z) < 14) swing(f);
    }
    if (S.t > 60) failRep(T('Out of time'));
  }
  function spikeTick(dt) {
    const sp = S.spike;
    sp.left = SP.left - S.t;
    if (MODE === 'retake') {
      const P = SP.plant, on = Math.hypot(S.me.x - P[0], S.me.z - P[2]) < 1.6 && Math.abs(S.me.y - P[1]) < 1.8;
      S.defusing = on && holds('defuse');
      if (S.defusing && !S.heard) heard();          // 4.72: they hear it
      if (S.defusing) {
        sp.prog += dt;
        if (sp.prog >= DEFUSE / 2) sp.half = true;
        if (sp.prog >= DEFUSE) {
          S.defusing = false;
          S.reps.push(Math.round(S.t * 1000) / 1000); S.lefts.push(Math.max(0, sp.left));
          endRep(S.t);
          return;
        }
      } else sp.prog = sp.half ? DEFUSE / 2 : 0;
      if (sp.left <= 0) failRep(T('The spike went off'));
      return;
    }
    for (const f of S.foes) {                 // post-plant: a retaker on the spike long enough
      if (!f.dead && S.t >= f.at + DEFUSE) { failRep(T('They defused the spike')); return; }
    }
    if (sp.left <= 0) {                       // it went off: they didn't make it
      const got = S.foes.filter(f => f.dead).map(f => Math.max(0, f.dead.t - (f.seen ?? f.dead.t)));
      if (got.length) { const v = avg(got); S.reps.push(Math.round(v * 1000) / 1000); endRep(v); }
      else { S.reps.push(null); endRep(null, T('The spike went off before they came')); }
    }
  }
  function flashes() {                      // a flash that popped in your view while you looked
    for (const u of utilList()) {
      if (u.type !== 'flash' || u.t0 <= S.lastT || u.t0 > S.t) continue;
      const p = [u.x, (u.y !== null ? u.y : S.me.y) + 1.2, u.z];
      if (angleTo(p) < 60 && V().visible(eye(), p)) S.flash = 1;
    }
  }
  function camera() {
    if (S.phase === 'replay' && S.rp) { replayCam(); return; }
    V().view({x: S.me.x, y: S.me.y + eyeH() - MAP_EYE, z: S.me.z, yaw: S.yaw, pitch: S.pitch, fly: true, fov: vfovNow() / zoom(), ...screen()});
  }
  // 5.18: 4:3 stretched keeps 103° across (a taller view, drawn wider); the render scale
  const vfovNow = () => (opt.stretch && GF ? GF.vfov(103, 4 / 3) : VFOV);
  const screen = () => ({aspect: opt.stretch ? 4 / 3 : 0, res: opt.res || 1});

  // ------------------------------------------------------------------------------------------ for map3d.js
  // 4.56.1: someone fully behind (or in) a smoke isn't drawn: his head and his chest both behind it
  function smoked(f) {
    const hb = hitboxes(f), hd = hb[0], chest = hb.find(h => h[0] === 'body');
    return !!hd && throughSmoke(eye(), hd[1]) && (!chest || throughSmoke(eye(), chest[2]));
  }
  // 5.22: like the game: a neutral body, glowing in your enemy highlight colour (or the old solid colour)
  const BODY = [0.5, 0.5, 0.54];
  const enemyLook = () => (opt.solid ? {col: ENEMY} : {col: BODY, rim: ENEMY, rimk: 1.6});
  function models() {
    const out = [];
    const replay = S.phase === 'replay' && S.rp;
    for (const f of S.foes) {
      if (!f.url || hiding(f) || (!replay && smoked(f))) continue;
      const dead = f.dead && !(replay && S.t < f.dead.t);       // the replay: alive until he died
      const p = foeAt(f, dead ? f.dead.t : S.t);
      if (!p) continue;
      if (replay && f === S.rp.f) continue;                     // his eyes are the camera
      const o = {key: f.key, url: f.url, x: p[0], y: p[1], z: p[2], yaw: p[3], ...enemyLook()};
      if (dead) {
        o.anim = {lb: [[NM.deathClip(p, eye()), performance.now() / 1000 - f.dead.wall, 1]], ub: null};
      } else if (C.anims) {
        const m = NM.motion(f.path, S.t, p, NM.holdFor(f.weapon));
        o.anim = m.anim; o.y += m.lift; o.gun = (C.guns && C.guns[f.weapon]) || null; o.hold = NM.holdFor(f.weapon);
      }
      out.push(o);
    }
    if (replay && S.rp.url) {                // you, as he saw you
      const p = NM.atClamped(S.rp.path, S.t);
      if (p) {
        const o = {key: 99, url: S.rp.url, x: p[0], y: p[1], z: p[2], yaw: p[3], col: ME_COL};
        if (C.anims) {
          const m = NM.motion(S.rp.path, S.t, p, NM.holdFor(gun.name));
          o.anim = m.anim; o.y += m.lift; o.gun = (C.guns && C.guns[gun.name]) || null; o.hold = NM.holdFor(gun.name);
        }
        out.push(o);
      }
    }
    return out;
  }
  // 5.20: the boxes of your spot (and in the Creator the enemies as coloured pillars), for map3d.js drawBoxes
  let boxCache = null;
  function boxes() {
    if (!GF || (!BOXES.length && !(CREATE && BOTS.length))) return null;
    if (!boxCache || boxCache.key !== S.boxVer) {
      const items = BOXES.map(b => ({c: b.c, s: b.s, col: BOX_COL}));
      if (CREATE) for (const b of BOTS) items.push({c: b.p, s: [0.5, b.crouch ? 1.3 : 1.85, 0.5], col: ROLE_COL[b.role]});
      boxCache = {key: S.boxVer, groups: GF.worldBoxes(items)};
    }
    return boxCache;
  }
  function objects() {
    // 4.56.1: smokes and walls are solid here, as in the game (the replay viewer keeps them see-through): an alpha
    // over 1 leaves only the soft rim see-through
    // 4.70.1: your team's flashes, stuns, recon and traps aren't drawn as balls where they popped (that's often right
    // where you stand); their smokes, walls and mollies are
    const list = utilList().filter(u => !u.team || AREA_UTIL.has(u.type));
    const out = NM.utilObjects(list, S.t, C.util_col).map(o => (o.block ? {...o, a: SOLID_A} : o));
    if (LINEUP && !RECORD && (S.luShow || curLU())) {   // 4.81: the spot (a flat ring) and, after a throw, where to aim
      const l = S.luShow || curLU(), y = floor(l.stand[0], l.stand[2], l.stand[1]) ?? l.stand[1];   // (the thrown one until the next rep)
      out.push({x: l.stand[0], y: y + 0.03, z: l.stand[2], r: 0.45, sc: [1, 0.06, 1], col: [0.18, 0.86, 0.75], a: 0.85, seed: 0, cloudy: false});
      if (S.luShow === l) {
        const d = lookDir(l.yaw, l.pitch), e = [l.stand[0], l.stand[1] + (l.crouch ? EYE_CROUCH : EYE), l.stand[2]];
        out.push({x: e[0] + d[0] * 12, y: e[1] + d[1] * 12, z: e[2] + d[2] * 12, r: 0.18, sc: [1, 1, 1],
                  col: [1, 0.85, 0.2], a: 1, seed: 0, cloudy: false});
      }
    }
    if (SKILL && S.phase !== 'replay') for (const f of S.foes) {   // 5.19: his muzzle flash, a moment after each shot (not in his view)
      if (f.dead || hiding(f) || !(S.t - (f.shotAt ?? -9) < 0.06)) continue;
      const p = foeAt(f, S.t), d = norm([S.me.x - p[0], 0, S.me.z - p[2]]);
      out.push({x: p[0] + d[0] * 0.75, y: p[1] + 1.45, z: p[2] + d[2] * 0.75, r: 0.09, sc: [1, 1, 1], col: [1, 0.85, 0.4], a: 1, seed: 0, cloudy: false});
    }
    if (CREATE) {                            // 5.20: where you stand (a ring), and where the next thing goes
      const st = S.stand || C.start, fy = floor(st[0], st[2], st[1]) ?? st[1];
      out.push({x: st[0], y: fy + 0.03, z: st[2], r: 0.45, sc: [1, 0.06, 1], col: [0.18, 0.86, 0.75], a: 0.85, seed: 0, cloudy: false});
      if (S.phase === 'run' && TOOLS[S.tool] !== 'stand') {
        const p = aimPoint(60), t = TOOLS[S.tool];
        out.push({x: p[0], y: p[1] + 0.15, z: p[2], r: 0.15, sc: [1, 1, 1], col: ROLE_COL[t] || [0.9, 0.92, 1], a: 0.9, seed: 0, cloudy: false});
      }
    }
    if (SPIKE && SP && SP.plant) {           // the spike (blinking faster as it runs out)
      const P = SP.plant, y = floor(P[0], P[2], P[1]) ?? P[1], left = S.spike ? S.spike.left : SP.left;
      const on = Math.sin(performance.now() / 1000 * Math.PI * (left < 10 ? 8 : 3)) > -0.2;
      out.push({x: P[0], y: y + 0.18, z: P[2], r: 0.3, sc: [1, 0.6, 1], col: on ? HEAD_ON : HEAD_ON.map(v => v * 0.45), a: 0.95, seed: 0, cloudy: false});
    }
    return out;
  }
  // the way to go on the minimap: a dark edge under a bright dashed line (it stands out on any map), an arrow at its
  // end; the bit you've walked past fades
  function routeOnRadar(g, toR, R) {
    if (!R || R.length < 2) return;
    const pts = R.map(p => toR(p[0], p[2]));
    let k = 0, bd = Infinity;
    R.forEach((p, i) => { const d = Math.hypot(p[0] - S.me.x, p[2] - S.me.z); if (d < bd) { bd = d; k = i; } });
    const path = (from, to) => { g.beginPath(); pts.slice(from, to + 1).forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); };
    g.lineCap = 'round'; g.lineJoin = 'round';
    if (k > 0) { path(0, k); g.strokeStyle = 'rgba(255,79,139,.35)'; g.lineWidth = 2; g.setLineDash([4, 6]); g.stroke(); }
    path(k, pts.length - 1); g.setLineDash([]); g.strokeStyle = 'rgba(0,0,0,.75)'; g.lineWidth = 7; g.stroke();
    path(k, pts.length - 1); g.strokeStyle = '#ff4f8b'; g.lineWidth = 4; g.setLineDash([9, 6]); g.stroke(); g.setLineDash([]);
    const [ax, ay] = pts[pts.length - 1], [bx, by] = pts[Math.max(0, pts.length - 3)], a = Math.atan2(ay - by, ax - bx);
    g.fillStyle = '#ff4f8b'; g.strokeStyle = 'rgba(0,0,0,.75)'; g.lineWidth = 2; g.beginPath();
    g.moveTo(ax + Math.cos(a) * 9, ay + Math.sin(a) * 9);
    g.lineTo(ax + Math.cos(a + 2.5) * 9, ay + Math.sin(a + 2.5) * 9); g.lineTo(ax + Math.cos(a - 2.5) * 9, ay + Math.sin(a - 2.5) * 9);
    g.closePath(); g.stroke(); g.fill();
  }
  function radar(g, toR) {                  // the route, the hiding places, the spike on the minimap
    if (CREATE) {                           // 5.20: your boxes, your enemies, your spot
      g.fillStyle = 'rgba(200,205,220,.7)';
      for (const b of BOXES) { const [x0, y0] = toR(b.c[0] - b.s[0] / 2, b.c[2] - b.s[2] / 2), [x1, y1] = toR(b.c[0] + b.s[0] / 2, b.c[2] + b.s[2] / 2); g.fillRect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0) || 2, Math.abs(y1 - y0) || 2); }
      for (const b of BOTS) {
        const [x, y] = toR(b.p[0], b.p[2]), c = ROLE_COL[b.role];
        g.fillStyle = `rgb(${c.map(v => Math.round(v * 255)).join(',')})`; g.strokeStyle = '#fff'; g.lineWidth = 1.5;
        g.beginPath(); g.arc(x, y, 5, 0, Math.PI * 2); g.fill(); g.stroke();
      }
      return;
    }
    if (WALKS && S.walkTo && (S.t > WALK_HINT || S.phase !== 'run')) {   // 4.94: where it is, after a while
      const [x, y] = toR(S.walkTo.x, S.walkTo.z);
      g.strokeStyle = '#ff4f8b'; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 10, 0, Math.PI * 2); g.stroke();
      g.fillStyle = '#ff4f8b'; g.beginPath(); g.arc(x, y, 3, 0, Math.PI * 2); g.fill();
    }
    if (RANGE && S.range) {                   // 5.35: your kills (green) and deaths (red) on the minimap
      for (const m of S.range.marks) {
        const [x, y] = toR(m.x, m.z);
        g.lineWidth = 2;
        if (m.k === 'kill') { g.fillStyle = 'rgba(70,220,140,.85)'; g.beginPath(); g.arc(x, y, 3, 0, Math.PI * 2); g.fill(); }
        else { g.strokeStyle = '#ff3b4e'; g.beginPath(); g.moveTo(x - 4, y - 4); g.lineTo(x + 4, y + 4); g.moveTo(x + 4, y - 4); g.lineTo(x - 4, y + 4); g.stroke(); }
      }
    }
    if (!SP) return;
    if (ROUTE) routeOnRadar(g, toR, SP.route.slice(SP._from || 0));
    if (MODE === 'retake') routeOnRadar(g, toR, myRoute());
    if (SPIKE && SP.plant) {
      const [x, y] = toR(SP.plant[0], SP.plant[2]);
      g.fillStyle = '#ff3b4e'; g.strokeStyle = '#fff'; g.lineWidth = 2;
      g.beginPath(); g.moveTo(x, y - 8); g.lineTo(x + 7, y); g.lineTo(x, y + 8); g.lineTo(x - 7, y); g.closePath(); g.fill(); g.stroke();
    }
    for (const f of S.foes) {                 // revealed by your recon / trap (4.58)
      if (f.dead || !(S.t < (f.rev || 0))) continue;
      const p = foeAt(f, S.t), [x, y] = toR(p[0], p[2]);
      g.fillStyle = '#ff3b4e'; g.strokeStyle = '#fff'; g.lineWidth = 1.5;
      g.beginPath(); g.arc(x, y, 5, 0, Math.PI * 2); g.fill(); g.stroke();
    }
    if (MODE !== 'clear' && !PLACE) return;
    const okOff = PLACE ? AI.ON_IT * 2 : 7;
    for (const h of S.hides) {
      const [x, y] = toR(h.p[0], h.p[2]);
      g.fillStyle = h.off === null ? '#5b6b8c' : h.off <= okOff ? '#2fc4b2' : '#e2a23a';
      g.beginPath(); g.arc(x, y, 6, 0, 2 * Math.PI); g.fill(); g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.stroke();
    }
  }

  // ------------------------------------------------------------------------------------------ the page
  const fromTo = (a, b) => (a === b ? a : `${a} ${T('from')} ${b}`);
  function title() {                        // the spot's name (translated)
    if (LINEUP) return C.title || T('Lineups');   // 4.81: no spot
    if (WALKS) return C.title || T('Walk the map');
    switch (MODE) {
      case 'hold': return `${T('Hold:')} ${fromTo(SP.az, SP.dz)}`;
      case 'attack': return `${T('Take:')} ${fromTo(SP.dz, SP.az)}`;
      case 'track': return `${T('Tracking at')} ${SP.az}`;
      case 'clear': return `${T('Clear:')} ${fromTo(SP.dz, SP.az)}`;
      case 'place': return `${T('Crosshair placement:')} ${fromTo(SP.dz, SP.az)}`;
      case 'entry': return `${T('Entry:')} ${fromTo(SP.dz, SP.az)}`;
      case 'retake': return `${T('Retake')} ${SP.dz}`;
      case 'postplant': return `${T('Post-plant')} ${SP.dz}`;
      default: return C.title || '';
    }
  }
  const STYLE = {wide: 'Wide swing', jiggle: 'Jiggle peek', crouch: 'Crouch peek', jump: 'Jump peek', two: 'Two at once',
                 strafe: 'Strafe peek', rush: 'Rush'};   // 5.19
  let lastHud = 0;
  function hud(force) {
    const now = performance.now();
    if (!force && now - lastHud < 60) return;
    lastHud = now;
    const live = S.foes.filter(f => !f.dead), seen = S.foes.map(f => f.seen).filter(x => x !== null);
    let clock = '–';
    if (MODE === 'track' && S.track) clock = S.track.all ? Math.round(S.track.head / S.track.all * 100) + ' %' : '0 %';
    else if (MODE === 'clear') clock = S.hides.some(h => h.off !== null) ? Math.round(placement()) + ' %' : '–';
    else if (PLACE) { const sm = AI.placeSummary(S.hides.filter(h => h.off !== null)); clock = sm.median === null ? '–' : sm.median.toFixed(1) + '°'; }
    else if (MODE === 'attack' || MODE === 'entry' || WALKS) clock = S.phase === 'run' || S.phase === 'between' ? S.t.toFixed(1) + ' s' : '–';
    else if (RANGE) clock = S.range ? Math.max(0, (O.secs || 120) - S.t).toFixed(0) + ' s' : (O.secs || 120) + ' s';   // 5.26: time left
    else if (SPIKE) clock = S.spike ? Math.max(0, S.spike.left).toFixed(1) + ' s' : (SP.left || 45).toFixed(0) + ' s';
    else if (S.phase === 'run' && seen.length && live.length) clock = (S.t - Math.min(...seen)).toFixed(2) + ' s';
    else if (S.reps.length && S.phase === 'between' && S.reps[S.reps.length - 1] !== null) clock = S.reps[S.reps.length - 1].toFixed(2) + ' s';
    $('dr-clock').textContent = clock;
    const sub2 = MODE === 'death' ? [T('his time'), D.his !== null && D.his !== undefined ? D.his.toFixed(2) + ' s' : '–']
      : SKILL && MODE === 'hold' ? [T(O.skill_name || SKILL), `${T('react in')} ${react.toFixed(2)} s`]
      : MODE === 'hold' ? [T('they shoot after'), react.toFixed(2) + ' s']
      : MODE === 'track' ? [T('time left'), Math.max(0, (S.track ? S.track.secs : 30) - S.t).toFixed(0) + ' s']
      : WALKS ? [T('go to'), S.walkTo ? S.walkTo.label : '–']
      : MODE === 'attack' || MODE === 'entry' ? [T('defenders left'), `${live.length} / ${S.foes.length}`]
      : MODE === 'retake' ? (S.spike && S.spike.prog > 0 ? [T('defusing'), `${S.spike.prog.toFixed(1)} / ${DEFUSE} s`] : [T('attackers left'), `${live.length} / ${S.foes.length}`])
      : MODE === 'postplant' ? (() => {
        const on = live.find(f => S.t >= f.at);
        return on ? [T('defusing!'), `${Math.min(DEFUSE, S.t - on.at).toFixed(1)} / ${DEFUSE} s`] : [T('retakers left'), `${live.length} / ${S.foes.length}`];
      })()
      : CREATE ? [T('enemies · boxes'), `${BOTS.length} / ${C.max_bots || 8} · ${BOXES.length} / ${C.max_boxes || 40}`]   // 5.20
      : CUSTOM ? [T('enemies left'), `${live.length} / ${S.foes.length}`]
      : RANGE ? [T('kills · hit · head'), rangeLine()]
      : [T('spots checked'), `${S.hides.filter(h => h.off !== null).length} / ${S.hides.filter(h => h.open !== -1).length}`];
    $('dr-his-l').textContent = sub2[0]; $('dr-his').textContent = sub2[1];
    const pct = MODE === 'track' || MODE === 'clear';
    $('dr-reps').innerHTML = Array.from({length: Math.min(opt.reps, 40)}, (_, i) => {
      const v = S.reps[i];
      const good = v !== null && v !== undefined && (pct ? v >= 60 : PLACE ? v <= AI.ON_IT * 2 : LINEUP ? v <= AI.ON_IT : MODE === 'death' ? (D.his === null || D.his === undefined || v < D.his) : MODE === 'hold' || MODE === 'postplant' ? v < react : true);
      const cls = i < S.reps.length ? (v === null ? 'miss' : good ? 'beat' : 'slow') : (i === S.reps.length ? 'now' : '');
      return `<i class="${cls}" title="${esc(T('Rep'))} ${i + 1}"></i>`;
    }).join('');
    $('dr-rep').textContent = CREATE ? T('Building') : RANGE ? T('Practice range') : `${T('Rep')} ${Math.min(opt.reps, S.reps.length + (S.phase === 'between' ? 0 : 1))} / ${opt.reps}`;
    const rel = S.reload > performance.now() / 1000;
    const state = !(UTIL || KIT || SKILL || RANGE) || S.phase === 'done' ? '' : [
      RANGE && S.deaths ? `<span class="bad">${esc(T('deaths'))} ${S.deaths}</span>` : '',
      S.hp < HP_ME ? `<span class="${S.hp < 60 ? 'bad' : 'warn'}">♥ ${Math.ceil(S.hp)}</span>` : '',
      S.t < S.revealed ? `<span class="bad">${esc(T('revealed'))}</span>` : '',
      S.slowed ? `<span class="warn">${esc(T('slowed'))}</span>` : ''].filter(Boolean).map(x => x + ' · ').join('');
    $('dr-ammo').innerHTML = kitHtml() + state + (rel ? `<b>${esc(T('Reloading…'))}</b>` : `<b>${S.ammo}</b> / ${gun.mag} · <span translate="no">${esc(gun.name)}</span>`);
    $('dr-flash').style.opacity = String(Math.min(1, S.flash * 1.1));
    if ($('dr-hurt')) $('dr-hurt').style.opacity = String(Math.max(0, 0.75 - (performance.now() / 1000 - S.hurt) * 2.5));   // 5.19
    errGraph(); fpsMeter();                                           // 5.18
    $('dr-msg').innerHTML = S.msg;
    $('dr-msg').hidden = !S.msg || S.phase === 'done';
    if (CREATE) { $('dr-ammo').hidden = true; $('dr-move').hidden = true; }   // 5.20: building, not shooting
    else if (MOVING && !WALKS) {
      const sp = speed(), el = $('dr-move');
      el.hidden = S.phase === 'done';
      const band = sp <= ACCURATE ? ['good', T('Still: accurate')] : sp <= WALK ? ['warn', T('Slowing down')] : ['bad', T('Moving: shots go wide')];
      el.innerHTML = `<div class="dr-meter"><i style="left:${Math.min(100, sp / RUN * 100)}%"></i></div><span class="${band[0]}">${esc(band[1])}</span>`;
    }
  }
  // 5.18: the live error graph: the last shots, each a bar of the gun's error (orange: moving, violet: the spray and the
  // cone) with a blue mark for how far your crosshair was off his head; below it a green (hit) or red (miss) dot
  const ERR = $('dr-err'), ERR_MAX = 6, ERR_N = 24;
  const ERR_COL = {aim: '#58a6ff', moving: '#ffa94d', spray: '#b197fc', hit: '#5fe0c6', miss: '#ff7d8b'};
  let errSeen = -1;
  function errGraph() {
    if (!ERR) return;
    const show = !!(GF && opt.graph && !LINEUP && !WALKS && !CREATE && MODE !== 'track' && S.phase !== 'done' && S.phase !== 'ready');
    ERR.hidden = !show;
    if (!show || errSeen === S.shotLog.length) return;
    errSeen = S.shotLog.length;
    const dpr = window.devicePixelRatio || 1, W = ERR.clientWidth || 240, H = ERR.clientHeight || 96;
    if (ERR.width !== Math.round(W * dpr)) { ERR.width = Math.round(W * dpr); ERR.height = Math.round(H * dpr); }
    const g = ERR.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    const top = 18, base = H - 12, y = deg => base - Math.min(ERR_MAX, deg) / ERR_MAX * (base - top);
    const shots = S.shotLog.slice(-ERR_N), bw = (W - 8) / ERR_N, sh = GF.whyShare(S.shotLog);
    g.font = '600 10px system-ui, sans-serif'; g.textBaseline = 'top';
    const miss = sh.aim + sh.moving + sh.spray;
    g.fillStyle = '#c9cde0'; g.fillText(miss ? `${T('Misses')}: ` : T('Shots: your aim and the gun'), 4, 3);
    if (miss) {
      let x = 4 + g.measureText(`${T('Misses')}: `).width;
      for (const k of ['aim', 'moving', 'spray']) {
        const t = `${T({aim: 'aim', moving: 'moving', spray: 'spray'}[k])} ${sh[k]}  `;
        g.fillStyle = ERR_COL[k]; g.fillText(t, x, 3); x += g.measureText(t).width;
      }
    }
    g.strokeStyle = 'rgba(255,255,255,.12)'; g.setLineDash([3, 3]); g.beginPath();
    g.moveTo(4, y(GF.ON_HEAD)); g.lineTo(W - 4, y(GF.ON_HEAD)); g.stroke(); g.setLineDash([]);
    shots.forEach((s, i) => {
      const x = 4 + i * bw, mv = s.move || 0, gun = (s.recoil || 0) + (s.spread || 0) + (s.base || 0);
      g.fillStyle = ERR_COL.spray; g.fillRect(x + 1, y(gun), bw - 2, base - y(gun));
      if (mv > 0) { g.fillStyle = ERR_COL.moving; g.fillRect(x + 1, y(gun + mv), bw - 2, y(gun) - y(gun + mv)); }
      if (s.off !== null && s.off !== undefined) { g.fillStyle = ERR_COL.aim; g.fillRect(x, y(s.off) - 1.5, bw, 3); }
      g.fillStyle = s.part === 'miss' ? ERR_COL.miss : ERR_COL.hit;
      g.beginPath(); g.arc(x + bw / 2, H - 5, 2.5, 0, Math.PI * 2); g.fill();
    });
  }
  // 5.18: frames per second and the 1 % lows (the last few seconds)
  const FPS = $('dr-fps');
  function fpsMeter() {
    if (!FPS) return;
    FPS.hidden = !opt.fps || !GF;
    if (FPS.hidden) return;
    const f = GF.fpsStats(S.frames.slice(-360));
    FPS.textContent = f.fps ? `${f.fps} fps · 1 % low ${f.low1}` : '– fps';
  }
  let markT = 0;
  function marker(part, wide) {
    const el = $('dr-hit');
    el.textContent = T(part === 'head' ? 'HEAD' : part === 'body' ? 'BODY' : part === 'legs' ? 'LEGS' : 'MISS') + (wide ? ' · ' + T('moving') : '');
    el.className = 'dr-hit ' + part; el.hidden = false;
    clearTimeout(markT); markT = setTimeout(() => { el.hidden = true; }, 500);
  }
  const keyName = a => KB.label((keys[a] || [])[0]) || '–';
  const INTRO = {
    death: 'You stand where you died, looking where you looked. He comes out the same way he did. Kill him before his time.',
    hold: 'Hold the angle. They peek from the real corner, one at a time (sometimes two). Kill each before he has you for his reaction time.',
    attack: 'Take the spot: move up and peek the defenders on their usual places. Stop before you shoot (counter-strafe): shots while moving go wide.',
    track: 'He strafes left and right. Stay on his head for 30 seconds.',
    clear: 'Walk the route onto the site. Have your crosshair on each hiding place, at head height, the moment it opens. Some have an enemy.',
    walk: 'Walk the map: each rep names one of the map\'s callouts. Walk there with your keys; it counts the moment you\'re in it. It stays on the screen, so take your time. After 20 seconds it shows on the minimap; after a minute you\'re put there and the next one starts from it.',
    lineup: 'Each rep starts a few metres from one of your lineups (its spot is the ring on the ground). Walk onto it, aim where the lineup aims, and throw with your shoot key: how far off you stood and how many degrees off your aim was. Off the spot by more than 0.6 m: missed.',
    place: 'You\'re walked along the attackers\' route onto the site: only your mouse to think about. A head shows on every hiding place the moment it comes into view, and where your crosshair was right then counts. Keep it at head height on the next angle, before you see anyone. Shoot them if you like; it doesn\'t change the score.',
    entry: 'You are first onto the site. Defenders wait on the places they hid in your replays, and one of them swings you when you get close. Take the site.',
    retake: 'The spike is down. Come back in on the defenders\' way, kill the attackers where they played the spike, and defuse before it goes off (hold your defuse key; half a defuse stays). They hold a crossfire and shift; when they hear the defuse, they peek the spike: tap it to bait them.',
    postplant: 'You play the spike after the plant. The retakers come in on their real routes at their real speed. Kill each before he has you, and before anyone defuses.',
    custom: 'Your own spot: the enemies come as you placed them (one holds, the others peek, strafe or rush, one after another). Kill them all.',
    range: 'The practice range: walk the map as you like. Enemies keep coming in front of you, a few at a time: they hold, peek, strafe, rush, jiggle, crouch, jump or swing late. Kill as many as you can before the time is up; 1 is your gun, 2 your sidearm. The minimap marks your kills and where you died.',
    create: 'Walk the map and build your spot. Aim and click to put the tool there, right click takes away what you aim at. 1 box, 2 tall box, 3 wall, 4 an enemy who holds, 5 one who peeks, 6 one who strafes, 7 one who rushes, 8 where you stand (and look). The mouse wheel goes through them too.'};
  function panel(err) {
    const el = $('dr-panel');
    if (CREATE && !err && (S.phase === 'ready' || S.paused)) { creatorPanel(el); return; }   // 5.20
    if (err) { el.hidden = false; el.innerHTML = `<p class="bad">${esc(err)}</p><p><a class="btn" href="${esc(C.list)}">${esc(T('Back to the list'))}</a></p>`; return; }
    if (S.phase === 'loading') { el.hidden = false; el.innerHTML = `<p>${esc(T('Loading the drill…'))}</p>`; return; }
    if (S.phase === 'ready' || S.paused) {
      el.hidden = false;
      const moveKeys = MOVING ? ` · ${['forward', 'left', 'back', 'right'].map(keyName).join('')} ${esc(T('move'))} · ${esc(keyName('walk'))} ${esc(T('walk'))} · ${esc(keyName('crouch'))} ${esc(T('crouch'))}` : '';
      el.innerHTML = `<h2>${C.step ? `<span class="muted">${esc(T('Warm-up'))} ${esc(C.step)} · </span>` : ''}${esc(S.paused ? T('Paused') : MODE === 'death' ? T('Your death as a drill') : title())}</h2>` +
        `<p>${esc(T(INTRO[MODE]))}</p>` + (SKILL ? `<p class="small"><b>${esc(T('They shoot back'))}</b> (${esc(T(O.skill_name || SKILL))}): ${esc(T('after their reaction time they fire their gun at you. You have 150; a headshot from a rifle is enough. Moving makes you harder to hit, and makes your own shots go wide.'))}</p>` : '') + utilIntro() +
        (MODE === 'death' ? `<p class="dr-his">${esc(T('His time'))}: <b>${D.his !== null && D.his !== undefined ? D.his.toFixed(2) + ' s' : '–'}</b></p>` : '') +
        `<p class="muted small">${esc(keyName('shoot'))} ${esc(T('shoot'))} · ${esc(keyName('reload'))} ${esc(T('reload'))}${moveKeys}${MODE === 'retake' ? ` · ${esc(keyName('defuse'))} ${esc(T('defuse (hold)'))}` : ''} · ${esc(keyName('restart'))} ${esc(T('again'))}${MODE === 'death' ? ` · ${esc(keyName('watch'))} ${esc(T('watch how he did it'))}` : ''} · Esc ${esc(T('stop'))}</p>` +
        `<p><button type="button" class="btn primary" data-a="go">${esc(S.paused ? T('Go on') : T('Start · click'))}</button> ` +
        `<button type="button" class="btn ghost" data-a="opts">${esc(T('Options & keys'))}</button></p>` + (S.paused ? '' : rangeExtras());
      return;
    }
    if (S.phase === 'done') { result(); return; }
    el.hidden = true;
  }
  function done() {
    S.phase = 'done'; S.firing = false; S.held.clear();
    if (document.pointerLockElement === canvas) document.exitPointerLock();
    save();
    result();
  }
  const median = a => { const s = a.slice().sort((x, y) => x - y); return s.length ? s[s.length >> 1] : null; };
  const avg = a => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null);
  function matchOff() {                    // how far off his corner you looked in the match (degrees)
    if (MODE !== 'death') return null;
    const t = D.t_kill - (D.his ?? 0.6), k = NM.atClamped(S.R.paths[D.killer], t);
    if (!k) return null;
    const v = [k[0] - D.me[0], k[2] - D.me[2]], f = [Math.sin(D.me[3]), -Math.cos(D.me[3])], L = Math.hypot(...v) || 1;
    return Math.acos(Math.max(-1, Math.min(1, (v[0] * f[0] + v[1] * f[1]) / L))) / D2R;
  }
  function details() {                      // a few numbers per mode, kept with the run
    const out = {};
    if (MODE === 'hold') for (const [k, v] of Object.entries(S.styles)) out['style_' + k] = median(v);
    if (MOVING) {
      const sh = S.shots;
      out.still = sh.length ? sh.filter(s => s.sp <= ACCURATE).length / sh.length * 100 : 0;
      out.deaths = S.deaths; out.kills = S.kills;
    }
    if (MODE === 'track' && S.track) out.body = S.track.all ? S.track.body / S.track.all * 100 : 0;
    if (GF && S.shotLog.length) {                    // 5.17: the first bullet, bullets 2-4, 5 and on (% that hit)
      const sp = GF.sprayStats(S.shotLog);
      for (const k of ['first', 'early', 'late']) if (sp[k].hit !== null) out[k + '_hit'] = sp[k].hit;
    }
    if (GF && S.shotLog.length) {                    // 5.18: why you missed (counts), and the frame rate
      const w = GF.whyShare(S.shotLog);
      out.miss_aim = w.aim; out.miss_moving = w.moving; out.miss_spray = w.spray;
    }
    if (GF && S.frames.length > 60) { const f = GF.fpsStats(S.frames); out.fps = f.fps; out.low1 = f.low1; }
    if (SKILL && S.hpLeft.length) out.hp_left = median(S.hpLeft);           // 5.19: health left when you won
    if (MOVING && S.shots.length) {                  // 5.17: of the shots you stopped for, how many by a counter-strafe
      const st = S.shots.filter(s => s.sp <= ACCURATE);
      if (st.length) out.cs = st.filter(s => s.cs).length / st.length * 100;
    }
    if (MODE === 'retake' && S.lefts.length) out.left = median(S.lefts);
    if (RANGE && S.range) {                          // 5.26: the range's session
      const R = S.range;
      Object.assign(out, {shots: R.shots, hits: R.hits, heads: R.heads, acc: R.shots ? R.hits / R.shots * 100 : 0,
                          hs: R.hits ? R.heads / R.hits * 100 : 0, secs: O.secs || 120});
    }
    return out;
  }
  function result() {
    const el = $('dr-panel'), vals = S.reps.filter(v => v !== null);
    const pct = MODE === 'track' || MODE === 'clear';
    const his = MODE === 'death' ? D.his ?? null : MODE === 'hold' || MODE === 'postplant' ? react : null;
    const good = v => (pct ? v >= 60 : PLACE ? v <= AI.ON_IT * 2 : LINEUP ? v <= AI.ON_IT : his === null || v < his);
    const beat = vals.filter(good).length;
    const best = vals.length ? (pct ? Math.max(...vals) : Math.min(...vals)) : null, med = median(vals);
    const fmt = v => (v === null ? '–' : pct ? Math.round(v) + ' %' : DEG ? (+v).toFixed(1) + '°' : v.toFixed(2) + ' s');
    const top = pct ? 100 : DEG ? Math.max(AI.ON_IT * 4, ...vals) * 1.15 : Math.max(his || 0, ...vals, 0.3) * 1.15;
    const bars = S.reps.map((v, i) => `<div class="dr-bar"><span>${v === null ? T('miss') : pct ? Math.round(v) + '%' : DEG ? v.toFixed(1) + '°' : v.toFixed(2)}</span>` +
      `<i class="${v === null ? 'miss' : good(v) ? 'beat' : 'slow'}" style="height:${v === null ? 100 : Math.max(3, Math.round(v / top * 100))}%"></i><small>${i + 1}</small></div>`).join('');
    const off = avg(S.offs), mo = matchOff();
    const h = C.history || {}, meds = (h.medians || []).concat(med !== null && !S.histHasMe ? [med] : []);
    const head = RANGE ? `${esc(T('Kills'))} <span class="good">${S.kills}</span> · ${esc(T('median time to kill'))} <span class="good">${fmt(med)}</span>`   // 5.26
      : CUSTOM ? `${esc(T('Cleared'))} <span class="good">${vals.length} / ${S.reps.length}</span>`
      : MODE === 'death' && his !== null ? `${esc(T('You beat him'))} <span class="good">${beat} / ${S.reps.length}</span>`
      : MODE === 'hold' ? `${esc(T('Peeks won'))} <span class="good">${beat} / ${S.reps.length}</span>`
      : MODE === 'attack' ? `${esc(T('Spot taken'))} <span class="good">${vals.length} / ${S.reps.length}</span>`
      : MODE === 'track' ? `${esc(T('On his head'))} <span class="good">${fmt(best)}</span>`
      : MODE === 'clear' ? `${esc(T('Crosshair placement'))} <span class="good">${fmt(med)}</span>`
      : PLACE ? `${esc(T('Off their heads'))} <span class="good">${fmt(med)}</span>`
      : LINEUP ? `${esc(T('Off your lineups'))} <span class="good">${fmt(med)}</span>`
      : WALKS ? `${esc(T('Found'))} <span class="good">${vals.length} / ${S.reps.length}</span> · ${esc(T('median'))} <span class="good">${fmt(med)}</span>`
      : MODE === 'entry' ? `${esc(T('Site taken'))} <span class="good">${vals.length} / ${S.reps.length}</span>`
      : MODE === 'retake' ? `${esc(T('Retakes won'))} <span class="good">${vals.length} / ${S.reps.length}</span>`
      : MODE === 'postplant' ? `${esc(T('Post-plants won'))} <span class="good">${vals.length} / ${S.reps.length}</span>`
      : `${esc(T('Kills'))} <span class="good">${vals.length} / ${S.reps.length}</span>`;
    const facts = [];
    if (WALKS) facts.push(`<div class="dr-wide"><b>${esc(T('Each callout'))}</b><p>${(S.walkLog || []).map(w => `<span translate="no">${esc(w.label)}</span> <b class="${w.t === null ? 'bad' : ''}">${w.t === null ? esc(T('not found')) : w.t.toFixed(1) + ' s'}</b>`).join(' · ') || '–'}</p></div>`);
    if (RANGE && S.range) {                          // 5.26: the range's session
      const R = S.range, acc = R.shots ? Math.round(R.hits / R.shots * 100) : 0, hs = R.hits ? Math.round(R.heads / R.hits * 100) : 0;
      facts.push(`<div><b>${esc(T('Kills and hits'))}</b><p>${esc(T('kills'))} <b>${S.kills}</b> · ${esc(T('deaths'))} <b class="${S.deaths ? 'bad' : ''}">${S.deaths}</b> · ${esc(T('hit'))} <b>${acc} %</b> ${esc(T('of your shots'))} · ${esc(T('headshots'))} <b>${hs} %</b> ${esc(T('of your hits'))}</p></div>`);
      const pl = k => rangePlaces(k).map(([at, n]) => `<span translate="no">${esc(at)}</span> <b>${n}</b>`).join(' · ') || '–';   // 5.35
      facts.push(`<div><b>${esc(T('Where'))}</b><p>${esc(T('kills'))}: ${pl('kill')}</p><p>${esc(T('deaths'))}: ${pl('death')}</p><p class="muted small">${esc(T('On the minimap: green your kills, red where you died.'))}</p></div>`);
      if (R.rec && R.rec.me.length > 4) facts.push(`<div class="dr-wide dr-rp" id="dr-rp-host"></div>`);   // 5.47
      if (C.challenge_api && O.seed) facts.push(`<div class="dr-wide"><b>${esc(T('Challenge a friend'))}</b>
        <p class="small">${esc(T('A code for exactly this session: the same map, settings and enemies. Whoever enters it plays the same, and you both see the scores.'))}</p>
        <p id="dr-chal"><button type="button" class="btn small" data-a="challenge">${esc(T('Make a code'))}</button></p></div>`);   // 5.50
      if (C.challenge) facts.push(challengeBoard());
      if (O.strict) facts.push(`<div><b>${esc(T('Strict stopping'))}</b><p>${R.moving ? `<b class="bad">${R.moving}</b> ${esc(T('hits did nothing: you were still moving'))}` : esc(T('Every hit was from standing still.'))}</p></div>`);
    }
    if (MODE !== 'track' && !WALKS) facts.push(`<div><b>${esc(T('Your first shots'))}</b><p><span class="hd">${esc(T('head'))} ${S.firsts.head}</span> <span>${esc(T('body'))} ${S.firsts.body}</span> <span>${esc(T('legs'))} ${S.firsts.legs}</span> <span class="bad">${esc(T('missed'))} ${S.firsts.miss}</span></p></div>`);
    if (['death', 'hold', 'attack', 'entry', 'retake', 'postplant', 'range'].includes(MODE))
      facts.push(`<div><b>${esc(T('Your crosshair when he appeared'))}</b><p>${off !== null ? `${esc(T('On average'))} ${Math.round(off)}° ${esc(T('off him'))}.` : '–'}${mo !== null ? ` ${esc(T('In the match:'))} ${Math.round(mo)}°.` : ''}</p></div>`);
    if (MODE === 'hold') {
      const rows = Object.entries(S.styles).map(([k, v]) => `<span>${esc(T(STYLE[k] || k))} <b>${median(v).toFixed(2)} s</b></span>`).join(' ');
      facts.push(`<div><b>${esc(T('By kind of peek'))}</b><p>${rows || '–'}</p></div>`);
    }
    if (MOVING && !LINEUP && !WALKS) {
      const sh = S.shots, st = sh.filter(s => s.sp <= ACCURATE);
      const stopT = avg(st.filter(s => s.still > 0).map(s => s.still * 1000));
      const cs = st.filter(s => s.cs).length;
      facts.push(`<div><b>${esc(T('Stopped when you shot'))}</b><p>${sh.length ? `${Math.round(st.length / sh.length * 100)} % ${esc(T('of your shots'))}${stopT !== null ? ` · ${esc(T('after'))} ${Math.round(stopT)} ms` : ''}${st.length ? ` · ${Math.round(cs / st.length * 100)} % ${esc(T('by counter-strafing'))}` : ''}` : '–'}</p></div>`);
    }
    if (GF && S.shotLog.length >= 3 && !LINEUP && !WALKS) {   // 5.17: how your sprays went
      const sp = GF.sprayStats(S.shotLog), one = (k, label) => sp[k].n
        ? `<span>${esc(T(label))} <b>${Math.round(sp[k].hit)} %</b> <small class="muted">(${esc(T('head'))} ${Math.round(sp[k].head)} %)</small></span>` : '';
      facts.push(`<div class="dr-wide"><b>${esc(T('Hits by bullet'))}</b><p>${[one('first', 'first bullet'), one('early', 'bullets 2–4'), one('late', 'bullet 5 and on')].filter(Boolean).join(' · ')}</p>` +
        `<p class="muted small">${esc(T(sp.late.n && sp.first.n && sp.late.hit < sp.first.hit - 25 ? 'Your long sprays lose most of their bullets: tap or burst, and let the gun settle.' : 'Tap, burst, or spray: the gun settles after a short pause.'))}</p></div>`);
    }
    if (GF && !LINEUP && !WALKS && MODE !== 'track') {         // 5.18: why you missed
      const w = GF.whyShare(S.shotLog), n = w.aim + w.moving + w.spray;
      if (n) {
        const top = ['aim', 'moving', 'spray'].reduce((a, b) => (w[b] > w[a] ? b : a));
        const tip = {aim: 'Most misses were your aim: your crosshair wasn\'t on him. Have it where he\'ll show before he does.',
                     moving: 'Most misses came from moving: stop before you shoot (press the opposite key to stop faster).',
                     spray: 'Most misses came from the spray: shorter bursts, or pull down against the climb.'}[top];
        facts.push(`<div class="dr-wide"><b>${esc(T('Why you missed'))}</b><p>${['aim', 'moving', 'spray'].map(k =>
          `<span style="color:${ERR_COL[k]}">${esc(T({aim: 'your aim', moving: 'moving', spray: 'the spray'}[k]))} <b>${Math.round(w[k] / n * 100)} %</b></span>`).join(' · ')}
          <small class="muted">(${n} ${esc(T(n === 1 ? 'miss' : 'misses'))})</small></p><p class="muted small">${esc(T(tip))}</p></div>`);
      }
    }
    if (SKILL) {                                               // 5.19: they shot back
      const won = S.hpLeft.length;
      facts.push(`<div><b>${esc(T('They shot back'))} <span class="muted small">(${esc(T(O.skill_name || SKILL))})</span></b><p>${won
        ? `${esc(T('Health left when you won'))}: <b>${median(S.hpLeft)}</b> / ${HP_ME}${S.hpLeft.filter(h => h === HP_ME).length ? ` · ${S.hpLeft.filter(h => h === HP_ME).length} ${esc(T('without a scratch'))}` : ''}`
        : esc(T('You didn\'t win a duel yet.'))}</p></div>`);
    }
    if (GF && opt.fps && S.frames.length > 60) {
      const f = GF.fpsStats(S.frames);
      facts.push(`<div><b>${esc(T('Frame rate'))}</b><p>${f.fps} fps · 1 % low ${f.low1}</p></div>`);
    }
    if (MODE === 'track' && S.track) {
      const bins = S.track.bins.map(b => (b && b[0] ? b[1] / b[0] : 0));
      facts.push(`<div class="dr-wide"><b>${esc(T('On his head, second by second'))}</b><p class="dr-bins">${bins.map(v => `<i class="${v >= 0.6 ? 'beat' : v >= 0.3 ? 'slow' : 'miss'}"></i>`).join('')}</p></div>`);
      facts.push(`<div><b>${esc(T('On him at all'))}</b><p>${S.track.all ? Math.round(S.track.body / S.track.all * 100) : 0} %</p></div>`);
    }
    if (MODE === 'retake') facts.push(`<div><b>${esc(T('Left on the spike'))}</b><p>${S.lefts.length ? S.lefts.map(v => v.toFixed(1) + ' s').join(' · ') : '–'} · ${esc(T('kills'))} ${S.kills} · ${esc(T('deaths'))} ${S.deaths}</p></div>`);
    if (MODE === 'entry') facts.push(`<div><b>${esc(T('Kills and deaths'))}</b><p>${esc(T('kills'))} ${S.kills} · ${esc(T('deaths'))} ${S.deaths}</p></div>`);
    if (LINEUP && S.luErr && S.luErr.length) {   // 4.81: each lineup: on the spot, how far off
      facts.push(`<div class="dr-wide"><b>${esc(T('Your lineups'))}</b><p>${S.luErr.map(x => `${esc(x.name)}: ${x.pos > LU_POS
        ? `<span class="bad">${x.pos.toFixed(1)} m ${esc(T('off the spot'))}</span>` : `${x.aim.toFixed(1)}°`}`).join(' · ')}</p></div>`);
    }
    if (PLACE) {                             // 4.77: where it was: too low, too high, on it
      const sm = AI.placeSummary(S.placed || []);
      const ud = sm.up === null ? '–' : Math.abs(sm.up) < 0.5 ? T('at head height') : `${Math.abs(sm.up).toFixed(1)}° ${T(sm.up < 0 ? 'too low' : 'too high')}`;
      facts.push(`<div><b>${esc(T('Height, on average'))}</b><p>${esc(ud)}</p></div>`);
      facts.push(`<div><b>${esc(T('On the head (within 2°)'))}</b><p>${sm.n ? `${sm.on} / ${sm.n}` : '–'}${sm.worst !== null ? ` · ${esc(T('worst'))} ${Math.round(sm.worst)}°` : ''}</p></div>`);
    }
    if (MODE === 'clear') facts.push(`<div><b>${esc(T('Hiding places'))}</b><p>${S.hides.map(h2 => `<span class="${h2.off === null ? '' : h2.off <= 7 ? 'good' : 'bad'}">${h2.off === null ? '–' : Math.round(h2.off) + '°'}</span>`).join(' ')} · ${esc(T('kills'))} ${S.kills} · ${esc(T('deaths'))} ${S.deaths}</p></div>`);
    facts.push(`<div${C.chart ? ' class="dr-wide"' : ''}><b>${esc(T('Since the first time'))}</b><p>${meds.length > 1 ? `${esc(T('Median per session'))}: ${meds.slice(-5).map(fmt).join(' → ')}` : esc(T('Your first session on this spot.'))}</p>${C.chart || ''}</div>`);   // 4.73: the chart from the server
    el.hidden = false;
    el.innerHTML = `<div class="dr-res">
      <p class="muted small" translate="no">${esc(D.map)} · ${esc(MODE === 'death' ? `${D.where} · ${D.killer_agent} · ${D.weapon}` : title())}</p>
      <h2>${head}</h2>
      <div class="dr-nums"><div><b class="good">${fmt(best)}</b><small>${esc(T('your best'))}</small></div>
        <div><b>${fmt(med)}</b><small>${esc(T('your median'))}</small></div>
        ${his !== null && !pct ? `<div><b class="bad">${his.toFixed(2)} s</b><small>${esc(T(MODE === 'death' ? 'his time' : 'their reaction'))}</small></div>` : ''}</div>
      ${S.reps.length > 1 ? `<div class="dr-bars">${his !== null && !pct ? `<div class="dr-his-line" style="bottom:${Math.round(his / top * 100)}%"><span>${esc(T(MODE === 'death' ? 'his' : 'theirs'))} ${his.toFixed(2)} s</span></div>` : ''}${bars}</div>` : ''}
      <div class="dr-facts">${facts.join('')}</div>
      <p class="dr-btns">${C.next ? `<a class="btn primary" href="${esc(C.next)}">${esc(T('Next drill'))}</a>` : ''}
        <button type="button" class="btn ${C.next ? '' : 'primary'}" data-a="again">${esc(T('Again'))} (${esc(keyName('restart'))})</button>
        ${C.watch ? `<a class="btn ghost" href="${esc(C.watch)}">${esc(T('Watch the real death in the replay'))}</a>` : ''}
        <a href="${esc(C.list)}">${esc(T('Back to the list'))}</a></p>
      <p class="muted small" id="dr-saved">${C.can_save ? '' : esc(T('Not saved: this isn\'t your player.'))}</p></div>`;
    if (RANGE && S.range && S.range.rec && $('dr-rp-host')) replayView($('dr-rp-host'), S.range.rec, S.range.marks, T('The session from above'));
  }
  // 5.50: a challenge's scores (who entered the code, best session each)
  function challengeBoard() {
    const c = C.challenge, rows = (c.scores || []).map((x, i) => `<tr><td>${i + 1}</td><td translate="no">${esc(x.name)}</td><td>${x.kills}</td><td>${x.deaths}</td></tr>`).join('');
    return `<div class="dr-wide"><b>${esc(T('Challenge'))} <span translate="no">${esc(c.code)}</span></b> <span class="muted small">${esc(T('from'))} <span translate="no">${esc(c.by)}</span></span>` +
      (rows ? `<table class="small"><thead><tr><th>#</th><th>${esc(T('Player'))}</th><th>${esc(T('Kills'))}</th><th>${esc(T('Deaths'))}</th></tr></thead><tbody>${rows}</tbody></table>`
            : `<p class="muted small">${esc(T('Nobody has a score yet.'))}</p>`) + '</div>';
  }
  async function makeChallenge() {
    const el = $('dr-chal');
    try {
      const r = await fetch(C.challenge_api, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({map: C.map, seed: O.seed, opts: C.range_opts || {}})});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || 'no');
      el.innerHTML = `${esc(T('Code'))}: <b translate="no" style="font-size:18px;letter-spacing:2px">${esc(d.code)}</b> · <a href="${esc(d.url)}" translate="no">${esc(d.url)}</a>`;
    } catch (e) { el.textContent = T('That didn\'t work. Try again.'); }
  }
  // 5.50: earlier sessions, a teammate's run and where you die on this map, from above (before you start)
  function rangeExtras() {
    if (!RANGE) return '';
    const parts = [];
    if (C.watch_run) parts.push(`<p><button type="button" class="btn small" data-a="rp-load" data-src="${esc(C.watch_run.url)}">${esc(T('Watch'))} <span translate="no">${esc(C.watch_run.name)}</span>${esc(T('\'s run from above'))}</button></p>`);
    if ((C.replays || []).length) parts.push(`<p class="small"><b>${esc(T('Your last sessions here'))}</b> ` + C.replays.map(r =>
      `<button type="button" class="btn sm ghost" data-a="rp-load" data-src="${esc(r.url)}">${esc(new Date(r.at * 1000).toLocaleDateString())} · ${r.kills} ${esc(T('kills'))}</button>`).join(' ') + '</p>');
    if ((C.deaths_all || []).filter(m => m.k === 'death').length >= 3) parts.push(`<p><button type="button" class="btn sm ghost" data-a="rp-deaths">${esc(T('Where you die on this map'))}</button></p>`);
    if (C.challenge) parts.push(challengeBoard());
    return parts.length ? parts.join('') + '<div class="dr-rp" id="dr-rp-pre"></div>' : '';
  }
  async function loadReplay(url) {
    const host = $('dr-rp-pre');
    if (!host) return;
    try {
      const r = await fetch(url, {credentials: 'same-origin'});
      const d = await r.json();
      if (!r.ok) throw new Error('no');
      const rec = {me: d.me, foes: d.foes || {}, t: d.me.length ? d.me[d.me.length - 1][0] : 0};
      replayView(host, rec, d.marks || [], T('The session from above'));
    } catch (e) { host.textContent = T('That replay is gone.'); }
  }
  function deathsView(host, marks) {
    host.innerHTML = `<b>${esc(T('Where you die on this map'))}</b><canvas width="640" height="380" aria-label="${esc(T('Where you die on this map'))}"></canvas>
      <p class="muted small">${esc(T('Red crosses: where you died; green dots: your kills (your kept sessions here).'))}</p>`;
    const cv = host.querySelector('canvas'), g = cv.getContext('2d');
    const xs = marks.map(m => m.x), zs = marks.map(m => m.z);
    const box = [Math.min(...xs) - 8, Math.min(...zs) - 8, Math.max(...xs) + 8, Math.max(...zs) + 8];
    const to = V().plan && V().plan(g, box, cv.width, cv.height, S.me ? S.me.y : 0);
    if (!to) { host.textContent = T('The map isn\'t loaded yet.'); return; }
    for (const m of marks) drawMark(g, to, m);
  }
  function drawMark(g, to, m) {
    const [x, z] = to(m.x, m.z);
    if (m.k === 'kill') { g.fillStyle = 'rgba(70,220,140,.9)'; g.beginPath(); g.arc(x, z, 3.5, 0, Math.PI * 2); g.fill(); }
    else { g.strokeStyle = '#ff3b4e'; g.lineWidth = 2.5; g.beginPath(); g.moveTo(x - 5, z - 5); g.lineTo(x + 5, z + 5); g.moveTo(x + 5, z - 5); g.lineTo(x - 5, z + 5); g.stroke(); }
  }
  // 5.47: the range session from above: your path and theirs, your kills and deaths, played back (4× as fast) or scrubbed;
  // 5.50: into any host (after a session, or an earlier one / a teammate's before you start)
  function replayView(host, rec, marks, title) {
    const end = Math.ceil(rec.t || 0);
    host.innerHTML = `<b>${esc(title)}</b>
        <canvas width="640" height="380" aria-label="${esc(title)}"></canvas>
        <p class="row" style="gap:8px;align-items:center"><button type="button" class="btn small" data-rp="play">${esc(T('Play'))}</button>
        <input type="range" min="0" max="${end}" step="0.25" value="${end}" style="flex:1" aria-label="${esc(T('Time'))}">
        <span class="muted small" data-rp="at"></span></p>
        <p class="muted small">${esc(T('You yellow, your enemies red; green dots your kills, red crosses where you died.'))}</p>`;
    const cv = host.querySelector('canvas'), R = {marks: marks || []};
    if (!cv || !rec || !V().plan) return;
    const g = cv.getContext('2d'), W = cv.width, H = cv.height;
    const xs = [], zs = [];
    for (const p of rec.me) { xs.push(p[1]); zs.push(p[2]); }
    for (const id in rec.foes) for (const p of rec.foes[id]) { xs.push(p[1]); zs.push(p[2]); }
    const box = [Math.min(...xs) - 6, Math.min(...zs) - 6, Math.max(...xs) + 6, Math.max(...zs) + 6];
    const ys = rec.me.map(p => p[4]).sort((a, b) => a - b), y = ys[ys.length >> 1];
    const bg = document.createElement('canvas'); bg.width = W; bg.height = H;
    const to = V().plan(bg.getContext('2d'), box, W, H, y);
    if (!to) return;
    const slider = host.querySelector('input[type=range]'), btn = host.querySelector('[data-rp=play]'), at = host.querySelector('[data-rp=at]');
    const near = (list, t) => { let b = null; for (const p of list) { if (p[0] > t + 0.13) break; if (t - p[0] < 0.3) b = p; } return b; };
    const draw = t => {
      g.drawImage(bg, 0, 0);
      const mine = rec.me.filter(p => p[0] <= t);
      g.lineJoin = 'round'; g.lineCap = 'round';
      g.strokeStyle = 'rgba(255,209,102,.55)'; g.lineWidth = 2; g.beginPath();
      mine.forEach((p, i) => { const [x, z] = to(p[1], p[2]); if (i) g.lineTo(x, z); else g.moveTo(x, z); });
      g.stroke();
      for (const id in rec.foes) {
        const p = near(rec.foes[id], t);
        if (!p) continue;
        const [x, z] = to(p[1], p[2]);
        g.fillStyle = '#ff3b4e'; g.strokeStyle = '#fff'; g.lineWidth = 1.5;
        g.beginPath(); g.arc(x, z, 5, 0, Math.PI * 2); g.fill(); g.stroke();
      }
      for (const m of R.marks) if ((m.t ?? 0) <= t) drawMark(g, to, m);
      const me = mine[mine.length - 1];
      if (me) {
        const [x, z] = to(me[1], me[2]), a = me[3];
        g.save(); g.translate(x, z); g.rotate(a);
        g.fillStyle = 'rgba(255,209,102,.25)'; g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 34, -Math.PI / 2 - 0.55, -Math.PI / 2 + 0.55); g.fill();
        g.fillStyle = '#ffd166'; g.strokeStyle = 'rgba(0,0,0,.7)'; g.lineWidth = 1.5;
        g.beginPath(); g.moveTo(0, -8); g.lineTo(-6, 6); g.lineTo(6, 6); g.closePath(); g.fill(); g.stroke();
        g.restore();
      }
      at.textContent = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
    };
    let playing = false, last = 0;
    const loop = now => {
      if (!playing || !cv.isConnected) return;
      const t = Math.min(+slider.max, +slider.value + (last ? (now - last) / 1000 * 4 : 0));
      last = now; slider.value = t; draw(t);
      if (t >= +slider.max) { playing = false; btn.textContent = T('Play'); return; }
      requestAnimationFrame(loop);
    };
    btn.addEventListener('click', () => {
      playing = !playing; last = 0; btn.textContent = T(playing ? 'Pause' : 'Play');
      if (playing) { if (+slider.value >= +slider.max) slider.value = 0; requestAnimationFrame(loop); }
    });
    slider.addEventListener('input', () => { playing = false; btn.textContent = T('Play'); draw(+slider.value); });
    draw(+slider.value);
  }
  async function save() {
    if (!C.can_save || S.saved || !S.reps.length) return;
    S.saved = true;
    try {
      const r = await fetch(C.runs_api, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({kind: MODE, reps: S.reps, his: MODE === 'death' ? D.his ?? null : MODE === 'hold' || MODE === 'postplant' ? react : null,
                              first: S.firsts, off: avg(S.offs), detail: details(),
                              // 4.65: what the weekly view calls it
                              map: C.map || D.map || '', where: MODE === 'death' ? [D.where, D.killer_agent].filter(Boolean).join(' vs ') : (C.title || ''),
                              // 5.50: the range session from above (to watch again) and the challenge it belongs to
                              ...(RANGE && S.range && S.range.rec ? {replay: {map: C.map, me: S.range.rec.me, foes: S.range.rec.foes, marks: S.range.marks}} : {}),
                              ...(C.challenge ? {challenge: C.challenge.code} : {})})});
      const d = await r.json();
      if (r.ok && d.history) { C.history = d.history; S.histHasMe = true; }
      if (r.ok && d.chart !== undefined) { C.chart = d.chart; if (S.phase === 'done') result(); }   // 4.73: with this session
      const el = $('dr-saved'); if (el) el.textContent = r.ok ? T('Saved.') : (d.error || '');
    } catch (e) {}
  }

  // ------------------------------------------------------------------------------------------ input
  async function lock() {
    try { const p = canvas.requestPointerLock({unadjustedMovement: true}); if (p && p.then) await p; }
    catch (e) { try { await canvas.requestPointerLock(); } catch (e2) {} }
  }
  function go() {
    if (S.phase === 'loading' || S.phase === 'error') return;
    lock();
    if (CREATE && S.paused) { S.paused = false; S.phase = 'run'; S.msg = toolBar(); panel(); return; }   // 5.20: build on
    if (S.paused) {                         // a rep stopped by Esc starts again from the beginning
      S.paused = false;
      if (S.reps.length >= opt.reps) done(); else startRep();
      return;
    }
    if (S.phase === 'ready' || S.phase === 'done') restart();
  }
  document.addEventListener('pointerlockchange', () => {
    if (document.pointerLockElement === canvas) return;
    S.firing = false; S.ads = false; S.held.clear();
    if (['run', 'count', 'watch', 'between', 'replay'].includes(S.phase)) {
      S.paused = true; S.phase = 'hold'; S.msg = '';
      panel(); hud(true);
    }
  });
  document.addEventListener('mousemove', e => {
    if (document.pointerLockElement !== canvas || S.phase === 'done') return;
    const k = YAW * (+C.sens || 0.4) / Math.max(0.25, +C.scale || 1) / zoom() * D2R;
    S.yaw += e.movementX * k;
    S.pitch = Math.max(-1.55, Math.min(1.55, S.pitch - e.movementY * k));
  });
  function act(code, down) {
    if (down) S.held.add(code); else S.held.delete(code);
    for (const a of KB.actionsOf(keys, code)) {
      if (a === 'shoot') { S.firing = down; if (down) shoot(); }
      else if (a === 'ads') { if (CREATE) { if (down && S.phase === 'run') takeAway(); } else S.ads = down && (gun.zoom || 1) > 1; }
      else if (!down) continue;
      else if (a === 'reload') startReload();
      else if (a === 'primary' || a === 'sidearm') switchGun(a);         // 5.26
      else if (SLOT_OF[a]) cast(SLOT_OF[a]);
      else if (a === 'restart') { if (document.pointerLockElement !== canvas) lock(); S.paused = false; restart(); }
      else if (a === 'next') { if (S.phase === 'replay') endReplay(); if (S.phase === 'between' && !S.paused) S.until = 0; }
      else if (a === 'watch') { if (MODE === 'death' && (document.pointerLockElement === canvas || S.phase === 'done')) { if (S.phase === 'done') lock(); watch(); } }
      else if (a === 'full') {
        const el = $('dr');
        if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
        else if (el.requestFullscreen) el.requestFullscreen().then(() => {     // Ctrl & co. stay in the page
          try { if (navigator.keyboard && navigator.keyboard.lock) navigator.keyboard.lock(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyC']).catch(() => {}); } catch (err) {}
        }).catch(() => {});
      }
    }
  }
  const locked = () => document.pointerLockElement === canvas;
  const typing = e => /INPUT|TEXTAREA|SELECT/.test((e.target && e.target.tagName) || '');
  document.addEventListener('keydown', e => {
    if (typing(e) || !$('dr-opts').hidden) return;
    if (e.code === 'Escape') return;
    if (!locked() && !['restart', 'full', 'watch'].some(a => keys[a] && keys[a].includes(e.code))) return;
    if (CREATE && locked() && /^Digit[1-8]$/.test(e.code)) { e.preventDefault(); setTool(+e.code.slice(5) - 1); return; }   // 5.20
    if (KB.actionsOf(keys, e.code).length || (locked() && e.ctrlKey)) e.preventDefault();
    if (!e.repeat) act(e.code, true);
  });
  document.addEventListener('keyup', e => { if (locked() || S.held.has(e.code)) act(e.code, false); });
  window.addEventListener('blur', () => { S.held.clear(); S.firing = false; });
  canvas.addEventListener('mousedown', e => {
    if (!locked()) return;
    e.preventDefault();
    act(KB.codeOfMouse(e.button), true);
  });
  document.addEventListener('mouseup', e => { if (locked()) act(KB.codeOfMouse(e.button), false); });
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  canvas.addEventListener('wheel', e => {
    if (!locked()) return;
    e.preventDefault();
    if (CREATE) { setTool(S.tool + (e.deltaY < 0 ? TOOLS.length - 1 : 1)); return; }   // 5.20: the next tool
    const c = e.deltaY < 0 ? 'WheelUp' : 'WheelDown';
    act(c, true); act(c, false);
  }, {passive: false});
  canvas.addEventListener('click', () => { if (!locked() && (S.phase === 'ready' || S.paused)) go(); });
  $('dr-panel').addEventListener('click', e => {
    const b = e.target.closest('[data-a]'); if (!b) return;
    if (b.dataset.a === 'go') go();
    else if (b.dataset.a === 'again') { lock(); restart(); }
    else if (b.dataset.a === 'opts') openOpts();
    else if (b.dataset.a === 'save') saveSpot();                        // 5.20
    else if (b.dataset.a === 'challenge') makeChallenge();              // 5.50
    else if (b.dataset.a === 'rp-load') loadReplay(b.dataset.src);
    else if (b.dataset.a === 'rp-deaths' && $('dr-rp-pre')) deathsView($('dr-rp-pre'), C.deaths_all || []);
  });

  // ------------------------------------------------------------------------------------------ options and keys
  function openOpts() {
    const el = $('dr-opts');
    el.hidden = false;
    $('dr-o-speed').value = String(opt.speed); $('dr-o-heads').checked = !!opt.heads; $('dr-o-reps').value = String(opt.reps);
    if ($('dr-o-replay')) $('dr-o-replay').checked = !!opt.replay;
    for (const k of ['gun', 'left', 'fe', 'graph', 'fps', 'stretch', 'myxh', 'solid']) if ($('dr-o-' + k)) $('dr-o-' + k).checked = !!opt[k];   // 5.17, 5.18, 5.21, 5.22
    if ($('dr-o-myxh')) $('dr-o-myxh').closest('label').hidden = !MYXH;
    if ($('dr-o-res')) $('dr-o-res').value = String(opt.res);
    if ($('dr-o-arms')) {                                  // 5.23: whose first-person arms hold the gun
      const sel = $('dr-o-arms'), names = Object.keys(FP.arms || {}).sort();
      sel.innerHTML = `<option value="">${esc(T('The agent you play'))}</option>` + names.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join('');
      sel.value = names.includes(opt.arms) ? opt.arms : '';
      sel.closest('label').hidden = !names.length;
    }
    $('dr-o-speed').closest('label').hidden = MODE !== 'death';
    $('dr-o-reps').closest('label').hidden = MODE !== 'death';
    KB.editor($('dr-keys'), {keys, defaults: C.defaults || keys, actions: C.actions, api: C.keys_api, onSave: k => { keys = k; panel(); }});
  }
  $('dr-opts').addEventListener('change', () => {
    opt.heads = $('dr-o-heads').checked;
    if ($('dr-o-replay')) opt.replay = $('dr-o-replay').checked;
    for (const k of ['gun', 'left', 'fe', 'graph', 'fps', 'stretch', 'myxh', 'solid']) if ($('dr-o-' + k)) opt[k] = $('dr-o-' + k).checked;   // 5.17, 5.18, 5.21, 5.22
    if ($('dr-o-res')) opt.res = [0.5, 0.75, 1].includes(+$('dr-o-res').value) ? +$('dr-o-res').value : 1;
    if ($('dr-o-arms')) opt.arms = $('dr-o-arms').value || '';
    errSeen = -1;
    if (MODE === 'death') { opt.speed = +$('dr-o-speed').value || 1; opt.reps = +$('dr-o-reps').value || 10; }
    saveOpt(); hud(true);
  });
  $('dr-opts-x').addEventListener('click', () => { $('dr-opts').hidden = true; panel(); });

  // ------------------------------------------------------------------------------------------ start
  if (MODE === 'death') {
    $('dr-info').innerHTML = `<b translate="no">${esc(D.map)} · ${esc(D.where || '?')}</b><small><span translate="no">${esc(D.killer_agent)} · ${esc(D.weapon)}</span>` +
      `${D.kwhere ? ' · ' + esc(T('from')) + ' <span translate="no">' + esc(D.kwhere) + '</span>' : ''}${D.first === 'killer' ? ' · ' + esc(T('he saw you first')) : ''}</small>`;
  } else {
    const what = MODE === 'hold' ? (O.styles || []).map(s => T(STYLE[s] || s)).join(', ') : MODE === 'track' ? 'ADAD'
      : LINEUP ? (RECORD ? T('recording') : `${LU.length} ${T(LU.length === 1 ? 'lineup' : 'lineups')}`)
      : WALKS ? `${opt.reps} ${T('callouts')}`
      : MODE === 'attack' ? `${Math.min(3, SP.defs.length)} ${T('defenders')}`
      : MODE === 'entry' ? `${Math.min(NFOES, SP.hides.length)} ${T('defenders')}`
      : MODE === 'retake' ? `${Math.min(NFOES, SP.posts.length)} ${T('attackers')}`
      : MODE === 'postplant' ? `${NFOES} ${T('retakers')}`
      : CREATE ? T('Creator') : CUSTOM ? `${BOTS.length} ${T(BOTS.length === 1 ? 'enemy' : 'enemies')} · ${BOXES.length} ${T(BOXES.length === 1 ? 'box' : 'boxes')}`
      : RANGE ? `${O.bots || 3} ${T('at once')} · ${Math.round((O.secs || 120) / 60)} min`        // 5.26
      : `${SP.hides.length} ${T('hiding places')}`;
    const diff = SKILL ? (O.skill_name || SKILL) : (O.diff || 'medium').replace(/^./, c => c.toUpperCase());   // 5.19: their skill
    $('dr-info').innerHTML = CREATE ? `<b translate="no">${esc(D.map)} · ${esc(title())}</b><small>${esc(T('Build your spot'))}</small>`   // 5.20
      : `<b translate="no">${esc(D.map)} · ${esc(title())}</b><small>${esc(T(diff))} · <span translate="no">${esc(gun.name)}</span> · ${esc(what)}</small>`;
  }
  if (CREATE) { $('dr').classList.add('dr-creating'); $('dr-reps').hidden = true; }   // 5.20
  if (C.anims && V().anims) V().anims(C.anims);
  V().setLayer({tick, models, objects, radar, viewmodel, boxes, ready: () => camera()});
  V().setOpt('labels', false); V().setOpt('radar', true);    // like the game: the minimap in the corner (not saved)
  panel();
  load();
  window.nexusDrill = {state: () => ({phase: S.phase, t: S.t, teamUtil: S.teamUtil, reps: S.reps.slice(), seen: S.foes.length ? S.foes[0].seen : null,
                                      kill: S.foes.some(f => f.dead), ammo: S.ammo, yaw: S.yaw, pitch: S.pitch,
                                      hp: S.foes.length ? S.foes[0].hp : null, firsts: {...S.firsts}, paused: S.paused,
                                      foes: S.foes.length, me: {...S.me}, speed: speed(), mode: MODE, dead: S.dead,
                                      hides: S.hides.map(h => ({open: h.open, off: h.off})),
                                      spike: S.spike ? {...S.spike} : null, defusing: S.defusing,
                                      myhp: S.hp, revealed: S.t < S.revealed, slowed: S.slowed, util: S.U.length,
                                      walk: S.walkTo ? {label: S.walkTo.label, x: S.walkTo.x, y: S.walkTo.y, z: S.walkTo.z} : null,
                                      walkLog: (S.walkLog || []).slice(), msg: S.msg,
                                      spray: S.spray, kick: {...S.kick}, shots: S.shotLog.length, cs: S.me.cs ?? null,
                                      why: GF ? GF.whyShare(S.shotLog) : null, opt: {...opt},
                                      skill: SKILL, hits: S.hits.slice(), hpLeft: S.hpLeft.slice(),
                                      tool: TOOLS[S.tool], bots: BOTS.map(b => ({...b})), boxes: BOXES.map(b => ({...b})), stand: S.stand,
                                      spotId: S.spotId, dirty: S.dirty}),
                       creator: {put, takeAway, setTool, save: saveSpot, boxes},                   // 5.20
                       shotLog: () => S.shotLog.slice(), viewmodel,                       // 5.17
                       vmTune: o => Object.assign(VM_TUNE, o || {}),
                       utilNow: () => S.U.map(u => ({type: u.type, agent: u.agent, t0: u.t0, t1: u.t1, x: u.x, z: u.z, arm: u.arm, live: NM.live(u, S.t), team: !!u.team})),
                       hitboxes: (i = 0) => (S.foes[i] ? hitboxes(S.foes[i]) : []),
                       aimAt: p => { const v = sub(p, eye()), L = Math.hypot(...v); S.yaw = Math.atan2(v[0], -v[2]); S.pitch = Math.asin(v[1] / L); },
                       shoot: () => { shoot(); }, start: () => { restart(); }, eye, keys: () => keys, act, models,
                       // for tests: stand dist metres in front of where he is at t (he faces you)
                       faceOff: (t, dist) => {
                         const p = NM.atClamped(S.R.paths[D.killer], t), f = [Math.sin(p[3]), -Math.cos(p[3])];
                         D.me = [p[0] + f[0] * dist, p[1], p[2] + f[1] * dist, Math.atan2(-f[0], f[1])]; place(D.me);
                       },
                       goTo: p => { S.me.x = p[0]; S.me.y = p[1]; S.me.z = p[2]; },          // for tests: stand there
                       trackSecs: s => { if (S.track) S.track.secs = s; },                  // for tests: shorter
                       range: () => (S.range ? {kills: S.kills, deaths: S.deaths, shots: S.range.shots, hits: S.range.hits,        // 5.26
                                               heads: S.range.heads, ttk: S.range.ttk.slice(), gun: gun.name, ammo: S.ammo,
                                               live: S.foes.filter(f => !f.dead && !hiding(f)).length, all: S.foes.length} : null),
                       rangeSecs: s => { O.secs = s; }, switchGun,                           // for tests: shorter, 1 / 2
                       foeAt: (i = 0) => (S.foes[i] ? foeAt(S.foes[i], S.t) : null), spot: () => SP,
                       foeInfo: (i = 0) => (S.foes[i] ? {at: S.foes[i].at, swing: S.foes[i].swing || null, seen: S.foes[i].seen,
                                                          hp: S.foes[i].hp, blind: S.foes[i].blind || 0, daze: S.foes[i].daze || 0, rev: S.foes[i].rev || 0} : null),
                       kit: () => ({...S.kit}),
                       replay: () => (S.rp ? {t0: S.rp.t0, t1: S.rp.t1, had: S.rp.had, killer: S.foes.indexOf(S.rp.f), on: S.phase === 'replay'} : null),
                       heard: () => S.heard, plan: () => S.foes.map(f => ({cross: !!f.cross, shifts: !!f.shifts})),
                       foeDead: i => !!(S.foes[i] && S.foes[i].dead)};
})();
