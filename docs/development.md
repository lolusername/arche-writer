# Run arche-writer from source

This guide is for people changing the code. To use the app, download the edition for your computer. [Install arche-writer](../README.md#download-the-app)

## Start the browser edition

Install uv for Python and Node.js with npm. The backend requires Python 3.11 or later. Node.js 22.12 or later works for both the frontend and the Mac desktop wrapper. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

From the repository root, build the editor and open it in your browser.

```sh
cd frontend
npm ci
npm run build
cd ..
uv run python scripts/start-web.py
```

Keep the terminal open. Press Ctrl+C to stop. The launcher serves the editor on your computer and gives each launch its own access token. Use `--no-open` to print the private launch address, or `--data-dir PATH` to choose a separate folder for documents and settings. Run one service per data folder. The default for this source launcher is `~/.local/share/prose-lab`.

On a supported Apple Silicon Mac, start the launcher with `--with-mlx` to install the libraries for on-device rewriting. Then select your existing model folder in writing settings or use the app’s model download. The frontend build and model download are separate steps. [Mac requirements](../desktop/README.md#build-for-apple-silicon)

## Check a change before packaging it

From the repository root, run the backend and portable-launcher tests, followed by the frontend and Electron tests.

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

The browser tests use headless Google Chrome. Set `CHROME_BIN` to the Chrome executable if it is installed outside the default macOS location. The automated provider tests use simulated replies. They exercise approvals and how the app handles a response. [Recorded validation](validation.md)

### Check the actual writing model

On an Apple Silicon Mac with the Hemmingway model already installed, run one comparison of an original passage and a proposed rewrite. Replace the example path with the actual model folder.

```sh
uv run --project backend --extra mlx python qa/check-fidelity.py --model "/path/to/installed/model" --case competition
```

The competition case asks whether a rewrite has turned a broad question about value into a narrower claim about costs and benefits. Omit `--case competition` to run the full set. Each output line gives the original, the proposed rewrite, the reviewer’s result and the assessment. Read any correction marked `inspect correction` alongside the original. The runner exercises the on-device reviewer with prepared drafts and makes zero Pangram requests. [Cases and reference corrections](../qa/fidelity-cases.json) · [Runner](../qa/check-fidelity.py)

## Connect a writing service or detector

**Pangram.** Connecting a key checks access to the account. Each detector run has its own cost preview and approval.

**Online writing.** The Hemmingway preset uses `https://hemmingway.io/v1` and model `hemmingway-1.5`. For a custom OpenAI-compatible service, enter its endpoint, model name and, if required, its key. A loopback endpoint can use HTTP. Remote endpoints require HTTPS. A writer key belongs to the endpoint where it was entered. The first approved writing request tests provider access.

A hosted writer can bill for both rewriting and reviewing the result. Longer changed drafts can receive additional checks that compare changed passages against their source. The preview states the maximum number of source comparisons per writing attempt. After a blocked automatic draft, the app can use exact source passages to repair a few identified changes or try a different full rewrite. A repaired draft gets its own review. Starting another automatic job on the same document and source advances the writer’s saved seed. [How the workflow works](ui-simplification.md) · [API contract and spending limits](api-contract.md)

**Key storage.** Browser editions keep keys for the current service session. The Mac app has separate opt-ins to remember the Pangram key and a writer key using the operating system’s encryption. Optional factual-review keys last for the session. [Mac profile and storage](../desktop/README.md#documents-and-keys)

## Build the installers

First build the production frontend as described above. The Mac build also creates the disk image that the sharing kit expects. [Mac packaging instructions](../desktop/README.md#build-for-apple-silicon)

From the repository root, build the portable editions. The Debian builder needs `dpkg-deb` or Docker.

```sh
uv run --no-project --python 3.13 scripts/portable/build_windows.py
uv run --no-project --python 3.13 scripts/portable/build_linux.py amd64
uv run --no-project --python 3.13 scripts/portable/build_linux.py arm64
uv run --no-project --python 3.13 scripts/portable/build_share.py
```

The Mac artifacts go to `desktop/dist`. The portable artifacts go to `build/portable`. Extract the sharing kit and open **Start here.html** for its offline guide and four installers. The packages include license notices. The release also provides a SHA-256 checksum for each download. [Downloads](../README.md#download-the-app) · [Provider terms and licensing](provider-research.md) · [Proposed hosted edition](commercial-plan.md)
