'use strict';

const notificationPreview = document.querySelector('#notification-preview');
const notificationClock = document.querySelector('.home-clock');
let notificationLayoutFrame;
let notificationActionRunning = false;
let visibleNotifications = [];
const clearNotifications = document.querySelector('#notifications-clear');
const emptyNotificationComments = [
  '今日も、あなたのペースで。',
  '新しい一日、新しい可能性。',
  '小さな一歩が、未来を変える。',
  '自分だけの世界を楽しもう。',
  '今日も素敵な一日を。',
  '可能性は、無限大。',
  'さあ、次の冒険へ。',
  '未来は、ここから始まる。'
];
const emptyComment = document.createElement('span');
emptyComment.className = 'notification-empty-comment';
const commentMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
let emptyCommentEnabled = false;
let emptyCommentIndex = -1;
let commentAnimation = null;
let commentPageHidden = false;
function chooseEmptyComment() {
  let next = Math.floor(Math.random() * (emptyNotificationComments.length - (emptyCommentIndex < 0 ? 0 : 1)));
  if (emptyCommentIndex >= 0 && next >= emptyCommentIndex) next++;
  emptyCommentIndex = next;
  emptyComment.textContent = emptyNotificationComments[next];
}
function stopEmptyComment() {
  const animation = commentAnimation;
  commentAnimation = null;
  animation?.cancel();
}
function updateEmptyCommentMotion() {
  const visible = emptyCommentEnabled && !document.hidden && !commentPageHidden
    && document.querySelector('#device').dataset.screen === 'home';
  if (!visible || commentMotion.matches) { stopEmptyComment(); return; }
  if (commentAnimation) return;
  const width = emptyComment.parentElement.clientWidth;
  const animation = emptyComment.animate([
    {transform: `translateX(${width}px)`},
    {transform: `translateX(${-emptyComment.scrollWidth}px)`}
  ], {duration: 8000, easing: 'linear'});
  commentAnimation = animation;
  animation.finished.then(() => {
    if (commentAnimation !== animation) return;
    commentAnimation = null;
    chooseEmptyComment();
    updateEmptyCommentMotion();
  }).catch(() => {}); // Cancellation is expected on notification arrival or screen hiding.
}
function setEmptyComment(enabled) {
  const content = document.querySelector('#notification-preview-content');
  content.classList.toggle('notification-empty', enabled);
  if (enabled) {
    if (!emptyCommentEnabled) chooseEmptyComment();
    content.replaceChildren(emptyComment);
  } else stopEmptyComment();
  emptyCommentEnabled = enabled;
  updateEmptyCommentMotion();
}
new MutationObserver(updateEmptyCommentMotion).observe(document.querySelector('#device'), {
  attributes: true, attributeFilter: ['data-screen']
});
new ResizeObserver(() => { stopEmptyComment(); updateEmptyCommentMotion(); })
  .observe(document.querySelector('#notification-preview-content'));
document.addEventListener('visibilitychange', updateEmptyCommentMotion);
commentMotion.addEventListener('change', updateEmptyCommentMotion);
window.addEventListener('pagehide', () => { commentPageHidden = true; updateEmptyCommentMotion(); });
window.addEventListener('pageshow', () => { commentPageHidden = false; updateEmptyCommentMotion(); });
function notificationActionMessage(result) {
  return ({requested:'通知の削除を確認しています…', hidden:'Zard OS内だけで非表示にしました。',
    denied:'通知アクセスの許可が必要です。', stale:'この通知は既に存在しません。',
    not_clearable:'通知の状態が変わりました。再度お試しください。',
    unavailable:'通知に接続していません。'})[result] || '通知の削除を確認できませんでした。';
}
function positionNotificationPreview() {
  cancelAnimationFrame(notificationLayoutFrame);
  notificationLayoutFrame = requestAnimationFrame(() => {
    const clock = notificationClock.getBoundingClientRect();
    const home = document.querySelector('#home');
    const parent = home.getBoundingClientRect();
    const controls = document.querySelector('#side-controls');
    // Use 32% of the home viewport. Reserve room for the right controls if the row crosses them.
    const top = clock.bottom - parent.top + home.scrollTop + 8;
    const controlsTop = parent.height <= 400
      ? (parent.height - (controls.offsetHeight || 198)) / 2 : parent.height * .32;
    const crossesControls = clock.bottom + 8 + 44 > parent.top + controlsTop;
    const right = Math.max(parent.width * .06, crossesControls ? 88 : 0);
    const width = Math.max(0, Math.min(parent.width * .32, parent.width - right - 80));
    notificationPreview.style.left = `${parent.width - right - width + home.scrollLeft}px`;
    notificationPreview.style.top = `${top}px`;
    notificationPreview.style.width = `${width}px`;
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
  const actionStatus = document.querySelector('#notifications-action-status');
  actionStatus.textContent = '';
  visibleNotifications = []; clearNotifications.disabled = true;
  list.replaceChildren(); preview.replaceChildren(); permission.hidden = true;
  let state;
  try {
    state = JSON.parse(window.ZardAndroid?.getNotifications?.() || '{}');
    if (!state || !Array.isArray(state.items)) throw new Error('unavailable');
  } catch {
    preview.textContent = status.textContent = '通知を取得できません';
    setEmptyComment(false); positionNotificationPreview(); return;
  }
  if (!state.access) {
    preview.textContent = status.textContent = '通知アクセスが未許可です';
    permission.hidden = false;
  } else if (!state.connected) {
    preview.textContent = status.textContent = '通知に接続していません';
  } else {
    const items = state.items.filter(item => item && typeof item.key === 'string')
      .sort((a, b) => (Number(b.postTime) || 0) - (Number(a.postTime) || 0));
    visibleNotifications = items;
    clearNotifications.disabled = notificationActionRunning || !items.length
      || items.some(item => item.deleteState === 'pending')
      || typeof window.ZardAndroid?.dismissNotification !== 'function';
    status.textContent = items.length ? `${items.length}件の通知` : '今は通知はありません';
    if (!items.length) preview.replaceChildren();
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
      const remove = document.createElement('button');
      remove.className = 'notification-delete'; remove.textContent = item.clearable === false ? '⊘' : '×';
      remove.setAttribute('aria-label', `${item.clearable === false ? 'Zard OS内で非表示' : 'この通知を削除'}：${name.textContent}`);
      remove.title = item.clearable === true ? 'この通知を削除' : 'Zard OS内だけで非表示（Android通知は残ります）';
      remove.disabled = notificationActionRunning || item.deleteState === 'pending'
        || typeof window.ZardAndroid?.dismissNotification !== 'function';
      if (item.deleteState === 'pending') {
        remove.textContent = '…'; remove.setAttribute('aria-busy', 'true');
        actionStatus.textContent = '通知の削除を確認しています…';
      } else if (item.deleteState === 'failed') actionStatus.textContent = '通知の削除を確認できませんでした。';
      remove.addEventListener('click', event => {
        event.stopPropagation();
        if (remove.disabled || notificationActionRunning) return;
        let result;
        try { result = ZardAndroid.dismissNotification(item.key); } catch { result = 'failed'; }
        refreshNotifications();
        actionStatus.textContent = notificationActionMessage(result);
      });
      row.append(notificationIcon(item), content, remove); list.append(row);
    });
  }
  setEmptyComment(Boolean(state.access && state.connected && visibleNotifications.length === 0));
  positionNotificationPreview();
};
clearNotifications.addEventListener('click', () => {
  if (clearNotifications.disabled || notificationActionRunning) return;
  const targets = visibleNotifications.map(item => item.key);
  notificationActionRunning = true;
  clearNotifications.disabled = true;
  const results = [];
  try {
    for (const key of targets) {
      try { results.push(ZardAndroid.dismissNotification(key)); }
      catch { results.push('failed'); }
    }
  } finally {
    notificationActionRunning = false;
    refreshNotifications();
  }
  const failed = results.find(result => !['requested', 'hidden', 'stale'].includes(result));
  document.querySelector('#notifications-action-status').textContent = failed
    ? notificationActionMessage(failed)
    : results.includes('requested')
      ? '通知の削除を確認しています…' + (results.includes('hidden') ? ' 削除不可の通知はZard OS内だけで非表示にしました。' : '')
      : results.includes('hidden') ? 'Zard OS内だけで非表示にしました。' : '対象の通知は既に存在しません。';
});
notificationPreview.addEventListener('click', () => { refreshNotifications(); showScreen('notifications'); });
document.querySelector('#notifications-back').addEventListener('click', () => showScreen('home'));
document.querySelector('#notification-access').addEventListener('click', () => {
  window.ZardAndroid?.openNotificationAccessSettings?.();
});
refreshNotifications();
