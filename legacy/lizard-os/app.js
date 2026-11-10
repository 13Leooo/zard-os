function updateTime() {
  const now = new Date();
  const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const dateStr = now.toLocaleDateString('ja-JP', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'short' });
  const timeElem = document.getElementById('time');
  const dateElem = document.getElementById('date');
  const homeTime = document.getElementById('homeTime');

  if (timeElem) timeElem.textContent = timeStr;
  if (dateElem) dateElem.textContent = dateStr;
  if (homeTime) homeTime.textContent = timeStr;
}

setInterval(updateTime, 1000);
updateTime();

let startY = 0;

function startSwipe(e) {
  startY = e.touches ? e.touches[0].clientY : e.clientY;
}

function endSwipe(e) {
  const endY = e.changedTouches ? e.changedTouches[0].clientY : e.clientY;
  if (startY - endY > 100) {
    window.location.href = "index.html";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const lockWrapper = document.querySelector(".lock-wrapper");
  if (lockWrapper) {
    lockWrapper.addEventListener("mousedown", startSwipe);
    lockWrapper.addEventListener("mouseup", endSwipe);
    lockWrapper.addEventListener("touchstart", startSwipe);
    lockWrapper.addEventListener("touchend", endSwipe);
  }
});

function launch(appName) {
  alert(`${appName} を起動します！（仮）`);
}
