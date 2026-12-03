'use strict';

const net = require('node:net');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {createHash} = require('node:crypto');
const {setTimeout: delay} = require('node:timers/promises');

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const port = server.address().port;
      server.close(error => error ? reject(error) : resolve(port));
    });
  });
}

function launchSpec({packaged, resourcesPath, projectRoot, userData, port, token, env = process.env}) {
  const childEnv = {};
  for (const key of ['PATH', 'HOME', 'TMPDIR', 'TEMP', 'TMP', 'LANG', 'LC_ALL', 'SYSTEMROOT']) {
    if (env[key]) childEnv[key] = env[key];
  }
  Object.assign(childEnv, {
    PYTHONUNBUFFERED: '1',
    HF_HUB_DISABLE_IMPLICIT_TOKEN: '1',
    HF_HUB_DISABLE_TELEMETRY: '1',
    DO_NOT_TRACK: '1',
    PROSELAB_AUTH_TOKEN: token,
    PROSELAB_PORT: String(port),
    PROSELAB_HOST: '127.0.0.1',
    PROSELAB_DATA_DIR: path.join(userData, 'data'),
    PROSELAB_FRONTEND_DIR: packaged ? path.join(resourcesPath, 'frontend') : path.join(projectRoot, 'frontend', 'dist'),
  });
  // Development override is a single executable path, never a shell command.
  const executable = !packaged && env.PROSELAB_BACKEND_EXECUTABLE;
  if (packaged || executable) return {
    command: executable || path.join(resourcesPath, 'backend', process.platform === 'win32' ? 'arche-writing-api.exe' : 'arche-writing-api'),
    args: [], cwd: packaged ? resourcesPath : projectRoot, env: childEnv,
  };
  return {command: env.PROSELAB_UV_EXECUTABLE || 'uv',
    args: ['run', '--project', path.join(projectRoot, 'backend'), 'python', '-m', 'prose_lab'],
    cwd: path.join(projectRoot, 'backend'), env: childEnv};
}

function startBackend(spec) {
  const child = spawn(spec.command, spec.args, {cwd: spec.cwd, env: spec.env,
    stdio: ['ignore', 'ignore', 'pipe'], windowsHide: true, shell: false});
  // Keep only allowlisted startup classifications, never raw exception output.
  const diagnostics = {stderrException: null, missingModule: null, nativeLibraryFailure: false};
  let stderrTail = '';
  child.stderr?.on('data', chunk => {
    stderrTail = (stderrTail + chunk.toString('utf8')).slice(-8192);
    const exception = stderrTail.match(/(?:^|\n)(ModuleNotFoundError|ImportError|PermissionError|FileNotFoundError|OSError|RuntimeError|ValueError|TypeError|sqlite3\.OperationalError):/g)?.at(-1);
    if (exception) diagnostics.stderrException = exception.trim().replace(/:$/, '');
    const missing = stderrTail.match(/No module named ['"]([A-Za-z0-9_.]{1,100})['"]/);
    if (missing) diagnostics.missingModule = missing[1];
    if (/Library not loaded:|code signature.*invalid|dyld\[/.test(stderrTail)) diagnostics.nativeLibraryFailure = true;
  });
  let launchError;
  child.once('error', error => { launchError = error; });
  return {child, diagnostics, get launchError() { return launchError; }};
}

async function waitHealthy(backend, baseUrl, token, deadlineMs = 45000) {
  const started = Date.now();
  const expectedInstance = createHash('sha256').update(token).digest('hex');
  while (Date.now() - started < deadlineMs) {
    if (backend.launchError) throw new Error('The backend could not start. Install uv for development or rebuild the packaged backend.');
    if (backend.child.exitCode !== null || backend.child.signalCode !== null) throw new Error('The backend exited during startup.');
    try {
      const health = await fetch(baseUrl + '/health', {signal: AbortSignal.timeout(1500), redirect: 'error'});
      const status = health.ok ? await health.json() : {};
      backend.diagnostics && Object.assign(backend.diagnostics, {healthStatus: health.status, instanceMatched: status.instance_id === expectedInstance});
      // Verify the child process before sending the bearer token or restoring keys.
      // A different process may have occupied the chosen port after reservation.
      if (status.ok && status.instance_id === expectedInstance) {
        const bootstrap = await fetch(baseUrl + '/api/bootstrap', {headers: {'X-Prose-Token': token}, signal: AbortSignal.timeout(2000), redirect: 'error'});
        if (backend.diagnostics) backend.diagnostics.bootstrapStatus = bootstrap.status;
        if (bootstrap.ok) return;
      }
    } catch { /* bounded startup wait */ }
    await delay(250);
  }
  throw new Error('The local service did not become ready within 45 seconds. Close the app and check the backend installation.');
}

async function stopBackend(backend) {
  const child = backend?.child;
  if (!child || child.exitCode !== null || child.signalCode !== null || !child.pid) return;
  child.kill('SIGTERM');
  await Promise.race([new Promise(resolve => child.once('exit', resolve)), delay(4000)]);
  if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
}

module.exports = {freePort, launchSpec, startBackend, waitHealthy, stopBackend};
