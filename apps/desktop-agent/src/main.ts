import { getDesktopCapabilityMatrix } from "./captureProtocol";

const capEl = document.getElementById("capabilities");
if (capEl) {
  const ua = navigator.userAgent.toLowerCase();
  const os = ua.includes("mac") ? "macos" : ua.includes("linux") ? "linux" : "windows";
  capEl.textContent = JSON.stringify(getDesktopCapabilityMatrix(os), null, 2);
}
