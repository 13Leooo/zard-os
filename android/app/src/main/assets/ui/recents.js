'use strict';

function renderRecents() {
  const list = document.getElementById('recents-list');
  const status = document.getElementById('recents-status');
  const clear = document.getElementById('recents-clear');
  list.replaceChildren();
  if (!window.ZardAndroid?.getRecents) {
    status.textContent = 'Androidアプリ内でのみ利用できます';
    clear.hidden = true;
    return;
  }
  let entries;
  try { entries = JSON.parse(ZardAndroid.getRecents()); }
  catch { status.textContent = '履歴を読み込めませんでした'; clear.hidden = true; return; }
  if (!Array.isArray(entries)) { status.textContent = '履歴を読み込めませんでした'; return; }
  clear.hidden = entries.length === 0;
  status.textContent = entries.length ? `${entries.length}件の起動履歴` : 'まだ起動履歴がありません';
  let iconByComponent = new Map();
  try {
    const apps = JSON.parse(ZardAndroid.getApps());
    iconByComponent = new Map(apps.map(app => [app.component, app.icon]));
  } catch { /* Labels remain available without icons. */ }
  for (const entry of entries) {
    const row = document.createElement('div');
    row.className = 'recent-row';
    const launch = document.createElement('button');
    launch.type = 'button';
    launch.className = 'recent-launch';
    const iconData = iconByComponent.get(entry.component);
    if (typeof iconData === 'string' && iconData.startsWith('data:image/png;base64,')) {
      const icon = document.createElement('img');
      icon.className = 'recent-icon';
      icon.alt = '';
      icon.src = iconData;
      launch.append(icon);
    }
    const label = document.createElement('span');
    label.textContent = entry.label;
    launch.append(label);
    launch.addEventListener('click', () => ZardAndroid.launchApp(entry.component));
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'recent-remove';
    remove.textContent = '×';
    remove.setAttribute('aria-label', `${entry.label}を履歴から削除`);
    remove.addEventListener('click', () => {
      if (ZardAndroid.removeRecent(entry.component)) renderRecents();
      else status.textContent = '履歴を保存できませんでした';
    });
    row.append(launch, remove);
    list.append(row);
  }
}

document.getElementById('recents-back').addEventListener('click', () => showScreen('home'));
document.getElementById('recents-clear').addEventListener('click', () => {
  if (window.ZardAndroid?.clearRecents?.()) renderRecents();
  else document.getElementById('recents-status').textContent = '履歴を保存できませんでした';
});

// Horizontal gesture only on home/Recents, excluding buttons and protected controls.
// Scroll in the Recents list remains vertical and never changes screens.
let recentSwipe = null;
document.addEventListener('pointerdown', event => {
  if (!event.isPrimary || event.button !== 0) return;
  const screen = device.dataset.screen;
  if (screen !== 'home' && screen !== 'recents') return;
  if (!document.getElementById('quick-ring')?.hidden ||
      !document.getElementById('side-controls')?.hidden ||
      document.getElementById('power-menu')?.open) return;
  if (event.target.closest('button, input, #edge-dock, #quick-ring, #side-toggle, #side-controls, #notification-preview')) return;
  const rect = device.getBoundingClientRect();
  // Reserve edge system-gesture zones and avoid the native back gesture.
  if (event.clientX - rect.left < 28 || rect.right - event.clientX < 28) return;
  recentSwipe = { id: event.pointerId, x: event.clientX, y: event.clientY, screen };
});
document.addEventListener('pointerup', event => {
  if (!recentSwipe || event.pointerId !== recentSwipe.id) return;
  const { x, y, screen } = recentSwipe;
  recentSwipe = null;
  const dx = event.clientX - x;
  const dy = event.clientY - y;
  if (Math.abs(dx) < 85 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
  if (device.dataset.screen !== screen ||
      !document.getElementById('quick-ring')?.hidden ||
      !document.getElementById('side-controls')?.hidden ||
      document.getElementById('power-menu')?.open) return;
  if (screen === 'home' && dx < 0) { renderRecents(); showScreen('recents'); }
  if (screen === 'recents' && dx > 0) showScreen('home');
});
document.addEventListener('pointercancel', () => { recentSwipe = null; });
window.addEventListener('resize', () => { recentSwipe = null; });
window.addEventListener('blur', () => { recentSwipe = null; });
