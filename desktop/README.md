# Text rewriting desktop application

Electron wraps the same Vue frontend and FastAPI backend as the local web application. Each launch creates a random authentication token and an ephemeral loopback port. No provider keys or course documents are bundled. Model weights are a separate download.

The application is displayed as **Text rewrite**, with the window title **Rewrite and check** and a plain document icon. Decorative branding has been removed. The old `Prose Lab` internal application name, bundle identifier, and profile folder deliberately remain: Electron 45 uses its internal app name to derive the macOS Keychain service and account. Renaming that identity could disconnect saved encrypted keys. The explicit native menu labels and package display name do not change that identity. [Electron 45.4.1 source](https://github.com/electron/electron/blob/v45.4.1/shell/browser/electron_browser_main_parts.cc#L615-L657) · [app.setName documentation](https://www.electronjs.org/docs/latest/api/app#appsetname-name).

Before sending the bearer token or restoring saved keys, the wrapper checks the health response's `instance_id` against SHA-256 of its launch secret. This prevents accidentally trusting an unrelated listener that occupied the port during startup.

## Development

Build the frontend first, then run from this directory:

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

The current build outputs `dist/mac-arm64/Text rewrite.app` and `dist/Text-Rewrite-0.1.5-mac-arm64.zip`. Keep the same user profile when replacing the prior application, and save any open draft before restarting it.

The build uses the committed uv lockfile, places `mlx.metallib` beside both MLX dylib locations, and runs a frozen `--doctor` native-operation check before succeeding. A runtime manifest records source/lockfile hashes and versions. The source copy also lets an explicitly selected external Python environment import the worker; that environment still needs its own dependencies. `npm run icon` regenerates the app icon from its SVG.

## Renderer bridge

The sandboxed preload exposes only `window.proseDesktop`:

- `bootstrap()` → `{baseUrl, token}` for authenticated local requests.
- `credentialsStatus()` → `{available, saved:{pangram_key,writer_key}, message?}`; all key indicators are booleans.
- `saveCredentials({pangram_key?,writer_key?,writer_base_url?})` → verify the newly supplied keys with the service before encrypted persistence. Call only when the user elects to remember keys. Failed verification preserves the previous vault byte for byte. If connection succeeds but persistence fails, the result reports `connected: true`, `remembered: false`, and a message explaining that only the current session is connected.
- `restoreCredentials()` → reload saved keys into server memory; returns booleans, never secrets. Startup already attempts this if a vault exists.
- `forgetCredentials()` → remove encrypted keys and clear server memory.
- `openExternal(url)` → only allowlisted official HTTPS documentation, in the user's browser.

Credentials are encrypted with Electron's asynchronous OS-backed `safeStorage` under application user data, with mode 0600. Only macOS and Windows providers are supported here; unavailable storage fails explicitly, with session-only entry still possible. No plaintext fallback exists. An unsigned macOS build may prompt for Keychain access again after an update. Keys never return to the renderer, except the key the user is currently typing. No secret is written to logs or localStorage.

The macOS profile is explicitly `~/Library/Application Support/Prose Lab`: `credentials.bin` holds optional encrypted keys, and `data/settings.json` holds nonsecret writer settings. If no vault file exists, startup does not restore credentials or contact provider APIs. Existing local model weights can be selected by absolute path without copying them into the app or profile.

`startup-diagnostic.json` records the latest startup phase, process exit/status codes, and allowlisted exception classifications. It never records raw stderr, keys, or document text. Existing models in macOS-protected folders may trigger a folder-permission prompt; the app's own `data/models` directory avoids that dependency. A local APFS clone can reuse existing model assets there without downloading them again.

On quit, the app terminates only its own backend process. Backend worker cleanup belongs to the service. Navigation, child windows, permissions, embedded frames, and renderer network requests outside the local service are blocked. Document links do not open an arbitrary URL through Electron APIs.

## Developer ID release

The private build uses an ad hoc signature. For an Apple-notarized build, install a valid Developer ID Application signing identity and configure a notarization credential method supported by electron-builder. From this directory, `node scripts/build-notarized.cjs --preflight` checks the local configuration. Running the same command without `--preflight` signs the build, submits the app to Apple, and checks the ticket and Gatekeeper assessment before identifying the release as verified. The output goes to `dist/notarized/`. The 0.1.2 sharing kit was built locally with the ad hoc identity.

## No-spend smoke check

Set `PROSELAB_DESKTOP_SMOKE=1`, `PROSELAB_DESKTOP_USER_DATA` to a new temporary directory, and `PROSELAB_DESKTOP_SMOKE_REPORT` to an output JSON path. Run Electron or the packaged binary. It loads the real UI, checks preload/bootstrap/authentication and Node isolation, records only nonsecret booleans, then exits. Optional `PROSELAB_DESKTOP_SMOKE_SCREENSHOT` saves the rendered window. It never scans or generates text.

Upstream references: [Electron security](https://www.electronjs.org/docs/latest/tutorial/security), [safeStorage](https://www.electronjs.org/docs/latest/api/safe-storage), [PyInstaller](https://pyinstaller.org/en/stable/usage.html).
