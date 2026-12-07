'use strict';

const {app, BrowserWindow, ipcMain, safeStorage, shell, dialog, session, Menu} = require('electron');
const path = require('node:path');
const fs = require('node:fs/promises');
const {mkdirSync} = require('node:fs');
const {randomBytes} = require('node:crypto');
const {freePort, launchSpec, startBackend, waitHealthy, stopBackend} = require('./lib/backend.cjs');
const {createVault} = require('./lib/vault.cjs');
const {connectAndRemember, forgetCredentials} = require('./lib/credentials.cjs');
const {configured, verifySender, browserPreferences, trustedDocument, externalDocumentation} = require('./lib/security.cjs');

const smoke = process.env.PROSELAB_DESKTOP_SMOKE === '1';
const {productName} = require('./package.json');
// Keep this internal identity: Electron uses it for macOS Keychain service names.
// The bundle, menus, and window title use the public product name.
app.setName('Prose Lab');
const userDataPath = ((smoke || !app.isPackaged) && process.env.PROSELAB_DESKTOP_USER_DATA)
  ? path.resolve(process.env.PROSELAB_DESKTOP_USER_DATA)
  : path.join(app.getPath('appData'), 'Prose Lab');
mkdirSync(userDataPath, {recursive: true, mode: 0o700});
app.setPath('userData', userDataPath);

let window, backend, baseUrl, token, vault, quitting = false;
let savedStatus = {pangram_key: false, writer_key: false};
let vaultMessage = '';
let credentialWork = Promise.resolve();
let startupPhase = 'starting';
const diagnosticPath = path.join(userDataPath, 'startup-diagnostic.json');

async function writeStartupDiagnostic(error) {
  const safeCode = value => typeof value === 'string' && /^[A-Z_0-9-]{1,80}$/.test(value) ? value : null;
  const diagnostic = {time: new Date().toISOString(), phase: startupPhase, packaged: app.isPackaged,
    errorCode: safeCode(error?.code), errorName: ['Error', 'TypeError', 'RangeError', 'SyntaxError'].includes(error?.name) ? error.name : null,
    service: {pid: backend?.child.pid ?? null, exitCode: backend?.child.exitCode ?? null,
      signal: backend?.child.signalCode ?? null, spawnErrorCode: safeCode(backend?.launchError?.code),
      ...(backend?.diagnostics || {})}};
  await fs.writeFile(diagnosticPath, JSON.stringify(diagnostic, null, 2), {mode: 0o600}).catch(() => {});
}

async function setServerCredentials(credentials) {
  const response = await fetch(baseUrl + '/api/credentials', {
    method: 'POST', headers: {'Content-Type': 'application/json', 'X-Prose-Token': token},
    body: JSON.stringify(credentials), redirect: 'error', signal: AbortSignal.timeout(25000),
  });
  if (!response.ok) throw new Error('Could not connect with these keys. Check your Pangram key and writing provider settings, then try again.');
  return configured(credentials);
}

async function restoreSavedCredentials() {
  const credentials = await vault.load();
  savedStatus = configured(credentials);
  if (Object.keys(credentials).length) await setServerCredentials(credentials);
  vaultMessage = vault.skippedLegacyWriter()
    ? 'Re-enter your writing key once to associate it with its endpoint.' : '';
}

function installHandlers() {
  function handle(channel, fn) {
    ipcMain.handle(channel, (event, ...args) => {
      verifySender(event, window, baseUrl);
      return fn(...args);
    });
  }
  function handleCredential(channel, operation) {
    handle(channel, (...args) => {
      const next = credentialWork.then(() => operation(...args));
      credentialWork = next.catch(() => {});
      return next;
    });
  }
  handle('prose:bootstrap', () => ({baseUrl, token}));
  handle('prose:credentials-status', () => ({available: vault.supportsPersistence, saved: savedStatus, message: vaultMessage}));
  handleCredential('prose:credentials-save', async fields => {
    const result = await connectAndRemember({fields, vault, connect: setServerCredentials, saved: savedStatus});
    savedStatus = result.saved;
    vaultMessage = result.message;
    return result;
  });
  handleCredential('prose:credentials-restore', async () => {
    await restoreSavedCredentials();
    return {available: vault.supportsPersistence, saved: savedStatus};
  });
  handleCredential('prose:credentials-forget', async () => {
    await forgetCredentials({vault, clearSession: async () => {
      const response = await fetch(baseUrl + '/api/credentials', {method: 'DELETE',
        headers: {'X-Prose-Token': token}, redirect: 'error', signal: AbortSignal.timeout(5000)});
      if (!response.ok) throw new Error('The local service could not clear the keys. Finish any active jobs and try again.');
    }});
    savedStatus = {pangram_key: false, writer_key: false};
    vaultMessage = '';
    return {available: vault.supportsPersistence, saved: savedStatus};
  });
  handle('prose:open-external', async raw => {
    const url = externalDocumentation(raw);
    if (!url) throw new Error('Only approved provider documentation links can open externally.');
    await shell.openExternal(url);
    return true;
  });
}

async function createWindow() {
  startupPhase = 'creating_window';
  const ses = session.defaultSession;
  ses.setPermissionRequestHandler((_webContents, _permission, callback) => callback(false));
  ses.setPermissionCheckHandler(() => false);
  ses.webRequest.onBeforeRequest((details, callback) => {
    const allowed = trustedDocument(details.url, baseUrl) || /^(data:|blob:)/.test(details.url);
    callback({cancel: !allowed});
  });
  ses.webRequest.onHeadersReceived((details, callback) => {
    const responseHeaders = {...details.responseHeaders};
    responseHeaders['Content-Security-Policy'] = ["default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none'"];
    callback({responseHeaders});
  });
  window = new BrowserWindow({width: 1100, height: 900, minWidth: 760, minHeight: 620,
    show: false, backgroundColor: '#ffffff', title: productName,
    webPreferences: browserPreferences(path.join(__dirname, 'preload.cjs'))});
  const applicationMenu = process.platform === 'darwin' ? [{label: productName, submenu: [
    {role: 'hide', label: `Hide ${productName}`}, {role: 'hideOthers'}, {role: 'unhide'},
    {type: 'separator'}, {role: 'quit', label: `Quit ${productName}`},
  ]}] : [];
  Menu.setApplicationMenu(Menu.buildFromTemplate([...applicationMenu,
    {label: 'File', submenu: [{role: 'close'}]}, {role: 'editMenu'},
    {label: 'View', submenu: [{role: 'resetZoom'}, {role: 'zoomIn'}, {role: 'zoomOut'},
      {type: 'separator'}, {role: 'togglefullscreen'}]},
    {role: 'windowMenu'},
  ]));
  window.webContents.setWindowOpenHandler(() => ({action: 'deny'}));
  window.webContents.on('will-navigate', event => { if (!trustedDocument(event.url, baseUrl)) event.preventDefault(); });
  window.webContents.on('will-frame-navigate', event => { if (!trustedDocument(event.url, baseUrl)) event.preventDefault(); });
  window.webContents.on('will-attach-webview', event => event.preventDefault());
  startupPhase = 'loading_interface';
  await window.loadURL(baseUrl);
  startupPhase = 'ready';
  await writeStartupDiagnostic();
  if (!smoke) window.show();
  if (smoke) {
    const checks = await window.webContents.executeJavaScript(`(async () => {
      const boot = await window.proseDesktop.bootstrap();
      const response = await fetch(boot.baseUrl + '/api/bootstrap', {headers: {'X-Prose-Token': boot.token}});
      const blocked = await fetch(boot.baseUrl + '/api/bootstrap');
      let invalidCredentialsRejected = false, invalidExternalRejected = false;
      try { await window.proseDesktop.saveCredentials({unknown_field: 'synthetic'}); }
      catch { invalidCredentialsRejected = true; }
      try { await window.proseDesktop.openExternal('file:///etc/passwd'); }
      catch { invalidExternalRejected = true; }
      const interfaceReady = () => Boolean(document.querySelector('[contenteditable="true"][role="textbox"]')) &&
        Boolean(document.querySelector('input[type="file"]'));
      for (let i = 0; i < 100 && !interfaceReady(); i++) await new Promise(resolve => setTimeout(resolve, 100));
      const editor = document.querySelector('[contenteditable="true"][role="textbox"]');
      let editorAcceptsText = false;
      if (interfaceReady() && editor && !editor.textContent.trim()) {
        editor.focus();
        const sample = 'A local writing sample.';
        document.execCommand('insertText', false, sample);
        editorAcceptsText = editor.textContent === sample;
        document.execCommand('undo');
      }
      const automaticWorkflow = document.querySelector('input[name="workflow"][value="rewrite_scan"]:checked');
      const automaticWorkflowSelected = Boolean(automaticWorkflow);
      const actionOptions = automaticWorkflow?.closest('[role="radiogroup"]');
      const actionControl = actionOptions && document.querySelector('button[aria-controls="' + actionOptions.id + '"]');
      const startsWithActionChooserClosed = actionControl?.getAttribute('aria-expanded') === 'false' &&
        !actionOptions.getClientRects().length;
      actionControl?.click();
      await new Promise(resolve => setTimeout(resolve, 0));
      const alternativeActionsAvailable = actionControl?.getAttribute('aria-expanded') === 'true' &&
        Boolean(actionOptions?.getClientRects().length && actionOptions.querySelector('input[value="scan"]') &&
          actionOptions.querySelector('input[value="rewrite"]'));
      actionControl?.click();
      await new Promise(resolve => setTimeout(resolve, 0));
      const controlLabels = Array.from(document.querySelectorAll('label')).map(label => label.textContent.trim());
      const promptControlsAbsent = !controlLabels.some(label => /^(?:Prompt|Additional instructions|Writing direction|Seed)(?:$|[^A-Za-z])/.test(label));
      return {bridge: Boolean(boot.token), authenticated: response.ok, unauthenticatedStatus: blocked.status,
        automaticWorkflowSelected, startsWithActionChooserClosed, alternativeActionsAvailable, promptControlsAbsent,
        nodeUnavailable: typeof require === 'undefined', invalidCredentialsRejected, invalidExternalRejected,
        interfaceReady: interfaceReady(), editorAcceptsText, startupAlert: Boolean(document.querySelector('[role="alert"]')),
        title: document.title, textLength: document.body.innerText.length};
    })()`);
    const menuLabels = Menu.getApplicationMenu()?.items.map(item => item.label) || [];
    const presentationChecks = {windowTitle: window.getTitle(), menuLabels,
      storageIdentityPreserved: app.getName() === 'Prose Lab',
      brandedWindowTitle: window.getTitle() === productName && checks.title === productName,
      brandedApplicationMenu: process.platform !== 'darwin' || menuLabels[0] === productName};
    const report = {ok: checks.bridge && checks.authenticated && checks.unauthenticatedStatus === 401 && checks.nodeUnavailable &&
        checks.invalidCredentialsRejected && checks.invalidExternalRejected && checks.interfaceReady && checks.editorAcceptsText && !checks.startupAlert &&
        checks.automaticWorkflowSelected && checks.startsWithActionChooserClosed && checks.alternativeActionsAvailable && checks.promptControlsAbsent &&
        presentationChecks.storageIdentityPreserved && presentationChecks.brandedWindowTitle && presentationChecks.brandedApplicationMenu,
      packaged: app.isPackaged, checks: {...checks, ...presentationChecks}};
    const reportPath = process.env.PROSELAB_DESKTOP_SMOKE_REPORT;
    if (reportPath) await fs.writeFile(path.resolve(reportPath), JSON.stringify(report, null, 2));
    if (process.env.PROSELAB_DESKTOP_SMOKE_SCREENSHOT) {
      const capture = await window.webContents.capturePage();
      await fs.writeFile(path.resolve(process.env.PROSELAB_DESKTOP_SMOKE_SCREENSHOT), capture.toPNG());
    }
    app.exitCode = report.ok ? 0 : 1;
    app.quit();
  }
}

async function start() {
  startupPhase = 'selecting_port';
  token = randomBytes(32).toString('hex');
  const port = await freePort();
  baseUrl = `http://127.0.0.1:${port}`;
  const userData = app.getPath('userData');
  vault = createVault({safeStorage, filename: path.join(userData, 'credentials.bin')});
  startupPhase = 'starting_backend';
  backend = startBackend(launchSpec({packaged: app.isPackaged, resourcesPath: process.resourcesPath,
    projectRoot: path.resolve(__dirname, '..'), userData, port, token}));
  startupPhase = 'waiting_for_backend';
  await waitHealthy(backend, baseUrl, token);
  startupPhase = 'restoring_credentials';
  if (await vault.exists()) {
    try {
      await restoreSavedCredentials();
    } catch { vaultMessage = 'Saved keys could not be restored. Re-enter them or forget saved keys.'; }
  }
  installHandlers();
  await createWindow();
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { if (window && !window.isDestroyed()) { window.restore(); window.focus(); } });
  app.whenReady().then(start).catch(async error => {
    await writeStartupDiagnostic(error);
    await stopBackend(backend);
    if (smoke) {
      const reportPath = process.env.PROSELAB_DESKTOP_SMOKE_REPORT;
      if (reportPath) await fs.writeFile(path.resolve(reportPath), JSON.stringify({ok: false, error: 'Desktop startup failed.'}));
      app.exit(1);
    } else {
      dialog.showErrorBox(`Could not open ${productName}`, 'The local service did not start. Your documents remain in the application data folder. A diagnostic containing startup phases and error codes, without keys or document text, was saved to:\n\n' + diagnosticPath);
      app.exit(1);
    }
  });
}
app.on('window-all-closed', () => app.quit());
process.on('SIGTERM', () => app.quit());
process.on('SIGINT', () => app.quit());
app.on('before-quit', event => {
  if (quitting) return;
  event.preventDefault();
  quitting = true;
  stopBackend(backend).finally(() => app.exit(app.exitCode || 0));
});
