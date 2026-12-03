# Arche-writing for Mac

Electron wraps the same Vue frontend and FastAPI backend as the local web application. Each launch creates a random authentication token and an ephemeral loopback port. No provider keys or course documents are bundled. Model weights are a separate download.

Finder, the app window, and the Mac application menu display **Arche-writing**. For upgrades, the app uses its original bundle identifier, profile folder, and Keychain identity. Electron 45 uses the internal app name to find keys saved by earlier versions. [Electron 45.4.1 source](https://github.com/electron/electron/blob/v45.4.1/shell/browser/electron_browser_main_parts.cc#L615-L657) · [Electron app name documentation](https://www.electronjs.org/docs/latest/api/app#appsetname-name)

Before sending the token in the `X-Prose-Token` header or restoring saved keys, the wrapper checks the health response's `instance_id` against SHA-256 of its launch secret. This prevents accidentally trusting an unrelated listener that occupied the port during startup.

## Development

Use Node.js 22.12 or later. Build the frontend first, then run the following commands from the `desktop` directory.

```sh
npm ci
npm test
npm start
```

The default backend command is `uv run --project ../backend python -m prose_lab`. `PROSELAB_UV_EXECUTABLE` can name uv's absolute path. A development-only `PROSELAB_BACKEND_EXECUTABLE` can name a prebuilt backend executable. These values are never evaluated as shell commands. Production always launches the bundled executable.

## Build for Apple Silicon

The current locked MLX wheel requires **macOS 26.2 or later** (its native library's Mach-O minimum version), and the desktop artifact is arm64 only. This has been tested on macOS 26.5.2. Supporting older macOS versions requires testing a compatible runtime; generic upstream minimums do not establish compatibility for this wheel.

From the repository root:

```sh
uv run python scripts/build-backend.py --with-mlx
cd frontend
npm ci
npm run build
cd ../desktop
npm ci
npm test
npm run dist
```

The backend executable and its `_internal` runtime are copied into `Resources/backend`; frontend output is copied into `Resources/frontend`. The app includes MLX inference libraries when built with `--with-mlx`, but never the approximately 15 GB model weights. The Mac build uses an ad hoc signature to seal the app and its bundled code. Gatekeeper can prompt when a recipient first opens it. Distribution with an Apple-verified developer identity requires a Developer ID Application certificate and notarization.

From the `desktop` directory, `npm run dist` creates `dist/mac-arm64/Arche-writing.app`, a disk image such as `dist/Arche-writing-0.1.6-mac-arm64.dmg`, and a ZIP. Open the disk image and drag **Arche-writing** onto **Applications**. The app includes the frontend license notices. When upgrading, save any open draft and quit the previous version first. [Release downloads](../README.md#download-the-app)

The build uses the committed uv lockfile, places `mlx.metallib` beside both MLX dylib locations, and runs a frozen `--doctor` native-operation check before succeeding. A runtime manifest records source/lockfile hashes and versions. The source copy also lets an explicitly selected external Python environment import the worker; that environment still needs its own dependencies. `npm run icon` regenerates the app icon from its SVG.

## Renderer bridge

The sandboxed preload exposes only `window.proseDesktop`:

- `bootstrap()` → `{baseUrl, token}` for authenticated local requests.
- `credentialsStatus()` returns `{available, saved:{pangram_key,writer_key}, message?}`. The saved indicators are booleans. The `available` field describes platform/API support. The vault checks whether encryption is available when it reads or writes a key.
- `saveCredentials({pangram_key?,writer_key?,writer_base_url?})` asks the local service to accept the credentials before updating the encrypted vault. Pangram keys undergo a live account check. Writer keys undergo local validation and are bound to a specific endpoint. Their first approved writing request tests provider access. Call this method when the user elects to remember the keys. If the service rejects an update, the existing vault stays intact. If the service accepts it but persistence fails, the result reports `connected: true` and `remembered: false`.
- `restoreCredentials()` → reload saved keys into server memory; returns booleans, never secrets. Startup already attempts this if a vault exists.
- `forgetCredentials()` → remove encrypted keys and clear server memory.
- `openExternal(url)` → only allowlisted official HTTPS documentation, in the user's browser.

Credentials are encrypted with Electron's asynchronous OS-backed `safeStorage` under application user data, with mode 0600. Only macOS and Windows providers are supported here; unavailable storage fails explicitly, with session-only entry still possible. No plaintext fallback exists. An unsigned macOS build may prompt for Keychain access again after an update. Keys never return to the renderer, except the key the user is currently typing. No secret is written to logs or localStorage.

The macOS profile is explicitly `~/Library/Application Support/Prose Lab`: `credentials.bin` holds optional encrypted keys, and `data/settings.json` holds nonsecret writer settings. If no vault file exists, startup does not restore credentials or contact provider APIs. Existing local model weights can be selected by absolute path without copying them into the app or profile.

`startup-diagnostic.json` records the latest startup phase, process exit/status codes, and allowlisted exception classifications. It never records raw stderr, keys, or document text. Existing models in macOS-protected folders may trigger a folder-permission prompt; the app's own `data/models` directory avoids that dependency. A local APFS clone can reuse existing model assets there without downloading them again.

On quit, the app terminates only its own backend process. Backend worker cleanup belongs to the service. Navigation, child windows, permissions, embedded frames, and renderer network requests outside the local service are blocked. Document links do not open an arbitrary URL through Electron APIs.

## Developer ID release

Arche-writing 0.1.6 uses an ad hoc signature. Apple has not notarized this release. For a Developer ID build, install a valid Developer ID Application signing identity and configure notarization credentials supported by electron-builder. From this directory, `node scripts/build-notarized.cjs --preflight` checks for the local identity and credential configuration. Running the command without `--preflight` attempts signing and submission to Apple. It checks the signature, ticket, and Gatekeeper assessment before reporting success. The output goes to `dist/notarized/`.

## No-spend smoke check

Set `PROSELAB_DESKTOP_SMOKE=1`, `PROSELAB_DESKTOP_USER_DATA` to a new temporary directory, and `PROSELAB_DESKTOP_SMOKE_REPORT` to an output JSON path. Run Electron or the packaged binary. It loads the real UI, checks authentication and Node isolation, enters sample text, and checks the default action and alternatives. The report records pass/fail flags, the unauthenticated HTTP status, interface labels, and a text length. Optional `PROSELAB_DESKTOP_SMOKE_SCREENSHOT` saves the rendered window. This check submits no scan or generation requests.

Upstream references: [Electron security](https://www.electronjs.org/docs/latest/tutorial/security), [safeStorage](https://www.electronjs.org/docs/latest/api/safe-storage), [PyInstaller](https://pyinstaller.org/en/stable/usage.html).
