'use strict';

let dockApps = [];
let dockOrder = [];
const dockStatus = document.querySelector('#dock-status');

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
  try {
    if (!window.ZardAndroid?.getDock) {
      dockStatus.textContent = 'Androidアプリ内でのみ利用できます';
      return;
    }
    dockApps = apps || JSON.parse(ZardAndroid.getApps());
    const saved = JSON.parse(ZardAndroid.getDock());
    if (!Array.isArray(saved)) throw new Error('invalid dock');
    // Uninstalled activities disappear; remaining entries retain their order.
    dockOrder = [...new Set(saved)].filter(id => dockApps.some(app => app.component === id));
    renderDock();
    dockStatus.textContent = dockApps.length ? (dockOrder.length ? '' : 'アプリを追加してください') : '起動可能なアプリがありません';
  } catch {
    dockStatus.textContent = 'Dockを読み込めませんでした。ホームに戻って再試行してください。';
  }
}

document.querySelector('#edit-dock').addEventListener('click', () => {
  refreshDock(); showScreen('dock-editor');
});
document.querySelector('#dock-back').addEventListener('click', () => showScreen('home'));
