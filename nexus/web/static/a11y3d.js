// 5.69: easier to see in the 3D views (replay, strat in 3D, the 3D maps): team colours for colour-blind players or
// with more contrast, and bigger labels. Kept on this device (localStorage); a small "Aa" button changes it.
(function () {
  const KEY = 'nx-3d-a11y';
  const PALETTES = {
    normal: null,
    cvd: {us: '#3b82f6', them: '#f59e0b', you: '#ffffff'},          // blue / orange: apart for red-green colour blindness
    contrast: {us: '#00e5ff', them: '#ff2d95', you: '#ffff00'},
  };
  const SCALES = [1, 1.3, 1.6];
  let st = {palette: 'normal', scale: 1};
  try { Object.assign(st, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) {}
  if (!(st.palette in PALETTES)) st.palette = 'normal';
  if (!SCALES.includes(st.scale)) st.scale = 1;
  window.NX3D = {
    col(name, fallback) { const p = PALETTES[st.palette]; return (p && p[name]) || fallback; },
    scale: st.scale,
    palette: st.palette,
  };
  function save() { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} location.reload(); }
  window.addEventListener('DOMContentLoaded', () => {
    const b = document.createElement('div');
    b.className = 'nx3d-a11y';
    b.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:50;display:flex;gap:4px;background:rgba(15,17,26,.85);padding:4px;border-radius:8px';
    const names = {normal: 'Colours: normal', cvd: 'Colours: colour-blind (blue/orange)', contrast: 'Colours: high contrast'};
    const tr = s => (window.vcT ? window.vcT(s) : s);
    const mk = (label, title, on) => { const x = document.createElement('button'); x.type = 'button'; x.className = 'btn sm ghost'; x.textContent = label; x.title = tr(title); x.setAttribute('aria-label', tr(title)); x.onclick = on; b.appendChild(x); };
    mk('🎨', names[st.palette], () => { const k = Object.keys(PALETTES); st.palette = k[(k.indexOf(st.palette) + 1) % k.length]; save(); });
    mk('Aa', `Label size: ${Math.round(st.scale * 100)} %`, () => { st.scale = SCALES[(SCALES.indexOf(st.scale) + 1) % SCALES.length]; save(); });
    document.body.appendChild(b);
  });
})();
