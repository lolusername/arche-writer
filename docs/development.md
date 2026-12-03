# Run Arche-writing from source

Most people can use the [ready-to-use downloads](../README.md#download-the-app). These instructions are for working on the code.

## Run the browser edition

Use Python 3.11 or later and uv for the backend. The pinned frontend tooling accepts Node.js 20.19 or later in the 20.x series, or Node.js 22.12 or later. Use Node.js 22.12 or later if you also plan to run Electron. From the repository root, run the following commands. [uv installation guide](https://docs.astral.sh/uv/)

```sh
cd frontend
npm ci
npm run build
cd ..
uv run python scripts/start-web.py
```

The launcher opens the editor in your browser and serves it on `127.0.0.1` with a per-launch access token. Keep the terminal open while working. Press Ctrl+C to stop the service. On a supported Apple Silicon Mac, add `--with-mlx` to install the local inference dependencies. Select an existing local model folder in writing settings or download the weights separately.

To keep existing documents, downloaded models, and saved keys available across upgrades, the app keeps its original storage folders. The development browser service defaults to `~/.local/share/prose-lab`. The Mac desktop edition uses `~/Library/Application Support/Prose Lab/data`. The launcher accepts `--data-dir` for an isolated workspace. Run only one service against a given data directory at a time.

## Run the checks

```sh
uv run --project backend pytest backend/tests scripts/portable/test_open_workspace.py
cd frontend
npm ci
npm test
npm run build
npm run test:ui
cd ../desktop
npm ci
npm test
```

The headless browser tests use Google Chrome. On systems where it is installed outside the default macOS location, set `CHROME_BIN` to its executable path. Provider responses in the automated tests use fixtures. The [validation report](validation.md) distinguishes those checks from live runs.

## Package the application

Follow the [desktop build guide](../desktop/README.md#build-for-apple-silicon) to build the runtime, Mac disk image, and Mac ZIP. Build the production frontend before producing the portable editions. From the repository root, use the following commands. The Debian builder needs `dpkg-deb` or Docker.

```sh
uv run --no-project --python 3.13 scripts/portable/build_windows.py
uv run --no-project --python 3.13 scripts/portable/build_linux.py amd64
uv run --no-project --python 3.13 scripts/portable/build_linux.py arm64
uv run --no-project --python 3.13 scripts/portable/build_share.py
```

The desktop build writes the Mac disk image and ZIP to `desktop/dist`. The commands above write the Windows ZIP, two Debian packages, and sharing kit to `build/portable`. Extract the kit and open **Start here.html**. Recipients connect their own provider accounts. Model weights are a separate download.

Each installer and the sharing kit include the frontend license notices. The release also includes SHA-256 checksums for verifying the downloaded files. [Ready-to-use downloads](../README.md#download-the-app)

## Integration details

Settings accepts an OpenAI-compatible writer URL, model identifier, and optional key. HTTP is supported for `localhost`, `127.0.0.1`, and `[::1]`. Remote endpoints require HTTPS. The built-in Hemmingway preset uses `https://hemmingway.io/v1` and `hemmingway-1.5`. Connecting Pangram checks account access. Saving a writer key associates it with its endpoint. The first approved writing request exercises that provider. Keys for the browser edition last for the service session. The Mac desktop can remember Pangram and writer keys through OS-backed encryption. Optional factual-review keys last for the current session in both editions.

See the [API contract](api-contract.md) for cost reservations, exact-text scan caching, approval and interrupted-job recovery. The [interface decisions](ui-simplification.md) explain the first-use workflow and which controls appear for each action. The [provider research](provider-research.md) and [commercial plan](commercial-plan.md) record the model license and assumptions behind the proposed hosted edition.
