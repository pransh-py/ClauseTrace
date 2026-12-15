"""Synthetic process-only crash lab. No Docker, database, network or user input."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import time


MAX_BYTES = 65536
NAMES = frozenset({"credential", "storage.json", "ready.json"})


class LabError(RuntimeError):
    """The exercise failed or an owned child did not settle within its deadline."""


class CleanupRefused(LabError):
    """Identity or ownership could not be established; resources are preserved."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message, error=LabError):
    if not condition:
        raise error(message)


@dataclass(frozen=True)
class Identity:
    device: int
    inode: int
    mode: int
    uid: int

    @classmethod
    def from_stat(cls, value):
        return cls(value.st_dev, value.st_ino, value.st_mode, value.st_uid)


@dataclass(frozen=True)
class OwnedFile:
    identity: Identity
    sha256: str


@dataclass(eq=False)
class Node:
    label: str
    path: Path
    identity: Identity
    marker: str
    files: dict[str, OwnedFile]
    process: object | None = field(default=None, repr=False)


def checked_stat(path, expected, directory=False):
    try:
        value = path.lstat()
    except OSError as error:
        raise CleanupRefused("Owned resource is missing or unreadable: " + path.name) from error
    kind_ok = stat.S_ISDIR(value.st_mode) if directory else stat.S_ISREG(value.st_mode)
    require(kind_ok and not stat.S_ISLNK(value.st_mode) and Identity.from_stat(value) == expected,
            "Resource identity, type or permissions changed: " + path.name, CleanupRefused)
    require(directory or value.st_nlink == 1,
            "Hard-linked file is not disposable: " + path.name, CleanupRefused)
    return value


def read_owned(path, record, check_digest=True):
    checked_stat(path, record.identity)
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as stream:
            current = os.fstat(stream.fileno())
            require(Identity.from_stat(current) == record.identity and current.st_nlink == 1,
                    "Opened file identity changed: " + path.name, CleanupRefused)
            raw = stream.read(MAX_BYTES + 1)
    except OSError as error:
        raise CleanupRefused("Cannot safely open owned file: " + path.name) from error
    require(len(raw) <= MAX_BYTES, "Owned file exceeds lab size limit: " + path.name, CleanupRefused)
    require(not check_digest or digest(raw) == record.sha256,
            "Owned file contents changed: " + path.name, CleanupRefused)
    return raw


def create_file(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
        identity = Identity.from_stat(os.fstat(stream.fileno()))
    return OwnedFile(identity, digest(raw))


def update_file(path, record, raw):
    read_owned(path, record)
    descriptor = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "wb") as stream:
        require(Identity.from_stat(os.fstat(stream.fileno())) == record.identity,
                "File was replaced before update: " + path.name, CleanupRefused)
        stream.truncate(0)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return OwnedFile(record.identity, digest(raw))


# This child has no cleanup handler: SIGKILL leaves its already-checkpointed files.
# The only document-like value is a parent-generated synthetic marker.
CHILD_PROGRAM = r'''
import hashlib, json, os, stat, sys, time
from pathlib import Path

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"

job = json.loads(sys.stdin.buffer.read(65537))
folder = Path(job["folder"])
value = folder.lstat()
assert stat.S_ISDIR(value.st_mode) and not folder.is_symlink()
assert [value.st_dev, value.st_ino, value.st_mode, value.st_uid] == job["directory"]

def access(name, write=None):
    flags = os.O_RDONLY if write is None else os.O_WRONLY
    descriptor = os.open(folder / name, flags | os.O_NOFOLLOW)
    mode = "rb" if write is None else "wb"
    with os.fdopen(descriptor, mode) as stream:
        value = os.fstat(stream.fileno())
        assert stat.S_ISREG(value.st_mode) and value.st_nlink == 1
        assert [value.st_dev, value.st_ino, value.st_mode, value.st_uid] == job["files"][name]
        if write is None:
            return stream.read(65537)
        stream.truncate(0)
        stream.write(write)
        stream.flush()
        os.fsync(stream.fileno())

credential_hash = hashlib.sha256(access("credential")).hexdigest()
assert credential_hash == job["credential_sha256"]
storage = canonical(job["storage"])
access("storage.json", storage)
access("ready.json", canonical({
    "run_id": job["run_id"], "node": job["node"], "marker": job["marker"],
    "storage_sha256": hashlib.sha256(storage).hexdigest(), "credential_sha256": credential_hash,
}))
while True:
    time.sleep(60)
'''


class ProcessLab:
    """Own only the resources allocated by this live Python object.

    Recovery metadata is an audit record, never authority to adopt an old path or PID.
    Same-user hostile filesystem races and parent/host death are outside this lab.
    """

    def __init__(self, parent=None, process_factory=None):
        require(os.name == "posix" and hasattr(os, "O_NOFOLLOW"), "This lab requires POSIX O_NOFOLLOW.")
        self.root = Path(tempfile.mkdtemp(prefix="ct-process-crash-", dir=parent)).resolve()
        self.identity = Identity.from_stat(self.root.lstat())
        self.run_id = secrets.token_hex(16)
        self.nodes = {}
        self.created = 0
        self.allocated_labels = set()
        self.closed = False
        self.process_factory = process_factory or subprocess.Popen
        self.metadata = create_file(self.root / "recovery.json", self._record())

    def _record(self):
        return canonical({
            "schema": 1, "scope": "synthetic-process-only", "run_id": self.run_id,
            "directory": asdict(self.identity),
            "nodes": [{"node": node.label, "marker": node.marker, "directory": asdict(node.identity),
                       "files": {name: asdict(record) for name, record in sorted(node.files.items())}}
                      for node in sorted(self.nodes.values(), key=lambda node: node.label)],
        })

    def _known(self, node):
        require(not self.closed and isinstance(node, Node) and self.nodes.get(node.label) is node,
                "Unknown resource or another invocation's capability.", CleanupRefused)

    def _root_valid(self):
        require(not self.closed, "Lab has already been disposed.", CleanupRefused)
        checked_stat(self.root, self.identity, directory=True)
        require(set(os.listdir(self.root)) == {"recovery.json", *self.nodes},
                "Unknown entries in the owned root; cleanup refused.", CleanupRefused)
        require(read_owned(self.root / "recovery.json", self.metadata) == self._record(),
                "Recovery metadata no longer matches this live owner.", CleanupRefused)

    def _persist(self):
        self.metadata = update_file(self.root / "recovery.json", self.metadata, self._record())

    def allocate(self, label):
        self._root_valid()
        require(label in {"A", "B", "C"} and label not in self.allocated_labels and self.created < 3,
                "Only three built-in synthetic node allocations are allowed.")
        folder = self.root / label
        folder.mkdir(mode=0o700)
        marker = "synthetic://" + self.run_id + "/" + label
        files = {
            "credential": create_file(folder / "credential", secrets.token_hex(32).encode() + b"\n"),
            "storage.json": create_file(folder / "storage.json", canonical({"records": []})),
            "ready.json": create_file(folder / "ready.json", b""),
        }
        node = Node(label, folder, Identity.from_stat(folder.lstat()), marker, files)
        self.nodes[label] = node
        self.created += 1
        self.allocated_labels.add(label)
        self._persist()
        return node

    def snapshot(self, node):
        self._known(node)
        self._root_valid()
        checked_stat(node.path, node.identity, directory=True)
        require(set(os.listdir(node.path)) == NAMES, "Unknown node entries; cleanup refused.", CleanupRefused)
        return {name: digest(read_owned(node.path / name, record)) for name, record in node.files.items()}

    def start(self, node, timeout=3.0):
        self.snapshot(node)
        require(node.process is None, "A node cannot be started twice.")
        self._timeout(timeout)
        storage = {"schema": 1, "run_id": self.run_id, "node": node.label,
                   "records": [{"kind": "synthetic", "value": node.marker}]}
        expected_storage = canonical(storage)
        expected_ready = canonical({
            "run_id": self.run_id, "node": node.label, "marker": node.marker,
            "storage_sha256": digest(expected_storage),
            "credential_sha256": node.files["credential"].sha256,
        })
        job = {"run_id": self.run_id, "node": node.label, "marker": node.marker,
               "folder": str(node.path), "directory": list(asdict(node.identity).values()),
               "files": {name: list(asdict(record.identity).values()) for name, record in node.files.items()},
               "credential_sha256": node.files["credential"].sha256, "storage": storage}
        node.process = self.process_factory(
            [sys.executable, "-I", "-S", "-c", CHILD_PROGRAM], cwd=node.path,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            close_fds=True, start_new_session=True,
            env={"PATH": os.defpath, "PYTHONIOENCODING": "utf-8", "PYTHONNOUSERSITE": "1"},
        )
        try:
            node.process.stdin.write(canonical(job))
        finally:
            node.process.stdin.close()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            require(node.process.poll() is None, "Synthetic child exited before its checkpoint.")
            ready = read_owned(node.path / "ready.json", node.files["ready.json"], check_digest=False)
            if ready == expected_ready:
                raw = read_owned(node.path / "storage.json", node.files["storage.json"], check_digest=False)
                require(raw == expected_storage, "Child checkpoint storage does not match its synthetic job.")
                read_owned(node.path / "credential", node.files["credential"])
                node.files["storage.json"] = OwnedFile(node.files["storage.json"].identity, digest(raw))
                node.files["ready.json"] = OwnedFile(node.files["ready.json"].identity, digest(ready))
                self._persist()
                self.snapshot(node)
                return
            time.sleep(min(.01, max(0, deadline - time.monotonic())))
        raise LabError("Synthetic child checkpoint exceeded its startup deadline.")

    @staticmethod
    def _timeout(timeout):
        require(type(timeout) in (int, float) and math.isfinite(timeout) and 0 < timeout <= 10,
                "Timeout must be finite and greater than zero, at most 10 seconds.")

    def stop(self, node, timeout=3.0, crash=False):
        self._known(node)
        self._timeout(timeout)
        process = node.process
        if process is None or process.poll() is not None:
            require(not crash, "Unexpected termination requires a currently live owned child.")
            return
        deadline = time.monotonic() + timeout
        if crash:
            process.kill()
        else:
            process.terminate()
            try:
                process.wait(timeout=timeout / 2)
            except subprocess.TimeoutExpired:
                process.kill()
        try:
            process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            raise LabError("Owned child did not exit; its storage and credential are preserved.") from error
        require(process.poll() is not None, "Owned child exit could not be verified.")
        if crash:
            require(process.returncode == -signal.SIGKILL, "Unexpected termination was not SIGKILL.")

    def dispose(self, node):
        self._known(node)
        require(node.process is None or node.process.poll() is not None,
                "A live child still owns this node; cleanup refused.", CleanupRefused)
        self.snapshot(node)  # Validate the complete inventory before removing any file.
        for name, record in node.files.items():
            checked_stat(node.path / name, record.identity)
            (node.path / name).unlink()
        node.path.rmdir()
        del self.nodes[node.label]
        self._persist()
        require(not node.path.exists() and not node.path.is_symlink(), "Owned node disposal did not complete.")

    def close(self, timeout=3.0):
        if self.closed:
            return
        failures = []
        for node in list(self.nodes.values()):
            try:
                self.stop(node, timeout=timeout)
                self.dispose(node)
            except (LabError, OSError) as error:
                failures.append(node.label + ": " + str(error))
        if failures:
            raise CleanupRefused("Owned resources preserved for inspection at " + str(self.root) + "; " + "; ".join(failures))
        self._root_valid()
        checked_stat(self.root / "recovery.json", self.metadata.identity)
        (self.root / "recovery.json").unlink()
        self.root.rmdir()
        self.closed = True


def run_lab(parent=None, timeout=3.0, process_factory=None):
    """Crash A, keep B live and unchanged, then allocate a genuinely fresh C."""
    ProcessLab._timeout(timeout)
    lab = ProcessLab(parent=parent, process_factory=process_factory)
    result = None
    try:
        sibling = lab.allocate("B")
        lab.start(sibling, timeout)
        sibling_before = lab.snapshot(sibling)
        victim = lab.allocate("A")
        lab.start(victim, timeout)
        victim_before = lab.snapshot(victim)
        started = time.monotonic()
        lab.stop(victim, timeout, crash=True)
        require(lab.snapshot(victim) == victim_before, "Crash did not leave the expected checkpoint residue.")
        require(sibling.process.poll() is None and lab.snapshot(sibling) == sibling_before,
                "Crashing A changed live sibling B.")
        lab.dispose(victim)
        recovery_ms = (time.monotonic() - started) * 1000
        require(sibling.process.poll() is None and lab.snapshot(sibling) == sibling_before,
                "Disposing A changed live sibling B.")
        fresh = lab.allocate("C")
        require(json.loads(read_owned(fresh.path / "storage.json", fresh.files["storage.json"])) == {"records": []},
                "Fresh C did not begin with empty synthetic storage.")
        lab.start(fresh, timeout)
        stored = json.loads(read_owned(fresh.path / "storage.json", fresh.files["storage.json"]))
        require(stored["records"] == [{"kind": "synthetic", "value": fresh.marker}]
                and fresh.files["credential"].sha256 != victim_before["credential"],
                "Fresh C reused A's synthetic record or credential.")
        require(lab.snapshot(sibling) == sibling_before and sibling.process.poll() is None,
                "Starting fresh C changed live sibling B.")
        result = {"scope": "synthetic-process-only", "run_id": lab.run_id,
                  "unexpected_exit": "SIGKILL", "crash_residue_observed": True,
                  "sibling_live_and_unchanged": True, "fresh_storage_and_credential": True,
                  "recovery_elapsed_ms": recovery_ms, "startup_timeout_seconds": timeout,
                  "stop_timeout_seconds": timeout}
    finally:
        lab.close(timeout=timeout)
    require(lab.closed and not lab.root.exists(), "Disposable lab root remains.")
    result["all_owned_children_reaped"] = True
    result["all_owned_files_removed"] = True
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=3.0,
                        help="Per-start / per-stop deadline, greater than 0 and at most 10 seconds.")
    options = parser.parse_args(argv)
    try:
        print(json.dumps(run_lab(timeout=options.timeout), indent=2, sort_keys=True))
    except (LabError, OSError) as error:
        print("Crash lab failed: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
