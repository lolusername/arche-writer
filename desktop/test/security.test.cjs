'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const {createCipheriv, createDecipheriv, randomBytes} = require('node:crypto');
const {validateCredentials, externalDocumentation, verifySender, browserPreferences} = require('../lib/security.cjs');
const {launchSpec, freePort, startBackend, waitHealthy, stopBackend} = require('../lib/backend.cjs');
const {createVault} = require('../lib/vault.cjs');
const {connectAndRemember, forgetCredentials} = require('../lib/credentials.cjs');

function syntheticEncryption(shouldReEncrypt = false) {
  const key = randomBytes(32);
  return {
    isAsyncEncryptionAvailable: async () => true,
    encryptStringAsync: async text => {
      const iv = randomBytes(12);
      const cipher = createCipheriv('aes-256-gcm', key, iv);
      const encrypted = Buffer.concat([cipher.update(text, 'utf8'), cipher.final()]);
      return Buffer.concat([iv, cipher.getAuthTag(), encrypted]);
    },
    decryptStringAsync: async bytes => {
      const decipher = createDecipheriv('aes-256-gcm', key, bytes.subarray(0, 12));
      decipher.setAuthTag(bytes.subarray(12, 28));
      return {result: Buffer.concat([decipher.update(bytes.subarray(28)), decipher.final()]).toString('utf8'), shouldReEncrypt};
    },
  };
}

test('IPC rejects child frames and other origins before access to keys or token', () => {
  const frame = {url: 'http://127.0.0.1:4321/'};
  const sender = {mainFrame: frame};
  const window = {webContents: sender, isDestroyed: () => false};
  assert.doesNotThrow(() => verifySender({sender, senderFrame: frame}, window, 'http://127.0.0.1:4321'));
  assert.throws(() => verifySender({sender, senderFrame: {...frame}}, window, 'http://127.0.0.1:4321'));
  frame.url = 'https://attacker.example';
  assert.throws(() => verifySender({sender, senderFrame: frame}, window, 'http://127.0.0.1:4321'));
});

test('external opening permits only explicit official HTTPS documentation', () => {
  assert.equal(externalDocumentation('https://www.pangram.com/apikey'), 'https://www.pangram.com/apikey');
  assert.equal(externalDocumentation('https://hemmingway.io/platform/#keys'), 'https://hemmingway.io/platform/#keys');
  assert.ok(externalDocumentation('https://docs.pangram.com/api-reference/models'));
  assert.ok(externalDocumentation('https://platform.openai.com/api-keys'));
  assert.ok(externalDocumentation('https://platform.claude.com/settings/keys'));
  assert.equal(externalDocumentation('https://platform.claude.com/settings/billing'), null);
  for (const url of ['javascript:alert(1)', 'file:///etc/passwd', 'http://docs.pangram.com',
    'https://docs.pangram.com.evil.example/a', 'https://evil@docs.pangram.com/a',
    'https://docs.pangram.com:8000/a', 'https://www.pangram.com/other']) assert.equal(externalDocumentation(url), null);
});

test('credential payloads allow no extra fields or control characters', () => {
  assert.deepEqual(validateCredentials({pangram_key: ' example ', writer_key: ''}), {pangram_key: 'example'});
  for (const value of [{token: 'x'}, {pangram_key: '\nsecret'}, {pangram_key: 'two words'}, {writer_key: 123}, ['x'], null]) {
    assert.throws(() => validateCredentials(value));
  }
});

test('launch is loopback, isolated from inherited provider keys, and never uses a shell', () => {
  const config = {packaged: true, resourcesPath: '/resources', projectRoot: '/project', userData: '/data', port: 12345, token: 'random-token',
    env: {PATH: '/bin', HOME: '/user', PANGRAM_API_KEY: 'must-not-copy', OPENAI_API_KEY: 'must-not-copy', PROSELAB_BACKEND_EXECUTABLE: '/override'}};
  const spec = launchSpec(config);
  assert.equal(spec.command, '/resources/backend/arche-writer-api');
  assert.equal(spec.env.PROSELAB_HOST, '127.0.0.1');
  assert.equal(spec.env.PROSELAB_AUTH_TOKEN, 'random-token');
  assert.equal(spec.env.PANGRAM_API_KEY, undefined);
  assert.equal(spec.env.OPENAI_API_KEY, undefined);
  assert.equal(spec.env.PROSELAB_FRONTEND_DIR, '/resources/frontend');
  const prefs = browserPreferences('/preload');
  assert.equal(prefs.nodeIntegration, false);
  assert.equal(prefs.contextIsolation, true);
  assert.equal(prefs.sandbox, true);
});

test('fresh profiles can offer key storage without querying macOS Keychain', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    let probes = 0;
    const vault = createVault({filename: path.join(dir, 'credentials.bin'), platform: 'darwin',
      safeStorage: {isAsyncEncryptionAvailable: async () => { probes++; return false; }}});
    assert.equal(vault.supportsPersistence, true);
    assert.deepEqual(await vault.load(), {});
    assert.equal(probes, 0);
    await assert.rejects(vault.save({pangram_key: 'synthetic'}), /unavailable/);
    assert.equal(probes, 1);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('vault refuses unavailable or unsupported OS storage without creating plaintext', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const vault = createVault({filename, platform: 'linux', safeStorage: {isAsyncEncryptionAvailable: async () => true}});
    await assert.rejects(vault.save({pangram_key: 'test-only-secret'}), /unavailable/);
    assert.equal(await vault.exists(), false);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('vault encrypts, round-trips, validates and forgets synthetic keys', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  const encryption = syntheticEncryption();
  try {
    const filename = path.join(dir, 'credentials.bin');
    const vault = createVault({filename, platform: 'darwin', safeStorage: encryption});
    await vault.save({pangram_key: 'synthetic-test-secret'});
    assert.equal((await fs.readFile(filename)).includes(Buffer.from('synthetic-test-secret')), false);
    assert.deepEqual(await vault.load(), {pangram_key: 'synthetic-test-secret'});
    assert.equal((await fs.stat(filename)).mode & 0o777, 0o600);
    await vault.forget();
    assert.deepEqual(await vault.load(), {});
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('a rejected replacement preserves the existing encrypted vault, including pending migration', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const vault = createVault({filename, platform: 'darwin', safeStorage: syntheticEncryption(true)});
    await vault.save({pangram_key: 'synthetic-working', writer_key: 'synthetic-writer', writer_base_url: 'https://writer.example/v1'});
    const original = await fs.readFile(filename);
    const saved = {pangram_key: true, writer_key: true};
    await assert.rejects(connectAndRemember({fields: {pangram_key: 'synthetic-rejected'}, vault, saved,
      connect: async merged => {
        assert.deepEqual(merged, {pangram_key: 'synthetic-rejected'});
        assert.deepEqual(await fs.readFile(filename), original);
        throw new Error('Synthetic verification failure');
      }}), /verification failure/);
    assert.deepEqual(await fs.readFile(filename), original);
    assert.deepEqual(await vault.load({reEncrypt: false}), {pangram_key: 'synthetic-working', writer_key: 'synthetic-writer', writer_base_url: 'https://writer.example/v1'});
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('a verified replacement is remembered only after connection succeeds', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const vault = createVault({filename, platform: 'darwin', safeStorage: syntheticEncryption()});
    await vault.save({pangram_key: 'synthetic-working'});
    const original = await fs.readFile(filename);
    const result = await connectAndRemember({fields: {pangram_key: 'synthetic-new'}, vault,
      saved: {pangram_key: true, writer_key: false}, connect: async merged => {
        assert.equal(merged.pangram_key, 'synthetic-new');
        assert.deepEqual(await fs.readFile(filename), original);
      }});
    assert.equal(result.remembered, true);
    assert.equal(result.connected, true);
    assert.deepEqual(await vault.load(), {pangram_key: 'synthetic-new'});
    assert.equal(JSON.stringify(result).includes('synthetic-new'), false);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('storage failure after verification keeps old keys and clearly reports a session-only connection', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const encryption = syntheticEncryption();
    const vault = createVault({filename, platform: 'darwin', safeStorage: encryption});
    await vault.save({pangram_key: 'synthetic-working'});
    const original = await fs.readFile(filename);
    encryption.encryptStringAsync = async () => { throw new Error('synthetic-private-storage-detail'); };
    const result = await connectAndRemember({fields: {pangram_key: 'synthetic-new'}, vault,
      saved: {pangram_key: true, writer_key: false}, connect: async () => {}});
    assert.equal(result.connected, true);
    assert.equal(result.remembered, false);
    assert.equal(result.available, false);
    assert.match(result.message, /Connected for this session/);
    assert.deepEqual(await fs.readFile(filename), original);
    assert.deepEqual(await vault.load(), {pangram_key: 'synthetic-working'});
    assert.equal(JSON.stringify(result).includes('synthetic-'), false);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('forgetting keys preserves the vault when the service refuses and removes it after success', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const vault = createVault({filename, platform: 'darwin', safeStorage: syntheticEncryption()});
    await vault.save({pangram_key: 'synthetic-working'});
    const original = await fs.readFile(filename);
    await assert.rejects(forgetCredentials({vault, clearSession: async () => {
      throw new Error('An active job is using these credentials.');
    }}), /active job/);
    assert.deepEqual(await fs.readFile(filename), original);
    await forgetCredentials({vault, clearSession: async () => {
      assert.deepEqual(await fs.readFile(filename), original);
    }});
    assert.equal(await vault.exists(), false);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});

test('backend startup failure is bounded and owned process can stop', async () => {
  const port = await freePort();
  const backend = startBackend({command: process.execPath, args: ['-e', 'setInterval(() => {}, 1000)'], cwd: process.cwd(), env: {PATH: process.env.PATH}});
  await assert.rejects(waitHealthy(backend, `http://127.0.0.1:${port}`, 'test-token', 500), /did not become ready/);
  await stopBackend(backend);
  assert.ok(backend.child.exitCode !== null || backend.child.signalCode !== null);
});

test('an unrelated listener never receives the bearer token during startup', async () => {
  let secretSent = false;
  const server = http.createServer((request, response) => {
    secretSent ||= Boolean(request.headers['x-prose-token']);
    response.setHeader('Content-Type', 'application/json');
    response.end(JSON.stringify({ok: true, instance_id: 'not-the-child'}));
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const backend = {child: {exitCode: null, signalCode: null}};
    await assert.rejects(waitHealthy(backend, `http://127.0.0.1:${server.address().port}`, 'private-launch-token', 500));
    assert.equal(secretSent, false);
  } finally { await new Promise(resolve => server.close(resolve)); }
});

test('startup diagnostics retain classifications without raw stderr content', async () => {
  const backend = startBackend({command: process.execPath,
    args: ['-e', "process.stderr.write('ModuleNotFoundError: No module named \\\"example_module\\\"; synthetic-private-value\\n')"],
    cwd: process.cwd(), env: {PATH: process.env.PATH}});
  await new Promise(resolve => backend.child.once('exit', resolve));
  assert.equal(backend.diagnostics.stderrException, 'ModuleNotFoundError');
  assert.equal(backend.diagnostics.missingModule, 'example_module');
  assert.equal(JSON.stringify(backend.diagnostics).includes('synthetic-private-value'), false);
});


test('a remembered writer key requires an endpoint, and legacy keys cannot migrate to another host', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-vault-'));
  try {
    const filename = path.join(dir, 'credentials.bin');
    const encryption = syntheticEncryption();
    const vault = createVault({filename, platform: 'darwin', safeStorage: encryption});
    const legacy = {pangram_key: 'old-pangram', writer_key: 'unscoped-old-writer'};
    await fs.writeFile(filename, await encryption.encryptStringAsync(JSON.stringify(legacy)));
    assert.deepEqual(await vault.load(), {pangram_key: 'old-pangram'});
    assert.equal(vault.skippedLegacyWriter(), true);
    await assert.rejects(vault.save({writer_key: 'new-writer'}), /endpoint/);
    await assert.rejects(vault.save({writer_key: 'new-writer', writer_base_url: 'http://remote.example/v1'}), /endpoint/);
    const scoped = {writer_key: 'new-writer', writer_base_url: 'https://writer.example/v1'};
    await vault.save(scoped);
    assert.deepEqual(await vault.load(), {pangram_key: 'old-pangram', ...scoped});
    assert.equal(vault.skippedLegacyWriter(), false);
  } finally { await fs.rm(dir, {recursive: true, force: true}); }
});
