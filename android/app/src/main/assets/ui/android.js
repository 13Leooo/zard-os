'use strict';

function applyAndroidState(state) {
  document.querySelector('#settings-volume').textContent = `${state.volume}%`;
  document.querySelector('#battery').textContent = `電池 ${state.battery === null ? '--' : state.battery}%`;
  const lockButton = document.querySelector('#lock-button');
  lockButton.setAttribute('aria-label', state.lockEnabled ? '端末をロック' : '端末ロックは利用不可（未許可）');
  document.querySelector('#lock-status').textContent = state.lockEnabled ? '利用可能（許可済み）' : '利用不可（未許可）';
  document.querySelector('#grant-lock').hidden = state.lockEnabled;
  const feedback = document.querySelector('#volume-feedback');
  feedback.textContent = state.volumeFixed ? 'この端末の音量は固定されています' : `メディア音量 ${state.volume}%`;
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

function renderApps() {
  const list = document.querySelector('#app-list');
  list.replaceChildren();
  if (!window.ZardAndroid) {
    document.querySelector('#apps-status').textContent = 'Androidアプリ内でのみ利用できます';
    return;
  }
  const apps = JSON.parse(ZardAndroid.getApps());
  document.querySelector('#apps-status').textContent = apps.length ? `${apps.length}個の起動可能なアプリ` : '起動可能なアプリがありません';
  for (const app of apps) {
    const button = document.createElement('button');
    // Labels originate in installed apps: textContent prevents HTML/script injection.
    button.textContent = app.label;
    button.addEventListener('click', () => ZardAndroid.launchApp(app.component));
    list.append(button);
  }
  return apps;
}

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
    const feedback = document.querySelector('#volume-feedback');
    feedback.hidden = false;
    clearTimeout(feedbackTimer);
    feedbackTimer = setTimeout(() => { feedback.hidden = true; }, 1600);
  });
}
refreshAppVersion();
refreshAndroidState();
