'use strict';

const notificationPreview = document.querySelector('#notification-preview');
const notificationClock = document.querySelector('.home-clock');
let notificationLayoutFrame;
function positionNotificationPreview() {
  cancelAnimationFrame(notificationLayoutFrame);
  notificationLayoutFrame = requestAnimationFrame(() => {
    const clock = notificationClock.getBoundingClientRect();
    const home = document.querySelector('#home');
    const parent = home.getBoundingClientRect();
    notificationPreview.style.left = `${clock.left - parent.left + home.scrollLeft}px`;
    notificationPreview.style.top = `${clock.bottom - parent.top + home.scrollTop + 8}px`;
    notificationPreview.style.width = `${clock.width}px`;
  });
}
new ResizeObserver(positionNotificationPreview).observe(notificationClock);
new ResizeObserver(positionNotificationPreview).observe(document.querySelector('#home'));
window.addEventListener('resize', positionNotificationPreview);

function notificationIcon(item) {
  const icon = document.createElement('span');
  icon.className = 'notification-icon';
  icon.textContent = '●';
  if (typeof item.icon === 'string' && item.icon.startsWith('data:image/png;base64,')) {
    const image = document.createElement('img');
    image.alt = ''; image.src = item.icon;
    image.addEventListener('error', () => { icon.replaceChildren(document.createTextNode('●')); });
    icon.replaceChildren(image);
  }
  return icon;
}
function notificationText(value, fallback = '') {
  return typeof value === 'string' && value.trim() ? value : fallback;
}
window.refreshNotifications = () => {
  const list = document.querySelector('#notification-list');
  const preview = document.querySelector('#notification-preview-content');
  const status = document.querySelector('#notifications-status');
  const permission = document.querySelector('#notification-permission');
  list.replaceChildren(); preview.replaceChildren(); permission.hidden = true;
  let state;
  try {
    state = JSON.parse(window.ZardAndroid?.getNotifications?.() || '{}');
    if (!state || !Array.isArray(state.items)) throw new Error('unavailable');
  } catch {
    preview.textContent = status.textContent = '通知を取得できません';
    positionNotificationPreview(); return;
  }
  if (!state.access) {
    preview.textContent = status.textContent = '通知アクセスが未許可です';
    permission.hidden = false;
  } else if (!state.connected) {
    preview.textContent = status.textContent = '通知に接続していません';
  } else {
    const items = state.items.filter(item => item && typeof item.key === 'string')
      .sort((a, b) => (Number(b.postTime) || 0) - (Number(a.postTime) || 0));
    status.textContent = items.length ? `${items.length}件の通知` : '今は通知はありません';
    if (!items.length) preview.textContent = '今は通知はありません';
    items.forEach((item, index) => {
      const title = notificationText(item.title);
      const body = notificationText(item.text, title || '通知内容を表示できません');
      if (!index) {
        const short = document.createElement('span');
        short.className = 'notification-short'; short.textContent = body;
        preview.append(notificationIcon(item), short);
      }
      const row = document.createElement('li');
      const content = document.createElement('div');
      const name = document.createElement('strong');
      name.textContent = notificationText(item.appName, notificationText(item.packageName, 'アプリ'));
      content.append(name);
      if (title && title !== body) {
        const heading = document.createElement('p'); heading.textContent = title; content.append(heading);
      }
      const text = document.createElement('p'); text.textContent = body; content.append(text);
      row.append(notificationIcon(item), content); list.append(row);
    });
  }
  positionNotificationPreview();
};
notificationPreview.addEventListener('click', () => { refreshNotifications(); showScreen('notifications'); });
document.querySelector('#notifications-back').addEventListener('click', () => showScreen('home'));
document.querySelector('#notification-access').addEventListener('click', () => {
  window.ZardAndroid?.openNotificationAccessSettings?.();
});
refreshNotifications();
