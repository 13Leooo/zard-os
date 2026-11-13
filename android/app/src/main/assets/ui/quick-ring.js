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
  // Android WebView can start text selection even after CSS user-select:none.
  // Clear selection only on the non-editable home surface, leaving other screens alone.
  document.addEventListener('selectionchange', () => {
    if (document.querySelector('#device').dataset.screen !== 'home') return;
    const selection = window.getSelection();
    if (selection && !selection.isCollapsed) selection.removeAllRanges();
  });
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
    window.getSelection()?.removeAllRanges();
  }
  home.addEventListener('pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary || !ring.hidden) return;
    // Allow the passive clock and blank home area; never steal interactive controls.
    if (event.target.closest('#edge-dock, #notification-preview, button, a, input, select, textarea, [role="button"]')) return;
    start = {id:event.pointerId, x:event.clientX, y:event.clientY};
    pending = setTimeout(() => { const point = start; pending = null; start = null; if (point) open(point.x, point.y); }, 550);
  });
  home.addEventListener('pointermove', event => {
    if (start && event.pointerId === start.id && Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12) cancelPending();
  });
  document.addEventListener('pointerup', cancelPending);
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
