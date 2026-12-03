# Run Text rewrite from source

Most people can use the [ready-to-use downloads](../README.md#download-the-app). These instructions are for working on the code.

## Run the browser edition

Install Python 3.11 or later, [uv](https://docs.astral.sh/uv/), and Node.js with npm. Run the following from the repository root.

```sh
cd frontend
npm ci
npm run build
cd ..
uv run python scripts/start-web.py
```

The launcher opens the editor in your browser and serves it on `127.0.0.1` with a per-launch access token. Keep the terminal open while working. Press Ctrl+C to stop the service. On Apple Silicon, add `--with-mlx` to the launcher command to enable the local inference runtime. A separate model download is required for local writing.

The development browser service defaults to `~/.local/share/prose-lab`. The Mac desktop edition uses `~/Library/Application Support/Prose Lab/data`. The launcher accepts `--data-dir` for an isolated workspace. Run only one service against a given data directory at a time.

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

Follow the [desktop build guide](../desktop/README.md#build-for-apple-silicon) to build the bundled runtime and Apple Silicon app ZIP. Build the production frontend before producing the portable editions. From the repository root, use the following commands. The Debian builder needs `dpkg-deb` or Docker.

```sh
uv run --no-project --python 3.13 scripts/portable/build_windows.py
uv run --no-project --python 3.13 scripts/portable/build_linux.py amd64
uv run --no-project --python 3.13 scripts/portable/build_linux.py arm64
uv run --no-project --python 3.13 scripts/portable/build_share.py
```

The Mac ZIP is written to `desktop/dist`. The Windows ZIP, two Debian packages, and all-platform sharing kit are written to `build/portable`. The kit opens with a local **Start here.html** guide. Each recipient connects their own provider accounts. Model weights download separately.

## Integration details

Settings accepts an OpenAI-compatible writer URL, model identifier, and optional key. HTTP is supported for loopback addresses. Remote endpoints require HTTPS. The built-in Hemmingway preset uses `https://hemmingway.io/v1` and `hemmingway-1.5`. Browser credentials stay in service memory. The desktop can remember Pangram and writer keys through OS-backed encryption. Optional factual-review keys last for the current session.

See the [API contract](api-contract.md) for cost reservations, exact-text scan caching, approval and interrupted-job recovery. The [interface decisions](ui-simplification.md) explain the first-use workflow and which controls appear for each action. The [provider research](provider-research.md) and [commercial plan](commercial-plan.md) record the model license and assumptions behind the proposed hosted edition.
