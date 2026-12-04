// 5.21: VALORANT's primary crosshair, drawn the way the game draws it, for the aim trainer (trainer.js) and the drills
// on maps (drill.js). A crosshair is the trainer's shape (stats/trainer.py clean_crosshair; from your VALORANT
// profiles: stats/gamesettings.py crosshair_of): colour, outlines (ot thickness, oo opacity), centre dot (dt, da),
// inner lines (it thickness, il/iv length, ig vertical own length, io gap, ia opacity) and outer lines (ot2, ol/ov,
// og, oo2, oa). No page in here: tests run it in node with a fake canvas.
(function (root) {
  'use strict';
  // ctx: a 2D canvas context; (cx, cy): the centre pixel; s: screen pixels per crosshair pixel; spread: pixels added
  // to the gaps (the drills' "firing error")
  // Mirror-exact on all four sides. An odd thickness is centred on the centre pixel, an even one on the corner
  // between pixels; the gap is measured from that centre, the same on every side.
  function draw(ctx, x, cx, cy, s = 1, spread = 0) {
    const rects = [];                 // [x, y, w, h, alpha], whole pixels only
    const lines = (t, l, v, off, a) => {
      if (!t || (!l && !v)) return;
      const T = Math.round(t), odd = T % 2 === 1, u = s;
      const lo = c => (odd ? c - (T - 1) / 2 * u : c - T / 2 * u);                     // first pixel of the bar across
      const far = c => (odd ? c + u : c);                                               // first pixel after the centre
      const o = Math.round(off) * u + Math.round(spread), L = Math.round(l) * u, V = Math.round(v) * u, W = T * u;
      if (L) { rects.push([far(cx) + o, lo(cy), L, W, a]); rects.push([cx - o - L, lo(cy), L, W, a]); }
      if (V) { rects.push([lo(cx), far(cy) + o, W, V, a]); rects.push([lo(cx), cy - o - V, W, V, a]); }
    };
    if (x.inner) lines(x.it, x.il, x.ig ? x.iv : x.il, x.io, x.ia);
    if (x.outer) lines(x.ot2, x.ol, x.og ? x.ov : x.ol, x.oo2, x.oa);
    if (x.dot) {
      const D = Math.round(x.dt), st = D % 2 ? (D - 1) / 2 * s : D / 2 * s;
      rects.push([cx - st, cy - st, D * s, D * s, x.da]);
    }
    for (const r of rects) { r[0] = Math.round(r[0]); r[1] = Math.round(r[1]); }
    if (x.outline && x.oo > 0) {
      const w = Math.round(x.ot) * s;
      ctx.fillStyle = `rgba(0,0,0,${x.oo})`;
      for (const [rx, ry, rw, rh, a] of rects) if (a > 0) ctx.fillRect(rx - w, ry - w, rw + 2 * w, rh + 2 * w);
    }
    ctx.fillStyle = x.color;
    for (const [rx, ry, rw, rh, a] of rects) { ctx.globalAlpha = a; ctx.fillRect(rx, ry, rw, rh); }
    ctx.globalAlpha = 1;
    return rects.length;
  }
  // how far the crosshair reaches from its centre (pixels, with the outline): for sizing a canvas
  function reach(x) {
    const r = [x.inner ? x.io + Math.max(x.il, x.ig ? x.iv : 0) : 0, x.outer ? x.oo2 + Math.max(x.ol, x.og ? x.ov : 0) : 0, x.dot ? x.dt : 0];
    return Math.ceil(Math.max(...r) + (x.outline ? x.ot : 0) + 2);
  }
  const api = {draw, reach};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.NexusCrosshair = api;
})(typeof window !== 'undefined' ? window : this);
