# Synthetic subprocess crash and recovery lab

This is a **process-only** companion to [PRIVATE-LAB.md](PRIVATE-LAB.md). It demonstrates a live parent recovering its own synthetic storage and credentials after an unexpected child termination. It does not exercise HydraDB, SelfGraph, Docker, the ASGI application, a model or a private review session. It accepts no client file, clause, question, credential, database address or existing recovery directory.

Run the lightweight exercise separately when appropriate:

```sh
python3 -m scripts.crash_lab
```

The default per-start and per-stop deadline is three seconds; `--timeout` accepts a finite value greater than zero and no more than ten seconds. The script uses only Python's standard library and requires POSIX `O_NOFOLLOW` support. No network or Docker command is issued.

## What happens

1. The parent creates one randomly named, mode-0700 directory in the system temporary location. Its recovery record stays outside the child node directories. Three built-in nodes at most can be allocated; labels cannot be reused.
2. B and A receive different random synthetic credentials, empty synthetic storage and distinct markers. Their lightweight child processes use isolated Python without site initialization (`-I -S`) and a minimal environment that does not inherit the parent's secrets. Each child verifies its directory/file identities, writes one synthetic checkpoint, fsyncs it and waits.
3. The parent verifies that checkpoint and records the exact file identities and byte hashes. It sends A `SIGKILL` through the `Popen` handle it created and waits for that exact child to exit. No child cleanup handler runs. The parent checks that A's checkpoint and credential survived the crash and that B is still live with unchanged storage and credential bytes.
4. Recovery validates A's complete inventory before removing its individually registered files and directory. B is checked again. A new C must start empty, contain only C's marker after startup and have a credential different from A's.
5. The parent stops and reaps its remaining children, removes only the files/directories it allocated, removes its recovery record and checks that its temporary root is gone. Standard output reports checks and elapsed recovery milliseconds without printing credentials or synthetic record contents.

The root's parent directory is never removed. No global process list, PID lookup, Docker name, volume, container label, broad filesystem walk or recursive deletion is used.

## Ownership and refusal rules

The live invocation's in-memory node object is the cleanup capability. A path or saved metadata file alone cannot authorize cleanup. A node belonging to a different `ProcessLab` object, even in the same process, is rejected.

Before node deletion, the parent verifies the root and node directory device/inode, type, owner and permissions; exact registered filenames; each file's device/inode, mode, owner, single-link count and SHA-256; and the unchanged parent recovery record. Symlinks, hard links, same-content replacements at different inodes, unexpected entries, changed contents and mismatched metadata cause refusal. A live or unverified child prevents disposal of its storage and credential. All removals target individual known files; there is no force-clean option.

After a refusal, the script stops any child handles it still owns where possible, reports a nonzero exit and preserves resources it cannot safely validate. Inspect the reported synthetic directory manually. Do not feed its path to another invocation or assume that the recovery record authorizes adoption or deletion. Tests restore only the mutations those tests created before asking the original live owner to dispose its resources.

## Evidence and limits

The unit tests use temporary directories and mocked children. They cover successful A/B/C recovery, an unrelated external sibling, cross-invocation and forged capabilities, unknown files, symlinked files/directories/root, changed identities/contents/permissions, hard links, live-child refusal, startup timeout, terminate-to-kill escalation and an unverified exit. The embedded child program is syntax-checked. These tests do not establish that a real child ran; a successful separate command above supplies that integration evidence.

```sh
.runtime/venv/bin/python -m pytest -q tests/test_crash_lab.py
```

The exercise injects the crash **after a verified checkpoint**. Startup interruption or partial writes can leave synthetic resources whose content hashes do not match the parent's last checkpoint; those are preserved instead of force-deleted. Parent/host death is outside scope: there is no restart-time orphan adoption, PID reuse recovery or container discovery. Recovery records are audit evidence, not durable cleanup authority.

Deadlines bound child readiness and stop/wait calls; stop reserves half its deadline for graceful termination and the rest for forced termination. Process creation and filesystem operations depend on the host and are not hard real-time guarantees. The lab bounds its workload to three children and three small files per node.

This does not establish database crash consistency, request cancellation, concurrent/expired ASGI session behavior, protection against a compromised child, hostile same-user filesystem mutation during cleanup, mount/container identity verification, secure memory erasure, protection from swap/snapshots/backups or cryptographic credential destruction. Directory permissions and identity checks reduce accidental scope mistakes; they are not a containment boundary against a hostile host. File unlinking is logical disposal only.

The existing HydraDB isolation and durability exercises remain separate and unchanged. No real client input or benchmark/study state belongs in any of these labs.
