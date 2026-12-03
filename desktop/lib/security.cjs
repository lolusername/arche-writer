'use strict';

const credentialFields = new Set(['pangram_key', 'writer_key', 'writer_base_url']);
const documentation = new Map([
  ['docs.pangram.com', ['/']],
  ['platform.openai.com', ['/api-keys']],
  ['platform.claude.com', ['/settings/keys']],
  ['www.pangram.com', ['/apikey', '/pricing', '/solutions/api', '/terms-of-service', '/privacy-policy']],
  ['hemmingway.io', ['/docs', '/platform', '/pricing', '/terms', '/models']],
  ['huggingface.co', ['/HemmingwayAI/Hemmingway-1.5', '/cowWhySo/Hemmingway-1.5-MLX-4bit']],
]);

function validateCredentials(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Supply credential fields.');
  const result = {};
  for (const [name, key] of Object.entries(value)) {
    if (!credentialFields.has(name)) throw new Error('Unknown credential field.');
    if (typeof key !== 'string' || key.length > 4096 || /[\x00-\x1f\x7f]/.test(key) || /\s/.test(key.trim())) {
      throw new Error('Invalid credential value.');
    }
    if (key.trim()) result[name] = key.trim();
  }
  if (result.writer_key && !result.writer_base_url) throw new Error('Supply the writing endpoint with its key.');
  if (result.writer_base_url) {
    if (!result.writer_key) throw new Error('Supply the writing key with its endpoint.');
    const url = new URL(result.writer_base_url);
    const loopback = ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname);
    if ((url.protocol !== 'https:' && !(loopback && url.protocol === 'http:')) ||
        url.username || url.password || url.search || url.hash) throw new Error('Invalid writing endpoint.');
  }
  return result;
}

function configured(credentials) {
  return {pangram_key: Boolean(credentials.pangram_key), writer_key: Boolean(credentials.writer_key)};
}

function trustedDocument(url, origin) {
  try {
    const parsed = new URL(url);
    return parsed.origin === origin && !parsed.username && !parsed.password;
  } catch { return false; }
}

function externalDocumentation(raw) {
  if (typeof raw !== 'string' || raw.length > 2048) return null;
  try {
    const url = new URL(raw);
    if (url.protocol !== 'https:' || url.username || url.password || url.port) return null;
    const prefixes = documentation.get(url.hostname);
    if (!prefixes?.some(prefix => prefix === '/' || url.pathname === prefix || url.pathname.startsWith(prefix + '/'))) return null;
    return url.href;
  } catch { return null; }
}

function verifySender(event, window, origin) {
  if (!window || window.isDestroyed() || event.sender !== window.webContents ||
      event.senderFrame !== window.webContents.mainFrame || !trustedDocument(event.senderFrame.url, origin)) {
    throw new Error('Untrusted desktop request.');
  }
}

function browserPreferences(preload) {
  return {preload, contextIsolation: true, nodeIntegration: false, sandbox: true,
    webSecurity: true, allowRunningInsecureContent: false, webviewTag: false,
    spellcheck: true};
}

module.exports = {validateCredentials, configured, trustedDocument, externalDocumentation, verifySender, browserPreferences};
