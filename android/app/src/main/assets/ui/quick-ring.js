'use strict';
// PHASE 2 UI shell only. Android toggles and persistence are intentionally not connected.
(() => {
  const home = document.querySelector('#home');
  const ring = document.querySelector('#quick-ring');
  const wheel = document.querySelector('#quick-ring-wheel');
  const backdrop = document.querySelector('#quick-ring-backdrop');
  if (!home || !ring || !wheel || !backdrop) return;
  const items = [['◉','Wi-Fi'],['ᛒ','Bluetooth'],['▱','低電力'],['▣','画面回転'],['☼','明るさ'],['✦','ライト'],['✈','機内モード']];
  for (const [index, [symbol, label]] of items.entries()) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'quick-ring-item';
    button.style.setProperty('--angle', (index * 360 / items.length) + 'deg');
    button.setAttribute('aria-label', label + '（準備中）');
    const icon = document.createElement('span');
    icon.textContent = symbol;
    button.append(icon, document.createTextNode(label));
    button.addEventListener('click', () => { document.querySelector('#quick-ring-label').textContent = label + '：準備中'; });
    wheel.append(button);
  }
  // Temporary diagnostic for Android WebView long-press failures; no native permissions.
  const diagnostic = document.createElement('output');
  diagnostic.setAttribute('aria-live', 'off');
  diagnostic.style.cssText = 'position:fixed;bottom:32px;left:12px;right:32px;z-index:20;pointer-events:none;background:#130a20e8;color:#fff;padding:8px 10px;border-radius:8px;font:12px system-ui;white-space:normal;display:none';
  document.querySelector('#device').append(diagnostic);
  let diagnosticHide;
  function trace(message) {
    diagnostic.textContent = 'QR診断: ' + message;
    diagnostic.style.display = 'block';
    clearTimeout(diagnosticHide);
    diagnosticHide = setTimeout(() => { diagnostic.style.display = 'none'; }, 4500);
  }
  document.addEventListener('pointerdown', event => {
    if (document.querySelector('#device').dataset.screen === 'home')
      trace('DOWN ' + (event.target.id || event.target.className || event.target.tagName) + ' / ' + event.pointerType);
  }, true);
  document.addEventListener('pointercancel', () => trace('CANCEL (WebView gesture)'), true);
  document.addEventListener('contextmenu', event => {
    if (document.querySelector('#device').dataset.screen === 'home') trace('CONTEXTMENU ' + event.target.tagName);
  }, true);
  let pending = null;
  let start = null;
  function cancelPending() { if (pending !== null) clearTimeout(pending); pending = null; start = null; }
  function close() { cancelPending(); ring.hidden = true; }
  function open(x, y) {
    if (document.querySelector('#device').dataset.screen !== 'home') return;
    const rect = document.querySelector('#device').getBoundingClientRect();
    const radius = 130;
    const cx = Math.max(radius, Math.min(x - rect.left, rect.width - radius));
    const cy = Math.max(radius, Math.min(y - rect.top, rect.height - radius));
    ring.style.setProperty('--ring-x', cx + 'px');
    ring.style.setProperty('--ring-y', cy + 'px');
    document.querySelector('#quick-ring-label').textContent = 'Quick Ring';
    ring.hidden = false;
    trace('OPEN OK');
  }
  home.addEventListener('pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary || !ring.hidden) { trace('BLOCK: pointer/ring'); return; }
    // Allow the passive clock and blank home area; never steal interactive controls.
    if (event.target.closest('#edge-dock, #notification-preview, button, a, input, select, textarea, [role="button"]')) { trace('BLOCK: protected target'); return; }
    start = {id:event.pointerId, x:event.clientX, y:event.clientY};
    trace('HOLD started (550ms)');
    pending = setTimeout(() => { const point = start; pending = null; start = null; if (point) open(point.x, point.y); }, 550);
  });
  home.addEventListener('pointermove', event => {
    if (start && event.pointerId === start.id && Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12) cancelPending();
  });
  document.addEventListener('pointerup', event => { if (start) trace('UP before 550ms'); cancelPending(); });
  document.addEventListener('pointercancel', cancelPending);
  home.addEventListener('contextmenu', event => {
    if (event.target.closest('#edge-dock, #notification-preview, button, a, input, select, textarea, [role="button"]')) return;
    event.preventDefault();
  });
  backdrop.addEventListener('click', close);
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && !ring.hidden) close(); });
  new MutationObserver(() => { if (document.querySelector('#device').dataset.screen !== 'home') close(); })
    .observe(document.querySelector('#device'), {attributes:true, attributeFilter:['data-screen']});
})();
