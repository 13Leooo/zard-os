'use strict';

const device = document.querySelector('#device');
const screens = [...document.querySelectorAll('.screen')];
const powerMenu = document.querySelector('#power-menu');
let volume = 50;
let feedbackTimer;
let swipe = null;

function showScreen(name) {
  if (!screens.some(screen => screen.id === name)) return;
  device.dataset.screen = name;
  for (const screen of screens) {
    const active = screen.id === name;
    screen.inert = !active;
    screen.classList.toggle('active', active);
  }
  window.ZardAndroid?.onScreenChanged?.(name);
  const focusTarget = { lock: '#unlock', home: '#open-apps', settings: '#back', apps: '#apps-back', 'dock-editor': '#dock-back', notifications: '#notifications-back', recents: '#recents-back' };
  requestAnimationFrame(() => {
    if (device.dataset.screen === name) {
      document.querySelector(focusTarget[name]).focus({ preventScroll: true });
    }
  });
}

function restoreScreen(name) {
  // Native validates the Bundle too; never hide every screen on invalid input.
  const target = ['home', 'apps', 'settings', 'lock', 'notifications', 'recents'].includes(name) ? name : 'lock';
  device.classList.add('restoring-screen');
  showScreen(target);
  // Commit the selected layout before re-enabling normal navigation transitions.
  void device.offsetHeight;
  device.classList.remove('restoring-screen');
}

function updateClock() {
  const now = new Date();
  const time = now.toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' });
  for (const id of ['status-time', 'lock-time', 'home-time']) {
    const element = document.getElementById(id);
    element.textContent = time;
    element.dateTime = now.toISOString();
  }
  document.querySelector('#date').textContent = now.toLocaleDateString('ja-JP', {
    month: 'long', day: 'numeric', weekday: 'long'
  });
}
updateClock();
setInterval(updateClock, 1000);

const lock = document.querySelector('#lock');
lock.addEventListener('pointerdown', event => {
  if (!event.isPrimary || event.button !== 0) return;
  swipe = { id: event.pointerId, x: event.clientX, y: event.clientY };
});
document.addEventListener('pointerup', event => {
  if (!swipe || swipe.id !== event.pointerId) return;
  const upward = swipe.y - event.clientY;
  const horizontal = Math.abs(swipe.x - event.clientX);
  swipe = null;
  // Finish the pointer/touch sequence before making its target inert.
  if (upward > 100 && upward > horizontal) {
    requestAnimationFrame(unlockZardScreen);
  }
});
lock.addEventListener('pointercancel', () => { swipe = null; });
// Keyboard and tap alternative to the swipe gesture.
function unlockZardScreen() {
  if (window.ZardAndroid?.requestSafeUnlock) {
    window.ZardAndroid.requestSafeUnlock();
  } else {
    showScreen('home');
  }
}
document.querySelector('#unlock').addEventListener('click', unlockZardScreen);
document.querySelector('#open-settings').addEventListener('click', () => showScreen('settings'));
document.querySelector('#back').addEventListener('click', () => showScreen('home'));
const sideToggle = document.querySelector('#side-toggle');
const sideControls = document.querySelector('#side-controls');
function setSideOpen(open) {
  sideControls.hidden = !open;
  sideToggle.setAttribute('aria-expanded', String(open));
  sideToggle.setAttribute('aria-label', open ? 'サイドボタンを収納' : 'サイドボタンを展開');
}
sideToggle.addEventListener('click', () => setSideOpen(sideControls.hidden));
document.querySelector('#lock-button').addEventListener('click', () => {
  if (window.ZardAndroid) {
    ZardAndroid.lockDevice();
  } else {
    document.querySelector('#lock-status').textContent = '利用不可（Androidアプリ内でのみ利用可能）';
  }
  setSideOpen(false);
});

async function setupBattery() {
  const label = document.querySelector('#battery');
  const unavailable = () => { label.textContent = '電池 --%'; };
  unavailable();
  if (window.ZardAndroid || typeof navigator.getBattery !== 'function') return;
  try {
    const battery = await navigator.getBattery();
    const update = () => {
      const level = battery.level;
      if (typeof level !== 'number' || !Number.isFinite(level) || level < 0 || level > 1) {
        unavailable();
        return;
      }
      label.textContent = `電池 ${Math.round(level * 100)}%`;
    };
    update();
    battery.addEventListener('levelchange', update);
  } catch {
    unavailable();
  }
}
setupBattery();

function renderVolumeFeedback(level, fixed = false, mock = false) {
  const value = Math.max(0, Math.min(100, Number(level) || 0));
  document.querySelector('#volume-level').value = value;
  document.querySelector('#volume-percent').textContent = `${value}%`;
  const note = document.querySelector('#volume-note');
  note.textContent = fixed ? 'この端末の音量は固定されています' : (mock ? 'モック' : '');
  note.hidden = !note.textContent;
}

function showVolumeFeedback() {
  const feedback = document.querySelector('#volume-feedback');
  feedback.hidden = false;
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => { feedback.hidden = true; }, 2000);
}

function changeVolume(delta) {
  if (window.ZardAndroid) {
    applyAndroidState(JSON.parse(ZardAndroid.changeMediaVolume(Math.sign(delta))));
    return;
  }
  volume = Math.max(0, Math.min(100, volume + delta));
  document.querySelector('#settings-volume').textContent = `${volume}%`;
  renderVolumeFeedback(volume, false, true);
  showVolumeFeedback();
}
document.querySelector('#volume-up').addEventListener('click', () => changeVolume(10));
document.querySelector('#volume-down').addEventListener('click', () => changeVolume(-10));
document.querySelector('#power-button').addEventListener('click', () => {
  powerMenu.showModal();
});
document.querySelector('#close-power').addEventListener('click', () => powerMenu.close());
document.querySelector('#power-lock').addEventListener('click', () => {
  powerMenu.close();
  setSideOpen(false);
  // On Android, use the real device lock; the HTML lock is only a UI prototype.
  if (window.ZardAndroid?.lockDevice) {
    window.ZardAndroid.lockDevice();
  } else {
    showScreen('lock');
  }
});
