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

/* Smart Settings Phase 1: shortcuts reuse existing native actions or scroll to existing controls. */
document.querySelectorAll('[data-smart-target]').forEach(button => {
  button.addEventListener('click', () => {
    const target = button.dataset.smartTarget;
    if (target === 'wifi' || target === 'bluetooth') {
      if (window.ZardAndroid?.openQuickSetting) {
        ZardAndroid.openQuickSetting(target === 'wifi' ? 'Wi-Fi' : 'Bluetooth');
      }
      return;
    }
    const section = document.getElementById('smart-setting-' + target);
    section?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });
});
