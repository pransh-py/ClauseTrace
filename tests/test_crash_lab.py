"""Disposable temp fixtures and mocked children only: no Docker, inference or service."""
import io
import json
import os
from pathlib import Path
import signal
import subprocess

import pytest

from scripts.crash_lab import (
    CHILD_PROGRAM, CleanupRefused, LabError, Node, ProcessLab, canonical, digest, run_lab,
)


class JobPipe(io.BytesIO):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def close(self):
        if not self.closed:
            self.callback(json.loads(self.getvalue()))
        super().close()


class FakeProcess:
    def __init__(self, args, options, ready=True, ignore_terminate=False, ignore_kill=False):
        self.args = args
        self.options = options
        self.returncode = None
        self.ready = ready
        self.ignore_terminate = ignore_terminate
        self.ignore_kill = ignore_kill
        self.events = []
        self.waits = []
        self.stdin = JobPipe(self.receive)

    def receive(self, job):
        self.job = job
        if not self.ready:
            return
        folder = Path(job["folder"])
        assert folder == self.options["cwd"]
        assert digest((folder / "credential").read_bytes()) == job["credential_sha256"]
        storage = canonical(job["storage"])
        (folder / "storage.json").write_bytes(storage)
        (folder / "ready.json").write_bytes(canonical({
            "run_id": job["run_id"], "node": job["node"], "marker": job["marker"],
            "storage_sha256": digest(storage), "credential_sha256": job["credential_sha256"],
        }))

    def poll(self):
        return self.returncode

    def terminate(self):
        self.events.append("terminate")
        if not self.ignore_terminate:
            self.returncode = -signal.SIGTERM

    def kill(self):
        self.events.append("kill")
        if not self.ignore_kill:
            self.returncode = -signal.SIGKILL

    def wait(self, timeout):
        self.waits.append(timeout)
        if self.returncode is None:
            raise subprocess.TimeoutExpired("mock-owned-child", timeout)
        return self.returncode


class Factory:
    def __init__(self, **behavior):
        self.behavior = behavior
        self.children = []

    def __call__(self, args, **options):
        child = FakeProcess(args, options, **self.behavior)
        self.children.append(child)
        return child


def test_complete_crash_recovery_keeps_siblings_and_removes_only_its_root(tmp_path, monkeypatch):
    external = tmp_path / "external-sibling"
    external.mkdir()
    sentinel = external / "sentinel"
    sentinel.write_bytes(b"synthetic sibling must survive")
    monkeypatch.setenv("CRASH_LAB_TEST_SECRET", "synthetic-do-not-inherit")
    factory = Factory()
    result = run_lab(parent=tmp_path, timeout=.1, process_factory=factory)
    assert result["scope"] == "synthetic-process-only"
    assert result["unexpected_exit"] == "SIGKILL"
    assert all(result[key] is True for key in (
        "crash_residue_observed", "sibling_live_and_unchanged", "fresh_storage_and_credential",
        "all_owned_children_reaped", "all_owned_files_removed",
    ))
    assert set(tmp_path.iterdir()) == {external}
    assert sentinel.read_bytes() == b"synthetic sibling must survive"
    by_label = {child.job["node"]: child for child in factory.children}
    assert by_label["A"].events == ["kill"]
    assert by_label["B"].events == by_label["C"].events == ["terminate"]
    assert len({child.job["credential_sha256"] for child in factory.children}) == 3
    assert all("CRASH_LAB_TEST_SECRET" not in child.options["env"] for child in factory.children)
    assert all(child.options["close_fds"] and child.options["start_new_session"] for child in factory.children)
    assert all(child.args[1:4] == ["-I", "-S", "-c"] for child in factory.children)
    assert all(child.args[4] == CHILD_PROGRAM for child in factory.children)
    assert all(child.returncode is not None for child in factory.children)


def test_cleanup_cannot_adopt_another_invocation_or_fabricated_capability(tmp_path):
    first, second = ProcessLab(tmp_path), ProcessLab(tmp_path)
    try:
        owned = first.allocate("A")
        other = second.allocate("A")
        before = second.snapshot(other)
        forged = Node(owned.label, owned.path, owned.identity, owned.marker, owned.files.copy())
        for unknown in (other, forged, tmp_path / "unknown", None):
            with pytest.raises(CleanupRefused, match="Unknown resource"):
                first.dispose(unknown)
        assert second.snapshot(other) == before
        assert first.snapshot(owned)
    finally:
        first.close()
        second.close()


@pytest.mark.parametrize("location", ("node", "root"))
def test_unknown_entries_refuse_before_removing_any_node_file(tmp_path, location):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    original = {path.name: path.read_bytes() for path in node.path.iterdir()}
    unknown = (node.path if location == "node" else lab.root) / "unknown"
    unknown.write_bytes(b"synthetic unowned entry")
    try:
        with pytest.raises(CleanupRefused, match="Unknown"):
            lab.dispose(node)
        assert unknown.read_bytes() == b"synthetic unowned entry"
        assert {path.name: path.read_bytes() for path in node.path.iterdir() if path.name != "unknown"} == original
    finally:
        unknown.unlink()  # Created by this test, never removed by the lab.
        lab.close()


@pytest.mark.parametrize("resource", ("credential", "node", "root"))
def test_symlinked_resources_are_preserved_and_never_followed(tmp_path, resource):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    victim = tmp_path / "unrelated"
    if resource == "credential":
        victim.write_bytes(b"synthetic unrelated credential")
        target = node.path / "credential"
    else:
        victim.mkdir()
        (victim / "sentinel").write_bytes(b"synthetic unrelated directory")
        target = node.path if resource == "node" else lab.root
    saved = tmp_path / "saved-owned-resource"
    target.rename(saved)
    target.symlink_to(victim, target_is_directory=resource != "credential")
    try:
        with pytest.raises(CleanupRefused):
            lab.dispose(node)
        assert target.is_symlink()
        if resource == "credential":
            assert victim.read_bytes() == b"synthetic unrelated credential"
        else:
            assert (victim / "sentinel").read_bytes() == b"synthetic unrelated directory"
    finally:
        target.unlink()  # Restore the test's original inode before normal owned disposal.
        saved.rename(target)
        lab.close()


def test_same_contents_at_a_different_inode_are_not_owned(tmp_path):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    target = node.path / "credential"
    saved = tmp_path / "original-credential"
    raw = target.read_bytes()
    target.rename(saved)
    target.write_bytes(raw)
    target.chmod(0o600)
    try:
        with pytest.raises(CleanupRefused, match="identity"):
            lab.dispose(node)
        assert target.read_bytes() == raw and saved.read_bytes() == raw
    finally:
        target.unlink()
        saved.rename(target)
        lab.close()


@pytest.mark.parametrize("name", ("credential", "storage.json", "ready.json", "recovery.json"))
def test_modified_checkpoint_or_owner_metadata_refuses_disposal(tmp_path, name):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    target = (lab.root if name == "recovery.json" else node.path) / name
    original = target.read_bytes()
    target.write_bytes(original + b"synthetic unexpected mutation")
    try:
        with pytest.raises(CleanupRefused, match="contents changed"):
            lab.dispose(node)
        assert (node.path / "credential").exists()
        assert (node.path / "storage.json").exists()
    finally:
        target.write_bytes(original)
        lab.close()


def test_hard_link_and_permission_changes_refuse_cleanup(tmp_path):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    target = node.path / "credential"
    outside = tmp_path / "outside-hardlink"
    os.link(target, outside)
    try:
        with pytest.raises(CleanupRefused, match="Hard-linked"):
            lab.dispose(node)
        assert outside.read_bytes() == target.read_bytes()
    finally:
        outside.unlink()
    target.chmod(0o644)
    try:
        with pytest.raises(CleanupRefused, match="permissions changed"):
            lab.dispose(node)
    finally:
        target.chmod(0o600)
        lab.close()


def test_live_owned_child_cannot_have_its_storage_disposed(tmp_path):
    factory = Factory()
    lab = ProcessLab(tmp_path, process_factory=factory)
    node = lab.allocate("A")
    lab.start(node, timeout=.1)
    before = lab.snapshot(node)
    try:
        with pytest.raises(CleanupRefused, match="live child"):
            lab.dispose(node)
        assert lab.snapshot(node) == before
    finally:
        lab.close(timeout=.1)


def test_startup_deadline_and_termination_escalation_are_bounded(tmp_path):
    factory = Factory(ready=False, ignore_terminate=True)
    lab = ProcessLab(tmp_path, process_factory=factory)
    node = lab.allocate("A")
    try:
        with pytest.raises(LabError, match="startup deadline"):
            lab.start(node, timeout=.02)
        lab.stop(node, timeout=.02)
        assert factory.children[0].events == ["terminate", "kill"]
        assert all(0 < value <= .02 for value in factory.children[0].waits)
    finally:
        lab.close(timeout=.02)
    assert not lab.root.exists()


def test_unverified_child_exit_preserves_credentials_and_storage(tmp_path):
    factory = Factory(ignore_terminate=True, ignore_kill=True)
    lab = ProcessLab(tmp_path, process_factory=factory)
    node = lab.allocate("A")
    lab.start(node, timeout=.1)
    before = lab.snapshot(node)
    try:
        with pytest.raises(LabError, match="did not exit"):
            lab.stop(node, timeout=.02)
        with pytest.raises(CleanupRefused, match="live child"):
            lab.dispose(node)
        assert lab.snapshot(node) == before
    finally:
        factory.children[0].returncode = -signal.SIGKILL  # Settle only this mock.
        lab.close(timeout=.02)


def test_stop_never_expands_a_submillisecond_deadline(tmp_path, monkeypatch):
    import scripts.crash_lab as crash_lab

    factory = Factory(ignore_terminate=True)
    lab = ProcessLab(tmp_path, process_factory=factory)
    node = lab.allocate("A")
    lab.start(node, timeout=.1)
    ticks = iter((0.0, 1.0))
    monkeypatch.setattr(crash_lab.time, "monotonic", lambda: next(ticks))
    try:
        lab.stop(node, timeout=.0001)
        assert factory.children[0].waits == [.00005, 0.0]
    finally:
        lab.close(timeout=.1)


def test_labels_are_never_reused_and_closed_lab_is_idempotent(tmp_path):
    lab = ProcessLab(tmp_path)
    node = lab.allocate("A")
    lab.dispose(node)
    with pytest.raises(LabError, match="three built-in"):
        lab.allocate("A")
    with pytest.raises(CleanupRefused, match="Unknown resource"):
        lab.dispose(node)
    lab.close()
    lab.close()
    assert not lab.root.exists()


@pytest.mark.parametrize("timeout", (0, -1, float("inf"), float("nan"), 11, True))
def test_invalid_timeouts_create_no_resources(tmp_path, timeout):
    with pytest.raises(LabError, match="Timeout"):
        run_lab(parent=tmp_path, timeout=timeout, process_factory=Factory())
    assert list(tmp_path.iterdir()) == []


def test_embedded_child_is_valid_python_without_database_or_network_clients():
    import ast

    tree = ast.parse(CHILD_PROGRAM)
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert imported == {"hashlib", "json", "os", "stat", "sys", "time"}
    assert {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} == {"pathlib"}
