# What a legal team can safely try

**Local V1 for supervised practice with public examples. Keep confidential uploads off.** The queue can help a team decide what to check next. It cannot approve a disclosure, operate a data room or send a notice. The current evidence does not support relying on the model for contract interpretation. A human must check the complete documents and the actual facts.

For the user journey, start with [the four-page guide](ClauseTrace-explained.docx). The earlier [design board](architecture/ClauseTrace.excalidraw) includes planned private infrastructure. This assessment describes the code that actually runs. A locally checked build, a stable public deployment and permission to process client records are three separate decisions.

## What happens to information

| Information | Where it can exist | What ending a review does |
|---|---|---|
| Public SEC excerpts, public Common Paper terms and their graph, vectors and model weights | Application sources, downloaded files, shared process memory and the public database | These are shared public resources. The session does not remove them. |
| Fictional requests, hypothetical purpose and consent, closing switch, archived paths and notice drafts | Browser state and one server process, keyed by a cookie and a second review identifier | Removes the session and clears its retained collections. The UI clears the review and informs other tabs in that browser. |
| Search terms and review filters | Current browser tab only. The queue still contains all requests. | The view clears the filter on lock. No application storage is used for these controls. |
| Counsel note | Session-derived browser view and rechecked print view. Exact references point to public records. | The in-app view is cleared. Copies created by the user, print drivers, operating system or browser remain outside the session. |
| Typed claim | Browser, request and native inference buffers. A pending call can finish after revocation. | A late answer is withheld. The program cannot demonstrate physical removal from native buffers, browser memory or swap. |
| Public benchmark material | Separate preparation, database, prediction and scoring directories | Unrelated to visitor sessions. Keep the full runs, raw text and local inspector outside the release package. |
| Optional 8B command | Local process or the operator's configured laptop | The command sends a fixed public example to the specified reader. Its process and key remain the operator's responsibility. The web app has no switch to this service. |

The public demo has no document upload or URL importer. The separate [local agreement review](AGREEMENTS.md) accepts files only in its opt-in loopback configuration for public or redacted testing. Its process and database checks do not establish secure erasure. A free-text field can still receive a secret by mistake. Use fictional names and public claims only. Requests are served with no-store on the application paths. The normal server command disables access logs. Browser extensions, debugging tools, platform logs, proxies, crash reporting and backups remain outside this control.

## What was exercised

| Failure or challenge | Local observation | Boundary |
|---|---|---|
| Explicit revocation, inactivity, absolute age, janitor and shutdown | Held collections are emptied. A response from a deleted review is withheld. | One in-memory worker. Activity extends the 15-minute idle deadline up to two hours. Active requests check expiry. The janitor scans every 30 seconds while the process is live. |
| Concurrent requests and disconnection | A second inference is refused while one job is active. A disconnected waiter does not free the native job slot. Status and ending a session remain available. | A wedged native job can still occupy that slot. No multi-worker shared coordination, production queue or supervisor restart policy is deployed. |
| Stale tab, scoped evidence, malformed model results | Reject stale versions and out-of-scope IDs. Invalid labels, missing citations, mismatched paths, bad budgets or timing withhold a result. | Structural checks cannot prove a citation supports its conclusion. Unresolved readings may have no single cited passage. |
| Inconsistent graph | All 11 injected inconsistencies withheld decisions. The valid graph restored five rows. A real reverse walk matched full recomputation in 20,480 synthetic checks. | Matching a curated rule does not validate a legal interpretation. A database outage pauses review. |
| Capacity | The 101st session, 25th request, 61st saved evidence change and 13th notice were refused. Releasing a session freed capacity. The 60-revision synthetic response dropped from 4,544,019 to 211,788 bytes. | These are boundary probes, not a load test or an uptime commitment. History still grows up to the cap. |
| Concurrent handoff exercise | 102 notes from six concurrent synthetic queues matched over 16 minutes, with three replacement sessions. Nine retired sessions were refused. | Small local workload with fictional data. CPU, network and access patterns will vary. No private document processor was involved. |
| Abrupt worker death | The marker survived a client crash. The surviving supervisor removed the test database and its key path. A simultaneous sibling was unchanged. Its replacement began empty. | The disposable containers are a lab. No production disposal service exists. A host or supervisor crash can still leave data behind. |

See [verification and local evidence paths](VERIFICATION.md), [the volatile storage exercise](PRIVATE-LAB.md), [the process lab](CRASH-LAB.md) and [optional reader limits](LAPTOP.md). The registered benchmark measures answer accuracy on individual agreements. It cannot establish privacy, review speed, commercial demand or the legal validity of a file release.

## Reproduce the boundary checks

Use a disposable application home, the pinned dependencies and a local Docker engine. Browser checks require local Chrome and Playwright. The outage exercise uses separate loopback ports 8036 and 17692. Do not start a second copy if those ports are busy.

```sh
make test audit
make isolation
make crash-lab
make graph-recovery
make team-lab
make durable
make outage
```

The team exercise takes about 16 minutes. Use `python -m scripts.team_lab --quick` from the project environment to omit the scheduled gaps. Start the app with `make start` in a separate terminal and run `make browser` against that lab. Use the documented environment and port overrides for a non-default lab. The browser exercises are for the public fixture only. No customer data belongs in these tests.

## Let a session expire on the real clock

The optional live check needs a disposable loopback instance isolated from any other application. Set the desired host port when starting the test server. In another terminal run the command below with the same port. Allow just over two hours and leave that disposable server running. Chrome opens two independent contexts with synthetic notes. One stays idle, the other requests a fresh note every ten minutes. The script checks the last minute of each lifetime, expires the old credentials and creates fresh sessions. It makes no model call.

```sh
CT_LIFETIME=isolated make lifetime PORT=8046
```

## Release gates

1. **Public demo** — Verify the exact packaged source behind the intended HTTPS gateway, including the review brief, claims and outage state. Arrange a stable origin, capacity monitoring, rollback and appropriate access controls. Only the owner may authorize publication. The open-source repository and human technical recording remain separate submission tasks.
2. **Private pilot** — Establish customer-controlled isolation per matter, identity and role checks, reviewed retention policy, restricted egress, encrypted temporary storage and keys, and an inventory of every copy. Exercise interrupted ingestion, stalled inference, concurrent matters, host restart, unexpected storage contents and failed disposal. Require independent review of cleanup receipts and residual data. A clean query alone cannot prove erasure.
3. **Decision support** — Have counsel independently mark outcomes on new cases. Measure missed restrictions, unnecessary rechecks, source verification and time to a defensible review against the team's current process. Preserve the negative official result and use a fresh evaluation for any changed system. See [the pilot proposal](PILOT.md).

Do not enable automatic sharing. The product has no authority to act on an agreement.
