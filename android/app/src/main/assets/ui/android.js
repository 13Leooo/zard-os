'use strict';

function applyAndroidState(state) {
  document.querySelector('#settings-volume').textContent = `${state.volume}%`;
  document.querySelector('#battery').textContent = `電池 ${state.battery === null ? '--' : state.battery}%`;
  const lockButton = document.querySelector('#lock-button');
  lockButton.setAttribute('aria-label', state.lockEnabled ? '端末をロック' : '端末ロックは利用不可（未許可）');
  document.querySelector('#lock-status').textContent = state.lockEnabled ? '利用可能（許可済み）' : '利用不可（未許可）';
  document.querySelector('#grant-lock').hidden = state.lockEnabled;
  renderVolumeFeedback(state.volume, state.volumeFixed);
}

function refreshAppVersion() {
  let label = '取得できません';
  try {
    const version = window.ZardAndroid?.getAppVersion?.();
    if (typeof version === 'string' && version.trim()) label = `v${version.trim()}`;
  } catch {
    // Version lookup is optional; keep the rest of the settings functional.
  }
  document.querySelector('#app-version').textContent = label;
}

let installedApps = [];

function filterApps() {
  const list = document.querySelector('#app-list');
  const query = document.querySelector('#apps-search').value.trim().toLocaleLowerCase();
  list.replaceChildren();
  // Lightweight search aliases; app display names and launch targets stay unchanged.
  const aliases = {
    'amazon ショッピング': ['アマゾン', 'あまぞん'],
    'amazon shopping': ['アマゾン', 'あまぞん'],
    'instagram': ['インスタ', 'いんすた', 'インスタグラム'],
    'facebook': ['フェイスブック'],
    'youtube': ['ユーチューブ', 'ようつべ'],
    'google chrome': ['クローム'],
    'chrome': ['クローム'],
    'gmail': ['ジーメール'],
    'apple music': ['アップルミュージック'],
    'chatgpt': ['チャットジーピーティー', 'チャットgpt'],
    'google maps': ['グーグルマップ', 'マップ'],
  };
  const matches = installedApps.filter(app => {
    const name = app.label.normalize('NFKC').toLocaleLowerCase();
    const search = query.normalize('NFKC');
    if (name.includes(search)) return true;
    return (aliases[name] || []).some(alias => alias.includes(search));
  });
  document.querySelector('#apps-status').textContent = query
    ? (matches.length ? `${matches.length}件の検索結果` : '一致するアプリがありません')
    : (installedApps.length ? `${installedApps.length}個の起動可能なアプリ` : '起動可能なアプリがありません');
  for (const app of matches) {
    const button = document.createElement('button');
    if (typeof app.icon === 'string' && app.icon.startsWith('data:image/png;base64,')) {
      const icon = document.createElement('img');
      icon.src = app.icon;
      icon.alt = '';
      icon.loading = 'lazy';
      button.append(icon);
    }
    const label = document.createElement('span');
    label.textContent = app.label;
    button.append(label);
    button.setAttribute('aria-label', app.label);
    button.addEventListener('click', () => ZardAndroid.launchApp(app.component));
    list.append(button);
  }
}

function renderApps() {
  if (!window.ZardAndroid) {
    document.querySelector('#apps-status').textContent = 'Androidアプリ内でのみ利用できます';
    return [];
  }
  installedApps = JSON.parse(ZardAndroid.getApps());
  filterApps();
  return installedApps;
}

document.querySelector('#apps-search').addEventListener('input', filterApps);

window.refreshAndroidVolume = () => {
  if (window.ZardAndroid) applyAndroidState(JSON.parse(ZardAndroid.getState()));
};
document.querySelector('#open-settings').addEventListener('click', () => refreshAndroidVolume());

window.refreshAndroidState = () => {
  refreshAndroidVolume();
  refreshDock(renderApps());
};
document.querySelector('#open-apps').addEventListener('click', () => {
  renderApps();
  showScreen('apps');
});
document.querySelector('#apps-back').addEventListener('click', () => showScreen('home'));
document.querySelector('#grant-lock').addEventListener('click', () => {
  if (window.ZardAndroid) ZardAndroid.requestLockPermission();
});
for (const id of ['power-off', 'power-restart']) {
  document.getElementById(id).addEventListener('click', () => {
    document.querySelector('#power-status').textContent = 'UIのみ：実際の電源OFF・再起動は行いません';
  });
}
document.querySelector('#power-button').addEventListener('click', () => {
  document.querySelector('#power-status').textContent = '';
});
for (const id of ['volume-up', 'volume-down']) {
  document.getElementById(id).addEventListener('click', () => {
    showVolumeFeedback();
  });
}
refreshAppVersion();
refreshAndroidState();

/* Smart Settings favorites. Keep settings UI and Android actions independent. */
(() => {
  const catalog = [
    ['wifi', 'Wi-Fi'], ['bluetooth', 'Bluetooth'], ['sound', 'サウンド'],
    ['display', 'ディスプレイ'], ['flow', 'Zard Flow'],
    ['battery', 'バッテリー'], ['lock', '端末ロック'], ['info', 'システム情報']
  ];
  const defaults = ['wifi', 'bluetooth', 'sound', 'display', 'flow', 'battery'];
  const key = 'zard.smartSettings.favorites.v1';
  const shortcuts = document.getElementById('smart-settings-shortcuts');
  const editor = document.getElementById('smart-settings-editor');
  const choices = document.getElementById('smart-settings-choices');
  const editButton = document.getElementById('smart-settings-edit');
  const status = document.getElementById('smart-settings-status');
  let favorites = defaults.slice();
  try {
    const stored = JSON.parse(window.ZardAndroid?.getUiPreference?.("favorites") || localStorage.getItem(key));
    if (Array.isArray(stored) && stored.every(id => typeof id === 'string')) {
      favorites = [...new Set(stored.filter(id => catalog.some(item => item[0] === id)))];
    }
  } catch { /* Missing or corrupt saved data falls back to defaults. */ }
  function persist(next) {
    try {
      const value = JSON.stringify(next);
      if (window.ZardAndroid?.saveUiPreference) {
        if (!window.ZardAndroid.saveUiPreference("favorites", value)) throw new Error("native save failed");
      } else localStorage.setItem(key, value);
      favorites = next;
      status.textContent = '';
      render();
    } catch {
      status.textContent = '設定を保存できませんでした。空き容量やアプリの保存設定を確認してください。';
    }
  }
  function activate(id) {
    if (id === 'battery') {
      if (window.ZardAndroid?.openQuickSetting) window.ZardAndroid.openQuickSetting('バッテリー');
      else status.textContent = 'Androidアプリでのみ利用できます';
      return;
    }
    if (id === 'wifi' || id === 'bluetooth') {
      if (window.ZardAndroid?.openQuickSetting) {
        window.ZardAndroid.openQuickSetting(id === 'wifi' ? 'Wi-Fi' : 'Bluetooth');
      } else {
        status.textContent = 'Androidアプリでのみ利用できます';
      }
      return;
    }
    if (window.openZardSetting) window.openZardSetting(id);
    else document.getElementById('smart-setting-' + id)?.scrollIntoView({behavior:'smooth'});
  }
  function makeButton(label, action, ariaLabel = label) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.setAttribute('aria-label', ariaLabel);
    button.addEventListener('click', action);
    return button;
  }
  function render() {
    shortcuts.replaceChildren();
    choices.replaceChildren();
    if (!favorites.length) {
      const empty = document.createElement('p');
      empty.className = 'smart-settings-note';
      empty.textContent = '項目がありません。「編集」から追加できます。';
      shortcuts.append(empty);
    }
    for (const [index, id] of favorites.entries()) {
      const label = catalog.find(item => item[0] === id)?.[1];
      if (!label) continue;
      const tile = document.createElement('div');
      tile.className = 'smart-settings-tile';
      tile.dataset.favoriteId = id;
      tile.draggable = !editor.hidden;
      tile.addEventListener('dragstart', event => { if (editor.hidden) {event.preventDefault();return;} event.dataTransfer.setData('text/plain', id); event.dataTransfer.effectAllowed = 'move'; });
      tile.addEventListener('dragover', event => { if (!editor.hidden) event.preventDefault(); });
      tile.addEventListener('drop', event => {
        event.preventDefault();
        const source = event.dataTransfer.getData('text/plain');
        if (!favorites.includes(source) || source === id) return;
        const next = favorites.filter(x => x !== source);
        next.splice(next.indexOf(id), 0, source);
        persist(next);
      });
      const mainButton = makeButton(label, () => { if (editor.hidden) activate(id); });
      tile.append(mainButton);
      if (!editor.hidden) {
        let hold = null;
        let dragging = false;
        mainButton.addEventListener('pointerdown', event => {
          if (!event.isPrimary) return;
          const origin = {x:event.clientX,y:event.clientY};
          hold = {origin, timer:setTimeout(() => { dragging = true; tile.classList.add('favorite-dragging'); }, 350)};
        });
        mainButton.addEventListener('pointermove', event => {
          if (hold && !dragging && Math.hypot(event.clientX-hold.origin.x,event.clientY-hold.origin.y)>12) { clearTimeout(hold.timer); hold=null; }
          if (dragging) event.preventDefault();
        });
        mainButton.addEventListener('pointerup', event => {
          if (hold) clearTimeout(hold.timer);
          if (dragging) {
            const target = document.elementFromPoint(event.clientX,event.clientY)?.closest('.smart-settings-tile');
            const destination = target?.dataset.favoriteId;
            if (destination && destination !== id && favorites.includes(destination)) {
              const next = favorites.filter(x => x !== id);
              next.splice(next.indexOf(destination),0,id);
              persist(next);
            }
          }
          dragging=false; hold=null; tile.classList.remove('favorite-dragging');
        });
        mainButton.addEventListener('pointercancel', () => { if (hold) clearTimeout(hold.timer); hold=null; dragging=false; tile.classList.remove('favorite-dragging'); });
      }
      if (!editor.hidden) {
        const controls = document.createElement('div');
        controls.className = 'smart-settings-tile-controls';
        const up = makeButton('↑', () => move(index, -1), label + 'を前へ');
        const down = makeButton('↓', () => move(index, 1), label + 'を後ろへ');
        const remove = makeButton('×', () => persist(favorites.filter(x => x !== id)), label + 'を削除');
        up.disabled = index === 0;
        down.disabled = index === favorites.length - 1;
        controls.append(up, down, remove);
        tile.append(controls);
      }
      shortcuts.append(tile);
    }
    for (const [id, label] of catalog) {
      if (favorites.includes(id)) continue;
      choices.append(makeButton('＋ ' + label, () => persist([...favorites, id]), label + 'を追加'));
    }
    if (!choices.childElementCount) {
      const all = document.createElement('p');
      all.className = 'smart-settings-note';
      all.textContent = '追加できる項目はすべて登録済みです';
      choices.append(all);
    }
  }
  function move(index, offset) {
    const nextIndex = index + offset;
    if (nextIndex < 0 || nextIndex >= favorites.length) return;
    const next = favorites.slice();
    [next[index], next[nextIndex]] = [next[nextIndex], next[index]];
    persist(next);
  }
  editButton.addEventListener('click', () => {
    editor.hidden = !editor.hidden;
    editButton.textContent = editor.hidden ? '編集' : '完了';
    editButton.setAttribute('aria-expanded', String(!editor.hidden));
    render();
  });
  render();
})();

/* Brightness control shares the existing native window-brightness API with Quick Ring. */
(() => {
  const slider = document.getElementById('settings-brightness');
  const value = document.getElementById('settings-brightness-value');
  const clamp = number => Math.max(5, Math.min(100, Math.round(number)));
  function refresh() {
    if (!window.ZardAndroid?.getQuickBrightness) {
      slider.disabled = true;
      value.textContent = 'Androidで利用可能';
      return;
    }
    try {
      const current = Number(window.ZardAndroid.getQuickBrightness());
      if (!Number.isFinite(current)) throw new Error('Invalid brightness');
      slider.disabled = false;
      slider.value = String(clamp(current));
      value.textContent = slider.value + '%';
    } catch {
      slider.disabled = true;
      value.textContent = '取得できません';
    }
  }
  slider.addEventListener('input', () => {
    const next = clamp(Number(slider.value));
    value.textContent = next + '%';
    try { window.ZardAndroid?.setQuickBrightness?.(next); }
    catch { value.textContent = '変更できません'; }
  });
  document.getElementById('open-settings').addEventListener('click', refresh);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && document.querySelector('#device').dataset.screen === 'settings') refresh(); });
  refresh();
})();

/* Settings volume controls reuse the existing native media-volume path. */
for (const [id, delta] of [['settings-volume-down', -10], ['settings-volume-up', 10]]) {
  document.getElementById(id).addEventListener('click', () => changeVolume(delta));
}

/* Zard Flow 2.0 preferences: no animation rendering loop, no change to artwork. */
(() => {
  const enabled = document.getElementById('flow-enabled');
  const level = document.getElementById('flow-motion-level');
  const note = document.getElementById('flow-motion-note');
  const device = document.getElementById('device');
  const key = 'zard.flow.motion.v2';
  const allowed = ['subtle', 'normal', 'dynamic'];
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let settings = { enabled: true, level: 'dynamic' };
  try {
    const stored = JSON.parse(window.ZardAndroid?.getUiPreference?.("flow") || localStorage.getItem(key));
    if (stored && typeof stored.enabled === 'boolean' && allowed.includes(stored.level)) {
      settings = { enabled: stored.enabled, level: stored.level };
    }
  } catch { /* Keep safe defaults if storage is unavailable or corrupt. */ }
  function apply() {
    enabled.checked = settings.enabled;
    level.value = settings.level;
    level.disabled = !settings.enabled || reduced.matches;
    device.dataset.flowEnabled = String(settings.enabled);
    device.dataset.flowMotion = settings.level;
    device.dataset.flowPaused = String(document.hidden);
    note.textContent = reduced.matches
      ? '端末の「動きを減らす」が有効なため、アニメーションを停止しています'
      : 'Zard OSの壁紙だけに適用されます';
  }
  function save() {
    settings = { enabled: enabled.checked, level: level.value };
    try {
      const value = JSON.stringify(settings);
      if (window.ZardAndroid?.saveUiPreference) {
        if (!window.ZardAndroid.saveUiPreference("flow", value)) throw new Error("native save failed");
      } else localStorage.setItem(key, value);
    }
    catch {
      apply();
      note.textContent = '設定を保存できませんでした';
      return;
    }
    apply();
  }
  enabled.addEventListener('change', save);
  level.addEventListener('change', save);
  document.addEventListener('visibilitychange', apply);
  if (reduced.addEventListener) reduced.addEventListener('change', apply);
  else if (reduced.addListener) reduced.addListener(apply);
  apply();
})();

/* Hierarchical settings navigation: reuse the existing controls without duplicating state. */
(() => {
  const settingsScreen = document.getElementById('settings');
  const heading = settingsScreen.querySelector('.settings-heading');
  const overview = document.createElement('div');
  overview.id = 'settings-overview';
  const details = document.createElement('div');
  details.id = 'settings-detail';
  details.hidden = true;
  const back = document.createElement('button');
  back.type = 'button';
  back.id = 'settings-detail-back';
  back.textContent = '‹';
  back.setAttribute('aria-label', '設定一覧に戻る');
  const title = document.createElement('h2');
  title.id = 'settings-detail-title';
  const detailHeading = document.createElement('div');
  detailHeading.className = 'settings-heading';
  detailHeading.append(back, title);
  const detailBody = document.createElement('div');
  detailBody.id = 'settings-detail-body';
  details.append(detailHeading, detailBody);
  // Move existing rows to their category only while the detail is open.
  const groups = [
    ['接続', 'wifi', 'bluetooth'],
    ['ディスプレイ', 'display'],
    ['サウンド', 'sound'],
    ['Zard Flow', 'flow'],
    ['セキュリティ', 'lock'],
    ['端末情報', 'info']
  ];
  const rowParent = new Map();
  for (const group of groups) for (const id of group.slice(1)) {
    const row = document.getElementById('smart-setting-' + id);
    rowParent.set(id, {row, parent:row.parentNode, next:row.nextSibling});
  }
  const firstContent = heading.nextElementSibling;
  while (heading.nextElementSibling) overview.append(heading.nextElementSibling);
  settingsScreen.append(overview, details);
  const categoryList = document.createElement('nav');
  categoryList.id = 'settings-category-list';
  categoryList.setAttribute('aria-label', '設定カテゴリ');
  overview.append(categoryList);
  // Old section headings and empty lists are hidden on the overview; rows
  // are restored to their original lists when navigating back.
  overview.querySelectorAll('.smart-category-heading, .settings-list, .mock-note').forEach(el => { el.hidden = true; });
  function closeDetail() {
    if (details.hidden) return;
    for (const {row, parent, next} of rowParent.values()) {
      parent.insertBefore(row, next && next.parentNode === parent ? next : null);
    }
    details.hidden = true;
    overview.hidden = false;
    heading.hidden = false;
    settingsScreen.scrollTop = 0;
  }
  function openDetail(group) {
    closeDetail();
    overview.hidden = true;
    heading.hidden = true;
    title.textContent = group[0];
    const list = document.createElement('dl');
    list.className = 'settings-list';
    for (const id of group.slice(1)) list.append(rowParent.get(id).row);
    detailBody.replaceChildren(list);
    details.hidden = false;
    settingsScreen.scrollTop = 0;
    back.focus({preventScroll:true});
  }
  for (const group of groups) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'settings-category-button';
    button.textContent = group[0];
    const chevron = document.createElement('span');
    chevron.textContent = '›';
    chevron.setAttribute('aria-hidden', 'true');
    button.append(chevron);
    button.addEventListener('click', () => openDetail(group));
    categoryList.append(button);
  }
  back.addEventListener('click', closeDetail);
  document.getElementById('back').addEventListener('click', closeDetail);
  window.openZardSetting = id => {
    const group = groups.find(item => item.slice(1).includes(id));
    if (group) openDetail(group);
  };
  new MutationObserver(() => {
    if (document.getElementById('device').dataset.screen !== 'settings') closeDetail();
  }).observe(document.getElementById('device'), {attributes:true,attributeFilter:['data-screen']});
})();
