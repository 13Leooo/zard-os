'use strict';
// Quick Ring: keep the home long-press gesture isolated from other screens and controls.
(() => {
  const home = document.querySelector('#home');
  const ring = document.querySelector('#quick-ring');
  const wheel = document.querySelector('#quick-ring-wheel');
  const backdrop = document.querySelector('#quick-ring-backdrop');
  if (!home || !ring || !wheel || !backdrop) return;
  // Inline SVG icons avoid platform-dependent Unicode glyph rendering.
  const items = [
    ['Wi-Fi', '<path d="M2 8.8a15 15 0 0 1 20 0"/><path d="M5.5 12.3a10 10 0 0 1 13 0"/><path d="M9 15.8a5 5 0 0 1 6 0"/><circle cx="12" cy="19" r="1" fill="currentColor" stroke="none"/>'],
    ['Bluetooth', '<path d="M7 7l10 10-5 4V3l5 4L7 17"/>'],
    ['低電力', '<rect x="3" y="7" width="17" height="10" rx="2"/><path d="M22 10v4"/><path d="M12 9l-3 4h3l-1 3 4-5h-3l1-2"/>'],
    ['画面回転', '<rect x="8" y="6" width="9" height="13" rx="2"/><path d="M4 10a8 8 0 0 1 9-7"/><path d="M10 1l3 2-2 3"/><path d="M20 14a8 8 0 0 1-9 7"/><path d="M14 23l-3-2 2-3"/>'],
    ['明るさ', '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>'],
    ['ライト', '<path d="M8 3h8l-1 7-3 3-3-3-1-7Z"/><path d="M10 13v8h4v-8"/><path d="M9 7h6"/>'],
    ['機内モード', '<path d="M22 16v-2l-8-5V3.5a2 2 0 0 0-4 0V9l-8 5v2l8-2.5V19l-2 1.5V22l4-1 4 1v-1.5L14 19v-5.5L22 16Z"/>']
  ];
  // Brightness is per Zard OS window; no WRITE_SETTINGS permission needed.
  const brightnessPopup = document.createElement('div');
  brightnessPopup.id = 'quick-brightness-popup';
  brightnessPopup.hidden = true;
  brightnessPopup.innerHTML = '<div class="quick-brightness-card"><div class="quick-brightness-title">☀ 画面の明るさ</div><input id="quick-brightness-slider" type="range" min="5" max="100" value="50" aria-label="画面の明るさ"><button type="button" id="quick-brightness-close">閉じる</button></div>';
  document.querySelector('#device').append(brightnessPopup);
  const slider = brightnessPopup.querySelector('#quick-brightness-slider');
  slider.addEventListener('input', () => window.ZardAndroid?.setQuickBrightness?.(Number(slider.value)));
  brightnessPopup.querySelector('#quick-brightness-close').addEventListener('click', () => { brightnessPopup.hidden = true; });
  brightnessPopup.addEventListener('click', e => { if (e.target === brightnessPopup) brightnessPopup.hidden = true; });
  for (const [index, [label, paths]] of items.entries()) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'quick-ring-item';
    button.style.setProperty('--angle', (index * 360 / items.length) + 'deg');
    button.setAttribute('aria-label', label);
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', '28');
    svg.setAttribute('height', '28');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.8');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = paths;
    button.append(svg);
    button.addEventListener('click', () => {
      document.querySelector('#quick-ring-label').textContent = label;
      if (label === '明るさ') {
        ring.hidden = true;
        const current = Number(window.ZardAndroid?.getQuickBrightness?.() ?? 50);
        slider.value = String(Math.max(5, Math.min(100, current)));
        brightnessPopup.hidden = false;
      } else if (window.ZardAndroid?.openQuickSetting) {
        window.ZardAndroid.openQuickSetting(label);
      } else {
        document.querySelector('#quick-ring-label').textContent = label + '：Android端末で利用可能';
      }
    });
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
    if (event.button !== 0 || !event.isPrimary || !ring.hidden || start !== null) return;
    // Allow the passive clock and blank home area; never steal interactive controls.
    if (event.target.closest('#edge-dock, #notification-preview, button, a, input, select, textarea, [role="button"]')) return;
    start = {id:event.pointerId, x:event.clientX, y:event.clientY};
    pending = setTimeout(() => { const point = start; pending = null; start = null; if (point) open(point.x, point.y); }, 550);
  });
  home.addEventListener('pointermove', event => {
    if (start && event.pointerId === start.id && Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12) cancelPending();
  });
  // Leaving the home surface cancels the gesture instead of opening a stale ring.
  home.addEventListener('pointerleave', cancelPending);
  document.addEventListener('pointerup', cancelPending);
  document.addEventListener('pointercancel', cancelPending);
  // A long press must never fire after Android backgrounds or interrupts the WebView.
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) close();
  });
  window.addEventListener('blur', cancelPending);
  // Folding or unfolding invalidates coordinates captured in the old viewport.
  window.addEventListener('resize', () => { close(); brightnessPopup.hidden = true; });
  home.addEventListener('contextmenu', event => {
    if (event.target.closest('#edge-dock, #notification-preview, button, a, input, select, textarea, [role="button"]')) return;
    event.preventDefault();
  });
  backdrop.addEventListener('click', close);
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && !ring.hidden) close(); });
  new MutationObserver(() => { if (document.querySelector('#device').dataset.screen !== 'home') close(); })
    .observe(document.querySelector('#device'), {attributes:true, attributeFilter:['data-screen']});
})();
