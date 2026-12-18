/* Progressive web app installation. Browser / OS confirmation is required. */
(() => {
  "use strict";
  const script = document.getElementById("pwa-script");
  if ("serviceWorker" in navigator && window.isSecureContext && script) {
    navigator.serviceWorker.register(script.dataset.workerUrl, { scope: "/" }).catch(() => {
      // The online loyalty website remains functional if registration fails.
    });
  }

  const printButton = document.getElementById("print-install-qr");
  if (printButton) printButton.addEventListener("click", () => window.print());

  const button = document.getElementById("install-app-button");
  if (!button) return;
  const status = document.getElementById("install-status");
  const options = document.getElementById("install-options");
  const confirmed = document.getElementById("install-confirmed");
  const android = document.getElementById("android-instructions");
  const ios = document.getElementById("ios-instructions");
  const isAppleMobile = /iPhone|iPad|iPod/i.test(navigator.userAgent) ||
    (/Macintosh/i.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const isAndroid = /Android/i.test(navigator.userAgent);
  const standaloneQuery = window.matchMedia("(display-mode: standalone)");
  let deferredPrompt = null;

  function installed(message) {
    options.hidden = true;
    confirmed.textContent = message || "You are using the loyalty app. Open your card below.";
    confirmed.hidden = false;
  }

  if (isAppleMobile) android.hidden = true;
  else if (isAndroid) ios.hidden = true;

  if (standaloneQuery.matches || navigator.standalone === true) installed();
  else if (!window.isSecureContext) status.textContent = "Use the restaurant's HTTPS website for app installation.";

  window.addEventListener("beforeinstallprompt", (event) => {
    if (options.hidden || isAppleMobile) return;
    event.preventDefault();
    deferredPrompt = event;
    button.hidden = false;
    status.textContent = "Tap Install loyalty app and confirm on your phone.";
  });

  button.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    const promptEvent = deferredPrompt;
    deferredPrompt = null;
    button.disabled = true;
    try {
      // Must be triggered directly by a user's click, not by the scan alone.
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      if (choice.outcome === "accepted") {
        status.textContent = "Installation requested. Follow any remaining instructions on your phone.";
      } else {
        status.textContent = "Installation canceled. You can use your browser's menu to try again.";
      }
    } catch (_) {
      status.textContent = "Use your browser's Install app or Add to Home Screen menu.";
    } finally {
      button.hidden = true;
      button.disabled = false;
    }
  });

  window.addEventListener("appinstalled", () => installed("App installed. You can open it from your home screen."));
  const displayChanged = (event) => { if (event.matches) installed(); };
  if (standaloneQuery.addEventListener) standaloneQuery.addEventListener("change", displayChanged);
  else if (standaloneQuery.addListener) standaloneQuery.addListener(displayChanged);
})();
