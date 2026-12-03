'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const {validateCredentials, configured} = require('./security.cjs');

function createVault({safeStorage, filename, platform = process.platform}) {
  let legacyWriterSkipped = false;
  // Looking up an OS encryption key can prompt or wait. Offer the opt-in using only
  // the platform capability, then check actual availability when saving or restoring.
  const supportsPersistence = ['darwin', 'win32'].includes(platform) &&
    typeof safeStorage.isAsyncEncryptionAvailable === 'function';
  async function available() {
    if (!supportsPersistence) return false;
    return Boolean(await safeStorage.isAsyncEncryptionAvailable());
  }
  async function requireEncryption() {
    if (!await available()) throw new Error('OS secure storage is unavailable. Use session-only keys.');
  }
  async function exists() {
    try { await fs.access(filename); return true; } catch (error) {
      if (error.code === 'ENOENT') return false;
      throw new Error('Cannot access saved credentials.');
    }
  }
  async function load({reEncrypt = true} = {}) {
    if (!await exists()) return {};
    await requireEncryption();
    try {
      const bytes = await fs.readFile(filename);
      if (bytes.length > 32768) throw new Error('oversized');
      const decrypted = await safeStorage.decryptStringAsync(bytes);
      const decoded = JSON.parse(decrypted.result);
      legacyWriterSkipped = Boolean(decoded?.writer_key && !decoded.writer_base_url);
      if (legacyWriterSkipped) delete decoded.writer_key;
      const credentials = validateCredentials(decoded);
      if (reEncrypt && decrypted.shouldReEncrypt) await write(credentials);
      return credentials;
    } catch { throw new Error('Saved keys could not be unlocked. Re-enter them or forget saved keys.'); }
  }
  async function write(credentials) {
    await requireEncryption();
    const validated = validateCredentials(credentials);
    const encrypted = await safeStorage.encryptStringAsync(JSON.stringify(validated));
    if (!Buffer.isBuffer(encrypted) || !encrypted.length) throw new Error('Secure storage could not encrypt these keys.');
    await fs.mkdir(path.dirname(filename), {recursive: true, mode: 0o700});
    const temporary = filename + '.pending';
    await fs.writeFile(temporary, encrypted, {mode: 0o600});
    // Complete every fallible preparation before replacing the existing vault.
    await fs.chmod(temporary, 0o600);
    await fs.rename(temporary, filename);
    return configured(validated);
  }
  async function save(fields, verify = async () => {}) {
    const incoming = validateCredentials(fields);
    if (!Object.keys(incoming).length) throw new Error('Enter a key to remember.');
    // Even an optional encryption migration must wait until verification succeeds.
    const merged = {...await load({reEncrypt: false}), ...incoming};
    await verify(incoming);
    await write(merged);
    return merged;
  }
  async function forget() {
    await fs.rm(filename, {force: true});
    await fs.rm(filename + '.pending', {force: true});
  }
  return {supportsPersistence, available, exists, load, save, forget, skippedLegacyWriter: () => legacyWriterSkipped};
}

module.exports = {createVault};
