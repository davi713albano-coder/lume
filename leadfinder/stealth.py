"""Anti-detecção para o scraping do Google Maps.

Combina o playwright-stealth (biblioteca) com patches manuais extras.
STEALTH_SCRIPT é aplicado via add_init_script ANTES de qualquer navegação.
"""

STEALTH_SCRIPT = r"""
// 1. navigator.webdriver -> undefined (não false; alguns detectores checam false)
Object.defineProperty(navigator, 'webdriver', {
  get: () => undefined,
  configurable: true,
});

// 2. window.chrome completo (loadTimes e csi são os mais esquecidos)
if (!window.chrome) window.chrome = {};
window.chrome.app = {
  isInstalled: false,
  InstallState: { DISABLED: 'disabled', INSTALLED: 'installed', NOT_INSTALLED: 'not_installed' },
  RunningState: { CANNOT_RUN: 'cannot_run', READY_TO_RUN: 'ready_to_run', RUNNING: 'running' },
};
window.chrome.runtime = {
  OnInstalledReason: { CHROME_UPDATE: 'chrome_update', INSTALL: 'install' },
  OnRestartRequiredReason: { APP_UPDATE: 'app_update' },
  PlatformArch: { ARM: 'arm', X86_32: 'x86-32', X86_64: 'x86-64' },
  PlatformOs: { ANDROID: 'android', LINUX: 'linux', MAC: 'mac', WIN: 'win' },
  id: undefined,
  connect: () => {},
  sendMessage: () => {},
};
window.chrome.loadTimes = function () {
  return {
    requestTime: Date.now() / 1000,
    startLoadTime: Date.now() / 1000,
    commitLoadTime: Date.now() / 1000,
    finishDocumentLoadTime: 0,
    finishLoadTime: 0,
    firstPaintTime: 0,
    firstPaintAfterLoadTime: 0,
    navigationType: 'Other',
    wasFetchedViaSpdy: false,
    wasNpnNegotiated: false,
    npnNegotiatedProtocol: 'unknown',
    wasAlternateProtocolAvailable: false,
    connectionInfo: 'http/1.1',
  };
};
window.chrome.csi = function () {
  return {
    startE: Date.now(),
    onloadT: Date.now(),
    pageT: 3000 + Math.random() * 1000,
    tran: 15,
  };
};

// 3. permissions.query (notifications)
const originalQuery = window.navigator.permissions && window.navigator.permissions.query;
if (window.navigator.permissions && originalQuery) {
  window.navigator.permissions.query = (parameters) =>
    parameters.name === 'notifications'
      ? Promise.resolve({ state: Notification.permission })
      : originalQuery(parameters);
}

// 4. plugins e languages
Object.defineProperty(navigator, 'plugins', {
  get: () => [1, 2, 3, 4, 5],
  configurable: true,
});
Object.defineProperty(navigator, 'languages', {
  get: () => ['pt-BR', 'pt', 'en-US', 'en'],
  configurable: true,
});
"""

BLOCK_PATTERNS = [
    "sorry",
    "/sorry/",
    "captcha",
    "tráfego incomum",
    "traffic",
    "unusual traffic",
    "verificar se você não é um robô",
    "enter the characters",
    "digite os caracteres",
]


def detect_block(url: str, page_text: str = "") -> bool:
    """Detecta bloqueio do Google (URL /sorry/ ou texto de captcha)."""
    lowered_text = (page_text or "").lower()
    return any(pattern in url.lower() or pattern in lowered_text for pattern in BLOCK_PATTERNS)