# Operation and reproduction

## Local setup

Use an empty folder for runtime state. The default is `.runtime`. Set `CT_HOME` in the shell to move the Python environment, keys, downloads and model store. The two benchmark commands must use the same runtime. The pinned platform used for the experiment is Apple Silicon, Python 3.13 and Docker Desktop. Other systems, including Linux CPU builds, remain unverified.

```sh
make setup
make audit
make test
make graph
make workflow RUN=benchmark/results/review-audit
make start
```

The startup sequence creates a random graph credential at mode 0600. Docker Compose initializes a named volume for the non-root database user. The host exposes Bolt only on loopback. Model integrity is checked before loading. A failed digest, missing graph or missing dependency should be diagnosed rather than bypassed. A graph outage blocks new review decisions. Claim checks do not fall back to a hosted provider.

All browser assets are local. Install Playwright for the optional browser suite and use a local Chrome installation. The Python test suite needs no browser. In a second terminal, with the app running, run the following.

```sh
npm install --no-save --package-lock=false playwright
make browser
```

The full public standard is a pinned operator download verified by `make terms`. The public service indexes the source on the first claim, separately from the Calpine excerpt graph. The two indexes share local model weights and one inference worker. They never ingest visitor-supplied text as a new source. A full NDA comparison runs three separate model calls on the same worker in vector, hybrid and graph order. The public timings come from each engine call. They exclude setup, network time and the other calls. This interactive example has no gold label and does not contribute to the benchmark. `make outage` creates a fresh, isolated app and graph on 8036 and 17692, checks failure and recovery, then removes only its disposable project.

Use `make responsiveness` on a test machine with ports 8037 and 17693 free to exercise concurrent status and revocation against a warmed local model. The claim processor is separate from the web event loop. Closing a session withholds any pending answer. Already running native work can finish, and further inference is refused until it exits.

The browser suite captures public examples under ignored `.local/`. It follows the anonymous preview to a specific request at 320, 390, 768, 820, 1024 and 1440 pixels. It also exercises the actual model, notice replays, proof scoping, a 24-request batch, the print layout, a stale handoff and a delayed-response race. Keep these browser exercises local. The full workflow uses disposable sessions on 127.0.0.1. Use `CT_SKIP_MODEL=1` only for a limited UI pass. To re-record the launch cut install FFmpeg with libx264. Run `node media/capture.cjs` followed by `node media/launch.cjs`. For the offline presenter, run `CT_PREVIEW=.local CT_SCREEN_TRACK=1 node media/studio.cjs benchmark/results/official-01` after the complete browser and benchmark runs. Open the resulting `output/video/Record-walkthrough.html` locally. Camera and microphone access require the presenter's consent. No automatic publishing or generated speech.

## Temporary public preview

Run the following in separate terminals. Only the gateway on 8032 is intended for the tunnel. Do not forward the development app, graph, source directory or benchmark process.

```sh
make edge
cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8032
```

The loopback gateway accepts the Cloudflare HTTPS and client-address headers, sets secure cookies and limits new sessions and writes. The gateway assumes local processes are trusted and that the tunnel sets those headers. Do not put it behind an arbitrary untrusted proxy. One web worker owns the in-memory reviews. The session cap is 100 and an active model check may return a busy response to the next visitor. The three application modes use separate graph stores and tokens. Sharing a physical laptop can affect latency. Public HTTPS traffic traverses the tunnel provider. Anonymous visitors must only enter fictional information.

[Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) provide temporary addresses with no uptime guarantee. Keep the application, tunnel, Docker engine and host awake for the demonstration. Stop the tunnel first, then the edge process. Stop just the demo database with `CT_HOME="$PWD/.runtime/demo" CT_GRAPH_PORT=17689 docker compose -p clausetrace-public stop` when using the default runtime. Never delete a shared Docker volume or reuse an evaluation store for a customer. A permanent deployment needs a dedicated supported host and a named HTTPS route.

## Experiment

`make eval` builds a fresh graph namespace for each agreement. There are no reused answer or retrieval results. The pinned model files and graph image can be reused after verification. Each run writes a new directory. Keep the raw run local for exact replay. An independent observer can re-run the experiment from the pins and compare their own results. Times will differ.

The [current comparison](../benchmark/evidence/README.md) uses the fixed checklist reader and an isolated graph on port 17694. Run `make evidence-replay RUN=path/to/run` to verify the full ledger offline.

In addition to the first official report, `make eval-original` invokes the separate workflow check against the public fixture in the local development graph. `workflow.json` compares change selection to recomputing each decision with the same rules. The totals count directed comparisons over subsets, including identical starting and ending states. They do not establish legal correctness, a time saving, or improvements on unseen documents. The checker counts unchanged requests selected for re-evaluation as well as missed changes.

The site and runner share code and model files but have no API route between them. Raw evaluation inputs, gold answers, prediction rows and local diagnostics are not web assets. Grant the runner no private workspaces.

## Inspect or release a completed run

```sh
make inspect RUN=benchmark/results/official-01
make stage RUN=benchmark/results/official-01
```

`inspect-local.html` in the run directory is a local-only audit. It contains the original document text and annotations. Filter by disagreements, graph wins, graph losses, added graph evidence or failures. Expand the path to see span numbers, offsets and specific graph relationships. Source passages appear as text and the viewer loads offline. Never serve the run directory or add the generated viewer to the source package.

`make stage` replays the frozen test ledger, checks split, IDs and completeness, and writes the small public-safe report to `benchmark/official`. It refuses to replace an existing, different report. Use a separate checkout for another result. `make package` uses an allowlist and writes a ZIP in `release/`. Extract it and run `make audit test` before sharing. Publishing the ZIP or committing to a remote is a separate action.

## Website results

The Benchmark link opens `/assets/study/index.html`. The static page shows the comparison protocol before a report exists. `make stage RUN=...` replays a full official result and renders its checked aggregates. Starting the web app also renders the page from any staged report. Run `make scorecard` to rebuild this view. The generated HTML is ignored. The page shows no per-question records or gold labels and gives the web process no route to the runner.

## Optional local review exercises

Use a disposable public-example server for browser and preview runs. Replace 8031 with that server's port. Use the same Playwright install as the browser suite. The first step downloads Playwright browser builds for the test environment. The compatibility check uses local Chrome plus the two downloaded engines. Its small-screen WebKit mode is an emulation.

```sh
npx playwright install webkit firefox
make compatibility PORT=8031
make preview-lab PORT=8031
make team-lab
```

The menu profile runs 201 in-process samples per size, then 31 local HTTP requests after four warmups. It checks that the same two Oak requests move in the closing scenario. It profiles the checked-out code. Comparing to a prior version requires the corresponding prior application and menu implementation. The team exercise uses a new disposable service for 16 minutes and retires all nine synthetic sessions. [Verification notes](VERIFICATION.md) give the observed scope. The [two-hour check](READINESS.md) needs its own uninterrupted disposable instance.
