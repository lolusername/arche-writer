'use strict';

const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { Arch, Platform, build } = require('electron-builder');
const { build: base, productName } = require('../package.json');

async function main() {
  const preflight = process.argv.includes('--preflight');
  const list = execFileSync('security', ['find-identity', '-v', '-p', 'codesigning'], { encoding: 'utf8' });
  const identities = [...list.matchAll(/\b([A-F0-9]{40})\s+"Developer ID Application:/gi)].map(match => match[1]);
  const selected = process.env.ARCHE_WRITER_SIGNING_SHA1 || process.env.ARCHE_WRITING_SIGNING_SHA1 ||
    process.env.TEXT_REWRITE_SIGNING_SHA1 || (identities.length === 1 ? identities[0] : '');
  if (!identities.includes(selected)) {
    throw new Error(identities.length > 1
      ? 'Select the Developer ID Application identity using ARCHE_WRITER_SIGNING_SHA1.'
      : 'A valid Developer ID Application signing identity is required.');
  }
  const configured = process.env.APPLE_KEYCHAIN_PROFILE ||
    (process.env.APPLE_ID && process.env.APPLE_APP_SPECIFIC_PASSWORD && process.env.APPLE_TEAM_ID) ||
    (process.env.APPLE_API_KEY && process.env.APPLE_API_KEY_ID && process.env.APPLE_API_ISSUER);
  if (!configured) throw new Error('Configure notarization credentials for electron-builder before submitting.');
  if (preflight) {
    console.log('Signing identity and notarization configuration are present. No submission made.');
    return;
  }
  const projectDir = path.resolve(__dirname, '..');
  const output = path.join(projectDir, 'dist', 'notarized');
  await build({
    projectDir, targets: Platform.MAC.createTarget('zip', Arch.arm64), publish: 'never',
    config: { ...base, directories: { ...base.directories, output }, forceCodeSigning: true,
      mac: { ...base.mac, identity: selected, hardenedRuntime: true, preAutoEntitlements: true, notarize: true } },
  });
  const app = path.join(output, 'mac-arm64', productName + '.app');
  for (const [tool, args] of [
    ['codesign', ['--verify', '--deep', '--strict', app]],
    ['xcrun', ['stapler', 'validate', app]],
    ['spctl', ['--assess', '--type', 'execute', app]],
  ]) execFileSync(tool, args, { stdio: 'inherit' });
  console.log('Developer ID, notarization ticket and local Gatekeeper assessment verified.');
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
