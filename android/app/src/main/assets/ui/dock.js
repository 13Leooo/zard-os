'use strict';

let dockApps = [];
let dockOrder = [];
const dockStatus = document.querySelector('#dock-status');
const dockReset = document.querySelector('#dock-reset');
const dockResetConfirm = document.querySelector('#dock-reset-confirm');
let corruptDockValue = null;
let pendingDockReset = null;

function parseDockValue(raw) {
  const saved = JSON.parse(raw);
  if (!Array.isArray(saved) || saved.some(id => typeof id !== 'string')) {
    throw new Error('invalid dock');
  }
  return saved;
}

function closeDockReset() {
  pendingDockReset = null;
  dockResetConfirm.hidden = true;
  dockReset.hidden = corruptDockValue === null;
}

function dockButton(label, action) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.addEventListener('click', action);
  return button;
}

function dockIcon(app) {
  const icon = document.createElement('img');
  icon.alt = '';
  // Only native PNG data is accepted, never an app-supplied URL.
  if (typeof app.icon === 'string' && app.icon.startsWith('data:image/png;base64,')) {
    icon.src = app.icon;
  } else {
    icon.hidden = true;
  }
  return icon;
}

function saveDockOrder(next, focusLabel) {
  try {
    if (!ZardAndroid.saveDock(JSON.stringify(next))) throw new Error('save');
    dockOrder = next;
    renderDock();
    dockStatus.textContent = '保存しました';
    if (focusLabel) {
      const target = [...document.querySelectorAll('#dock-editor button')]
        .find(button => !button.disabled && button.getAttribute('aria-label') === focusLabel);
      (target || document.querySelector('#dock-back')).focus({preventScroll: true});
    }
  } catch {
    dockStatus.textContent = '保存できませんでした。もう一度お試しください。';
  }
}

function renderDock() {
  const icons = document.querySelector('#dock-icons');
  const selected = document.querySelector('#dock-selected');
  const available = document.querySelector('#dock-available');
  icons.replaceChildren(); selected.replaceChildren(); available.replaceChildren();
  dockOrder.forEach((component, index) => {
    const app = dockApps.find(item => item.component === component);
    const launch = dockButton('', () => ZardAndroid.launchApp(component));
    launch.setAttribute('aria-label', app.label);
    launch.title = app.label;
    enableDockEditing(launch);
    launch.append(dockIcon(app));
    // Accessible visible fallback if a native icon could not be loaded.
    const fallback = document.createElement('span');
    fallback.textContent = app.label.slice(0, 1);
    fallback.hidden = !!launch.querySelector('img').getAttribute('src');
    launch.append(fallback);
    icons.append(launch);
    const row = document.createElement('li');
    const label = document.createElement('span'); label.textContent = app.label;
    row.append(dockIcon(app), label);
    for (const [text, delta] of [['↑', -1], ['↓', 1]]) {
      const name = `${app.label}を${delta < 0 ? '上' : '下'}へ`;
      const move = dockButton(text, () => {
        const next = [...dockOrder];
        [next[index], next[index + delta]] = [next[index + delta], next[index]];
        saveDockOrder(next, name);
      });
      move.setAttribute('aria-label', name);
      move.disabled = index + delta < 0 || index + delta >= dockOrder.length;
      row.append(move);
    }
    const remove = dockButton('削除', () => saveDockOrder(dockOrder.filter(id => id !== component), `${app.label}を追加`));
    remove.setAttribute('aria-label', `${app.label}を削除`);
    row.append(remove); selected.append(row);
  });
  for (const app of dockApps.filter(item => !dockOrder.includes(item.component))) {
    const add = dockButton('', () => saveDockOrder([...dockOrder, app.component], `${app.label}を削除`));
    add.setAttribute('aria-label', `${app.label}を追加`);
    const label = document.createElement('span'); label.textContent = app.label;
    add.append(dockIcon(app), label); available.append(add);
  }
}

function refreshDock(apps) {
  corruptDockValue = null;
  closeDockReset();
  try {
    if (!window.ZardAndroid?.getDock) {
      dockStatus.textContent = 'Androidアプリ内でのみ利用できます';
      return false;
    }
    dockApps = apps || JSON.parse(ZardAndroid.getApps());
    const raw = ZardAndroid.getDock();
    if (typeof raw !== 'string') throw new Error('dock read failed');
    let saved;
    try {
      saved = parseDockValue(raw);
    } catch {
      corruptDockValue = raw;
      // Do not expose stale edit controls that could overwrite unreadable data.
      for (const id of ['dock-icons', 'dock-selected', 'dock-available']) {
        document.getElementById(id).replaceChildren();
      }
      dockReset.hidden = false;
      dockStatus.textContent = 'Dockを読み込めませんでした。お気に入りを初期化して復旧できます。';
      return false;
    }
    // Uninstalled activities disappear; remaining entries retain their order.
    dockOrder = [...new Set(saved)].filter(id => dockApps.some(app => app.component === id));
    renderDock();
    dockStatus.textContent = dockApps.length ? (dockOrder.length ? '' : 'アプリを追加してください') : '起動可能なアプリがありません';
    return true;
  } catch {
    dockStatus.textContent = 'Dockを読み込めませんでした。ホームに戻って再試行してください。';
    return false;
  }
}

dockReset.addEventListener('click', () => {
  if (corruptDockValue === null) return;
  pendingDockReset = corruptDockValue;
  dockReset.hidden = true;
  dockResetConfirm.hidden = false;
  document.querySelector('#dock-reset-cancel').focus();
});
document.querySelector('#dock-reset-cancel').addEventListener('click', () => {
  closeDockReset();
  dockReset.focus();
});
document.querySelector('#dock-reset-approve').addEventListener('click', () => {
  const expected = pendingDockReset;
  closeDockReset();
  if (expected === null) return;
  try {
    // Re-read immediately before writing; consent applies only to the detected value.
    if (ZardAndroid.getDock() !== expected) {
      refreshDock();
      dockStatus.textContent = '保存データが変更されたため、初期化せず再読み込みしました。';
      return;
    }
    if (!ZardAndroid.saveDock('[]')) throw new Error('save failed');
    if (refreshDock()) {
      dockStatus.textContent = 'お気に入りを初期化しました。アプリを追加できます。';
      document.querySelector('#dock-available button, #dock-back').focus();
    }
  } catch {
    dockStatus.textContent = 'お気に入りを初期化できませんでした。もう一度お試しください。';
  }
});

function openDockEditor() {
  refreshDock(); showScreen('dock-editor');
}

function enableDockEditing(button) {
  let timer;
  let start;
  let held = false;
  let suppressClick = false;
  const cancel = () => { clearTimeout(timer); start = null; held = false; };
  button.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    cancel();
    suppressClick = false;
    start = { x: event.clientX, y: event.clientY };
    timer = setTimeout(() => { held = true; }, 550);
  });
  const cancelGesture = () => { if (start) suppressClick = true; cancel(); };
  button.addEventListener('pointermove', event => {
    if (start && Math.hypot(event.clientX - start.x, event.clientY - start.y) > 10) cancelGesture();
  });
  button.addEventListener('pointerleave', cancelGesture);
  button.addEventListener('pointercancel', cancelGesture);
  button.addEventListener('pointerup', () => {
    const edit = held;
    cancel();
    if (edit) {
      suppressClick = true;
      // Finish the gesture before making its target inert. Never launch on release.
      requestAnimationFrame(openDockEditor);
    }
  });
  button.addEventListener('click', event => {
    if (suppressClick) {
      event.preventDefault(); event.stopImmediatePropagation();
      suppressClick = false;
    }
  }, true);
  button.addEventListener('contextmenu', event => event.preventDefault());
  button.addEventListener('keydown', event => {
    if (event.key === 'F2' || (event.shiftKey && event.key === 'F10')) {
      event.preventDefault(); openDockEditor();
    }
  });
}

enableDockEditing(document.querySelector('#open-apps'));
document.querySelector('#dock-back').addEventListener('click', () => showScreen('home'));
