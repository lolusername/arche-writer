# arche-writer for Mac

**To install the app**, download the Mac disk image, open it and drag **arche-writer** into **Applications**. You need a Mac with an M-series chip and macOS 26.2 or later. Save any open draft and quit the previous version before upgrading. [Download and first-launch help](../README.md#download-the-app)

The Mac app displays the same editor as the browser edition. It bundles the editor, its local service and the libraries for on-device writing. If you choose on-device writing, select an existing model folder or download the model separately. The model weights are about 15 GB. [Choose a writer](../README.md#2-choose-a-writer-if-you-want-rewrites)

## Documents and keys

The app keeps its original profile at `~/Library/Application Support/Prose Lab` so an upgrade can reopen earlier work. Finder, the window and the application menu display **arche-writer**. The bundle identifier remains `studio.proselab.desktop`, and Electron uses the internal name `Prose Lab` to find existing Keychain entries. [Electron application names](https://www.electronjs.org/docs/latest/api/app#appsetname-name) · [Keychain naming in Electron 45](https://github.com/electron/electron/blob/v45.4.1/shell/browser/electron_browser_main_parts.cc#L615-L657)

| In the profile folder | What it contains |
| --- | --- |
| `data/prose-lab.sqlite` | Saved documents, versions and results |
| `data/settings.json` | Writer settings such as the model location or hosted endpoint |
| `data/models/` | Weights downloaded by the app. An existing model can also be selected by its absolute path. |
| `credentials.bin` | Keys you chose to remember, encrypted with the operating system’s `safeStorage` facility |
| `startup-diagnostic.json` | The latest startup phase and process status, with an error classification when available |

Pangram and online writer keys have separate **Remember** controls. When you replace a Pangram key, the service checks access before saving it. A saved writer key belongs to its configured endpoint. The first approved writing request tests the writer connection. Optional factual-review keys last for the session. macOS may ask for Keychain permission again after an update. [Electron secure storage](https://www.electronjs.org/docs/latest/api/safe-storage)

## Run the desktop app from source

Install uv and Node.js 22.12 or later. From the repository root, build the editor, install the desktop dependencies and launch the wrapper.

```sh
cd frontend
npm ci
npm run build
cd ../desktop
npm ci
npm test
npm start
```

During development, Electron uses uv to run `python -m prose_lab` from the backend project. You can set `PROSELAB_UV_EXECUTABLE` to uv’s absolute path or `PROSELAB_BACKEND_EXECUTABLE` to a prebuilt service executable. Installed copies start the service bundled inside the app.

To run the browser workflow tests, open the `frontend` directory, run `npx playwright install chromium` once, then run `npm run test:ui`. If you already have Chrome installed, you can set `CHROME_BIN` to its executable path.

## Build for Apple Silicon

On an Apple Silicon Mac, run the following from the repository root. The locked MLX library sets the macOS 26.2 minimum. The build checks this requirement and performs a small Metal calculation using the packaged Python service.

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

The output includes `desktop/dist/mac-arm64/arche-writer.app`, `desktop/dist/arche-writer-0.1.12-mac-arm64.dmg` and a Mac ZIP. Inside the app, `Contents/Resources/backend` contains the service and `runtime-build.json`, which records the runtime versions and source hashes. `Contents/Resources/frontend` contains the editor. Third-party notices accompany them. [Download the installers and sharing kit](../README.md#download-the-app)

### Test the packaged app

From the `desktop` directory, run the packaged smoke test after building.

```sh
npm run smoke:packaged
```

The test starts the actual app with a temporary profile and a hidden window. It enters sample text, opens the action chooser and checks that the local service requires authentication. It writes a report and screenshot to `desktop/dist/smoke-packaged/`. It makes no writing or detector requests. To check the actual model with passages that change meaning, use the separate regression runner. [Model check script](../qa/check-fidelity.py)

### Sign a release

The standard Mac build has an ad hoc signature and Apple has not notarized it. With a Developer ID Application certificate and notarization credentials configured, run `node scripts/build-notarized.cjs --preflight` in `desktop` to check the setup. Running the same command without `--preflight` submits the signing build for notarization and checks the resulting signature, ticket and Gatekeeper assessment. Its output goes to `desktop/dist/notarized/`. [Release signing script](scripts/build-notarized.cjs)

## How the editor reaches the service

Each launch starts a local service on an available loopback port. The wrapper checks that the service’s health response contains the SHA-256 hash of its launch secret before sending its private access token or restoring remembered keys. Quitting closes the service it started. The sandboxed editor has access to the following bridge methods. [Preload bridge](preload.cjs) · [Electron security](https://www.electronjs.org/docs/latest/tutorial/security)

| Method on `window.proseDesktop` | Purpose |
| --- | --- |
| `bootstrap()` | Provides the local address and launch token for authenticated requests |
| `credentialsStatus()` | Reports whether persistence is supported and which types of key are saved |
| `saveCredentials(fields)` | Asks the service to accept the key, then updates encrypted storage. A storage failure can leave the key connected for the session. |
| `restoreCredentials()` | Restores remembered keys to the service and returns their status |
| `forgetCredentials()` | Clears remembered keys and credentials held by the service |
| `openExternal(url)` | Opens approved HTTPS documentation links in the system browser |
