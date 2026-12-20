/* Customer QR reader. Decode locally; the existing signed check-in view
   remains the only authority for recording visits and validating rewards. */
(() => {
  "use strict";

  const openButton = document.getElementById("open-qr-scanner");
  const dialog = document.getElementById("customer-qr-scanner");
  if (!openButton || !dialog || typeof window.jsQR !== "function" ||
      typeof dialog.showModal !== "function") return;

  const closeButton = document.getElementById("close-qr-scanner");
  const startButton = document.getElementById("start-qr-camera");
  const choosePhoto = document.getElementById("choose-qr-photo");
  const photoInput = document.getElementById("qr-photo-input");
  const video = document.getElementById("scanner-video");
  const placeholder = document.getElementById("scanner-placeholder");
  const guide = dialog.querySelector(".scanner-guide");
  const status = document.getElementById("scanner-status");
  const [prefix, suffix] = dialog.dataset.scanPath.split("QR_TOKEN_PLACEHOLDER");
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context || typeof suffix === "undefined") return;

  let stream = null;
  let frame = 0;
  let generation = 0;
  let navigating = false;

  const tell = (text, kind = "") => {
    status.textContent = text;
    status.dataset.kind = kind;
  };
  const stopTracks = (media) => {
    if (media) media.getTracks().forEach((track) => track.stop());
  };
  const stopCamera = () => {
    generation += 1;
    cancelAnimationFrame(frame);
    frame = 0;
    stopTracks(stream);
    stream = null;
    video.pause();
    video.srcObject = null;
    video.hidden = true;
    placeholder.hidden = false;
    guide.hidden = true;
    startButton.disabled = false;
    startButton.textContent = "Start camera";
  };

  function acceptCode(raw) {
    let url;
    try {
      const value = String(raw || "").trim();
      if (!value) throw new Error("Empty QR content");
      // Cashier QR codes may be generated using PUBLIC_BASE_URL or a Railway
      // proxy hostname, while customers may open the app through www/custom
      // domains. Parse the URL, but always continue on THIS app's origin.
      url = new URL(value, window.location.origin);
    } catch (_) {
      tell("That is not a restaurant check-in QR. Please scan the cashier's code.", "error");
      return false;
    }

    const path = url.pathname;
    const end = suffix.length ? -suffix.length : undefined;
    const token = path.slice(prefix.length, end);
    // Do not require the QR host to exactly match the page host: Railway and
    // custom-domain aliases can differ. We never navigate to the QR's host;
    // we extract only the signed token and send it to this site's own route.
    // The Django scan view verifies the signature and expiry before stamping.
    if ((url.protocol !== "http:" && url.protocol !== "https:") ||
        url.username || url.password || !path.startsWith(prefix) ||
        !path.endsWith(suffix) || !/^[A-Za-z0-9_.:-]{1,500}$/.test(token)) {
      tell("This is not the cashier's check-in QR. Please scan the current code at the cashier.", "error");
      return false;
    }

    if (!navigating) {
      navigating = true;
      stopCamera();
      tell("QR found. Recording your visit…", "success");
      // Always navigate to the same-origin route. The server validates the
      // signed, short-lived token and handles login, CSRF and duplicate checks.
      window.location.assign(prefix + token + suffix);
    }
    return true;
  }

  function decode(drawable, width, height, maxDimension) {
    if (!width || !height) return null;
    const scale = Math.min(1, maxDimension / Math.max(width, height));
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    context.drawImage(drawable, 0, 0, canvas.width, canvas.height);
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
    return window.jsQR(pixels.data, pixels.width, pixels.height, { inversionAttempts: "attemptBoth" });
  }

  async function startCamera() {
    if (!dialog.open || navigating) return;
    stopCamera();
    const current = generation;
    if (!window.isSecureContext || !navigator.mediaDevices ||
        typeof navigator.mediaDevices.getUserMedia !== "function") {
      tell("Live camera scanning requires HTTPS and a supported browser. Use Scan from photo, or scan the cashier QR directly with your phone's Camera app.", "error");
      return;
    }
    startButton.disabled = true;
    startButton.textContent = "Opening camera…";
    tell("Allow camera access when your browser asks.");
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }
      });
      if (current !== generation || !dialog.open) {
        stopTracks(media);
        return;
      }
      stream = media;
      video.srcObject = stream;
      video.hidden = false;
      placeholder.hidden = true;
      guide.hidden = false;
      await video.play();
      if (current !== generation || !dialog.open) return;
      startButton.textContent = "Restart camera";
      startButton.disabled = false;
      tell("Hold the QR code steady inside the camera preview.");
      let lastScan = 0;
      const tick = (time) => {
        if (generation !== current || !dialog.open || navigating) return;
        if (time - lastScan > 160 && video.readyState >= 2) {
          lastScan = time;
          try {
            const result = decode(video, video.videoWidth, video.videoHeight, 960);
            if (result && acceptCode(result.data)) return;
          } catch (_) {
            stopCamera();
            tell("The camera could not read the picture. Restart the camera or scan from a photo.", "error");
            return;
          }
        }
        frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    } catch (error) {
      if (current !== generation || !dialog.open) return;
      stopCamera();
      const denied = error && (error.name === "NotAllowedError" || error.name === "PermissionDeniedError");
      tell(denied
        ? "Camera access was denied. Allow access in your browser settings or scan from a photo."
        : "Camera unavailable. Try again or scan from a photo.", "error");
    }
  }

  openButton.addEventListener("click", () => {
    navigating = false;
    dialog.showModal();
    startCamera();
  });
  startButton.addEventListener("click", startCamera);
  closeButton.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    stopCamera();
    photoInput.value = "";
    openButton.focus();
  });
  window.addEventListener("pagehide", stopCamera);

  choosePhoto.addEventListener("click", () => {
    stopCamera();
    tell("Choose a clear photo of the cashier's current QR code.");
    photoInput.click();
  });
  photoInput.addEventListener("change", async () => {
    const file = photoInput.files && photoInput.files[0];
    photoInput.value = "";
    if (!file || !dialog.open || navigating) return;
    stopCamera();
    const current = generation;
    if (file.size > 25 * 1024 * 1024) {
      tell("This photo is too large. Choose a smaller picture of the QR code.", "error");
      return;
    }
    tell("Reading QR code from photo…");
    const objectURL = URL.createObjectURL(file);
    try {
      const img = new Image();
      await new Promise((resolve, reject) => {
        img.onload = resolve;
        img.onerror = reject;
        img.src = objectURL;
      });
      if (current !== generation || !dialog.open) return;
      const result = decode(img, img.naturalWidth, img.naturalHeight, 1800);
      if (result) acceptCode(result.data);
      else tell("No QR code was found. Use a clear photo with the entire QR visible.", "error");
    } catch (_) {
      if (current === generation && dialog.open) {
        tell("Could not open the photo. Try a JPG or PNG image.", "error");
      }
    } finally {
      URL.revokeObjectURL(objectURL);
    }
  });

  openButton.hidden = false;
})();
