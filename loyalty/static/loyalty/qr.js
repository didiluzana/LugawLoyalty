const qr = document.getElementById("qr-image");
const status = document.getElementById("qr-status");
if (qr) {
  const refresh = () => { qr.src = qr.dataset.url + "?v=" + Date.now(); };
  qr.addEventListener("load", () => { status.textContent = "● QR ready · updates every minute"; status.className = "status green"; });
  qr.addEventListener("error", () => { status.textContent = "QR unavailable. Refresh or ask the administrator."; status.className = "status"; });
  document.getElementById("refresh-qr").addEventListener("click", refresh);
  window.setInterval(refresh, 60000);
}
