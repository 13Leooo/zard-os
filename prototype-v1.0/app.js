'use strict';

const device = document.querySelector('#device');
const screens = [...document.querySelectorAll('.screen')];
const powerMenu = document.querySelector('#power-menu');
let volume = 50;
let feedbackTimer;
let swipe = null;

function showScreen(name) {
  device.dataset.screen = name;
  for (const screen of screens) {
    const active = screen.id === name;
    screen.inert = !active;
    screen.classList.toggle('active', active);
  }
  const focusTarget = { lock: '#unlock', home: '#open-settings', settings: '#back' };
  requestAnimationFrame(() => {
    if (device.dataset.screen === name) {
      document.querySelector(focusTarget[name]).focus({ preventScroll: true });
    }
  });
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
    requestAnimationFrame(() => showScreen('home'));
  }
});
lock.addEventListener('pointercancel', () => { swipe = null; });
// Keyboard and tap alternative to the swipe gesture.
document.querySelector('#unlock').addEventListener('click', () => showScreen('home'));
document.querySelector('#open-settings').addEventListener('click', () => showScreen('settings'));
document.querySelector('#back').addEventListener('click', () => showScreen('home'));
document.querySelector('#lock-button').addEventListener('click', () => showScreen('lock'));

function changeVolume(delta) {
  volume = Math.max(0, Math.min(100, volume + delta));
  document.querySelector('#settings-volume').textContent = `${volume}%`;
  const feedback = document.querySelector('#volume-feedback');
  feedback.textContent = `音量 ${volume}% · モック`;
  feedback.hidden = false;
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => { feedback.hidden = true; }, 1600);
}
document.querySelector('#volume-up').addEventListener('click', () => changeVolume(10));
document.querySelector('#volume-down').addEventListener('click', () => changeVolume(-10));
document.querySelector('#power-button').addEventListener('click', () => {
  document.querySelector('#power-result').textContent = '';
  powerMenu.showModal();
});
document.querySelector('#close-power').addEventListener('click', () => powerMenu.close());
for (const [id, action] of [['power-off', '電源オフ'], ['restart', '再起動']]) {
  document.getElementById(id).addEventListener('click', () => {
    document.querySelector('#power-result').textContent = `${action}を選択しました（モック）。実際の電源操作は行いません。`;
  });
}
