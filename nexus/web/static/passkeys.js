// 5.14: passkeys. Uses the browser's own JSON helpers (Chrome/Edge 129+, Safari 18+, Firefox 119+).
(function () {
  const ok = window.PublicKeyCredential && PublicKeyCredential.parseCreationOptionsFromJSON;
  async function post(url, body) {
    const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
    return d;
  }
  function say(el, text) { if (el) el.textContent = text; }
  document.querySelectorAll('[data-passkey-add]').forEach(btn => btn.addEventListener('click', async () => {
    const out = document.getElementById(btn.dataset.out);
    if (!ok) return say(out, 'This browser can\'t make passkeys yet (update it, or use Chrome, Edge, Safari or Firefox).');
    try {
      const opts = PublicKeyCredential.parseCreationOptionsFromJSON(await post(btn.dataset.passkeyAdd));
      const cred = await navigator.credentials.create({publicKey: opts});
      const name = (document.getElementById(btn.dataset.name) || {}).value || '';
      await post(btn.dataset.save, {credential: cred.toJSON(), name});
      location.reload();
    } catch (e) { say(out, e.name === 'NotAllowedError' ? 'Cancelled.' : e.message); }
  }));
  document.querySelectorAll('[data-passkey-login]').forEach(btn => btn.addEventListener('click', async () => {
    const out = document.getElementById(btn.dataset.out);
    if (!ok) return say(out, 'This browser can\'t use passkeys yet.');
    try {
      const opts = PublicKeyCredential.parseRequestOptionsFromJSON(await post(btn.dataset.passkeyLogin));
      const cred = await navigator.credentials.get({publicKey: opts});
      const d = await post(btn.dataset.go, {credential: cred.toJSON()});
      location.href = d.next || '/';
    } catch (e) { say(out, e.name === 'NotAllowedError' ? 'Cancelled.' : e.message); }
  }));
})();
