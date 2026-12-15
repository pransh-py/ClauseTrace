# Close the review and delete the private workspace

**Design decision · 13 December 2026.** This is the proposed default for confidential agreements. The implementation and the checks below are outstanding.

## What the reviewer can expect

A lawyer opens the NDA and amendment, asks about Riya’s request, then adds proof of closing. ClauseTrace can reuse the graph, highlight the relevant passages and show which requests changed while the session is open. The lawyer chooses **End session and delete** when finished. Every tab loses access. If the filing arrives tomorrow, the lawyer starts a new review with the relevant documents and facts. There is no background monitoring between sessions.

The customer keeps the originals. The app temporarily holds readable copies for authorized processing inside the customer’s environment. Explain where processing happens and when the copies expire **before** accepting any bytes. The service cannot recall material a user already copied outside it.

| Proposed setting | Server behavior |
|---|---|
| 15 minutes idle | Count from creation or the last deliberate review action, such as a question, adding evidence or opening a citation. Warn two minutes before expiry. Polls, retries, streams and background jobs cannot extend the session. |
| Two hours maximum | Count from creation, including upload and indexing. Show the earlier of the idle and absolute deadlines. An explicit continuation can reset idle time only while active. |
| Five minutes to finish cleanup | Measure from revocation or the effective expiry instant, whichever came first. This is a target to validate. If missed, keep access closed, alert the operator without content and keep retrying. |

These are starting values for the pilot. The customer can shorten them. Enforce [idle and absolute expiration on the server](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#automatic-session-expiration) even if a browser disappears or a cleanup job runs late. A browser close may request an early end. Only the server can confirm it.

## What belongs together

Allocate one isolated workspace and one local HydraDB instance per private session. Register an opaque resource handle for cleanup before allocation, so a crash during setup leaves a discoverable resource. Use unique, non-reusable names and credentials. Place every writable path on the session’s encrypted temporary volume or in its isolated process memory. Keep the per-session key in volatile custody with no recovery copy. A lost key ends the review.

| Boundary | Treatment |
|---|---|
| Files and search | Stream into the workspace after authorization. Include upload and proxy buffers, parser scratch space, original bytes, normalized text, offsets, filenames, digests, BGE embeddings and BM25 indexes. Disable shared spooling, snapshots, backups, swap to unprotected disk and crash dumps. |
| Graph and review | Include SelfGraph source chunks and history, every HydraDB store and cache path, write logs, indexes, staging data, manifests, decisions, requests, watches, preview overlays and drafts. Remove abandoned staging revisions promptly. |
| Models | Run parsing, optional OCR, embeddings, SelfGraph extraction and answering inside the approved environment. Use isolated inference processes or contexts with verifiable disposal, including prompt and response caches. Deny external network access and provider fallback. If the local model is unavailable, stop and show the missing step. |
| Browser and diagnostics | Serve private responses with `Cache-Control: no-store`. Use memory only for the current view. Exclude offline storage, third-party assets, analytics and session recording. Clear views across tabs at end and revalidate before showing a restored page. Suppress content in request logs, traces, exception messages and support tools. |
| Outside the workspace | Keep only random cleanup handles, lifecycle state, deadlines, retry count and coarse error codes until cleanup is verified. No identity, filenames, content hashes, prompts or answers. Expire the anonymous completion receipt after 15 minutes and keep only aggregate counts and durations. |

[SelfGraph stores source chunks and can preserve replaced versions](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md#replacing-a-source). [HydraDB’s local store can survive container removal](https://github.com/hydra-db/hydradb#run-with-docker). A namespace, a source replacement or an empty query result cannot demonstrate erasure. The entire workspace is the unit of deletion.

## How a session ends

1. **Open.** Bind an authenticated reviewer to one authorized deal and a fresh server-issued session generation. Scope every operation, including end requests, to that generation. Give the browser a separate random status receipt in memory so it can check cleanup even if an end response is lost. Accept uploads only after storage, cleanup supervision and the [local extraction endpoint](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md#with-an-llm) pass preflight. Keep the web demo and evaluation runner on separate infrastructure.
2. **Review.** Build the indexes once per source version within the workspace. Reuse unchanged results only under the same permissions, evidence revision, check, facts and model settings. Re-evaluate affected requests when a filing arrives. Resolve citations from the temporary source copy. A graph failure leaves the answer unavailable.
3. **Revoke.** Explicit end, logout, expiry, lost authorization or a failed workspace all enter the same irreversible closing state. Atomically invalidate access for every tab, cancel jobs and stop sending response data. Serialize publication with revocation. Check the current generation and deadline at each read, write, retry, output and stream boundary. Deny on uncertainty. A late result cannot commit a revision, restore access or recreate storage.
4. **Dispose.** Stop and verify termination of writers, model work, queues and the database. Release memory and caches, unmount the volume, destroy all session key material and remove the volume and scratch resources. Reconcile the inventory with the resources actually present. Repeat safely after partial success. Never reuse a closed workspace.
5. **Confirm.** The receipt grants access to status alone. Report *Active* until the server ends access, then *Access ended · cleanup pending*. Return *Cleanup complete* only after verifying the processes, mounts, keys and storage are gone. A missing receipt means status is unavailable. An unacknowledged end request leaves the UI locked with an option to retry.

An independent supervisor checks deadlines and abandoned resources at least every minute and on startup. It can destroy resources without decrypting them. A restart that loses session state triggers cleanup before any private work can resume. Never restore a prior private review. On a cleanup error, isolate the resources, retry with bounded backoff and escalate a missed target. Keep the cleanup record until disposal is confirmed. The receipt can expire without stopping cleanup.

## What must be demonstrated

Use a disposable environment and synthetic agreements with distinct markers in names, clauses, questions and answers. Capture only content-free timings and pass or fail outcomes. No private agreement is required for these checks.

| Test | Expected observation |
|---|---|
| Two simultaneous reviews of the same deal | Cross-session requests, citation IDs and stale credentials fail. Closing A leaves B usable. A fresh review cannot discover A’s graph or history. |
| Add an amendment and closing evidence | The same session shows both versions and the affected requests. Unchanged documents avoid repeat extraction. After end, supplying the filing alone finds no prior watch, decision or draft. |
| Explicit end, logout, idle and maximum lifetime | Test two tabs, a disconnected client and continuous polling. Check both sides of each deadline. Activity can extend only the idle timer. A delayed supervisor cannot extend access. |
| End during partial upload, extraction, publication, a queued retry and an answer stream | Release each paused operation after revocation. No new result reaches a client or a later session. No job can recreate deleted state. Repeat end safely. |
| Crash the app, database or host during creation and disposal | Recover with the old cookie and citation. Access stays closed. Reconcile orphaned files and processes even if key destruction already succeeded. |
| Deny storage removal or interrupt key disposal | Show pending status, simulate a missed target and verify alerting. Restore the dependency and confirm cleanup can finish without reopening the data. An expired receipt cannot prove success. |
| Disable local inference and observe network traffic | Neither extraction nor answering falls back to an external service. Verify model caches, temporary directories, database files and logs, browser storage, telemetry, backups, public data and benchmark outputs for leakage after normal and failed runs. |

Record time to first answer, time for repeat questions, duplicate extraction count, peak temporary storage and time from session end to verified cleanup. Include failures and overdue cleanups. Check the storage inventory and key lifecycle independently of text searches. Passing these checks would support a bounded operational claim for the tested deployment. It would not establish physical erasure of every device or copy outside that boundary.
