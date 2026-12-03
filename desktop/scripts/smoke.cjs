'use strict';

const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {spawn} = require('node:child_process');

async function main() {
  const desktop = path.resolve(__dirname, '..');
  const packaged = process.argv.includes('--packaged');
  const reportDir = path.join(desktop, 'dist', packaged ? 'smoke-packaged' : 'smoke-development');
  await fs.mkdir(reportDir, {recursive: true});
  const userData = await fs.mkdtemp(path.join(os.tmpdir(), 'prose-lab-smoke-'));
  const reportPath = path.join(reportDir, 'report.json');
  await fs.rm(reportPath, {force: true});
  const productName = require('../package.json').build.productName;
  const executable = packaged ? path.join(desktop, 'dist', 'mac-arm64', productName + '.app', 'Contents', 'MacOS', productName) : require('electron');
  const env = {...process.env, PROSELAB_DESKTOP_SMOKE: '1', PROSELAB_DESKTOP_USER_DATA: userData,
    PROSELAB_DESKTOP_SMOKE_REPORT: reportPath, PROSELAB_DESKTOP_SMOKE_SCREENSHOT: path.join(reportDir, 'window.png')};
  delete env.ELECTRON_RUN_AS_NODE;
  const child = spawn(executable, packaged ? [] : [desktop], {cwd: desktop, env, stdio: ['ignore', 'ignore', 'ignore'], shell: false});
  const timeout = setTimeout(() => child.kill('SIGTERM'), 60000);
  try {
    const code = await new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('exit', resolve);
    });
    const report = JSON.parse(await fs.readFile(reportPath, 'utf8'));
    console.log(JSON.stringify(report, null, 2));
    console.log(`Report: ${reportPath}`);
    if (code !== 0 || !report.ok) process.exitCode = 1;
  } finally {
    clearTimeout(timeout);
    await fs.rm(userData, {recursive: true, force: true});
  }
}

main().catch(() => { console.error('Desktop smoke failed. Check the bundled backend and frontend build.'); process.exitCode = 1; });
