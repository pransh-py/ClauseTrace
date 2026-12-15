"""Local, disposable HydraDB. Only random resource names and a temporary key touch disk."""

from __future__ import annotations

import os
import re
import secrets
import subprocess

from .config import GRAPH_IMAGE, HOME

ROOT = HOME / "agreements"


def docker(*args):
    return subprocess.run(
        ["docker", *args], capture_output=True, check=True, timeout=25, text=True
    ).stdout.strip()


def handle():
    return f"ct-nda-{os.getpid()}-{secrets.token_hex(12)}"


def folder(name):
    if not re.fullmatch(r"ct-nda-[1-9]\d*-[a-f0-9]{24}", name):
        raise ValueError("Invalid resource")
    return ROOT / name


def allocate(name):
    path = folder(name)
    path.mkdir(mode=0o700, parents=True)
    key = path / "key"
    key.touch(mode=0o600, exist_ok=False)
    token = secrets.token_hex(32)
    key.write_text(token + "\n")
    config = {
        "GRAPH_USAGE_REPORT_ENABLED": "false",
        "CLOUD_PROVIDER": "local",
        "LOCAL_PATH": "/data",
        "GRAPH_NAMESPACE": "default",
        "GRAPH_ID": "default",
        "GRAPH_CELL_ID": "cell-0",
        "GRAPH_CELLS": "cell-0",
        "GRAPH_NODE_ID": "node-0",
        "GRAPH_ADVERTISED_BOLT_ADDR": "127.0.0.1:7687",
        "GRAPH_BOLT_NODE_ADDRESSES": "node-0=127.0.0.1:7687",
        "GRAPH_AUTH_TOKEN_FILE": "/run/key",
        "GRAPH_ALLOW_PLAINTEXT": "true",
        "GRAPH_WAL_FLUSH_INTERVAL_MS": "1",
    }
    env = [a for k, v in config.items() for a in ("-e", k + "=" + v)]
    cid = docker(
        "create",
        "--pull=never",
        "--name",
        name,
        "--label",
        "clausetrace.review=" + name,
        "--read-only",
        "--tmpfs",
        "/data:rw,uid=10001,gid=10001,mode=0700,size=256m",
        "--tmpfs",
        "/var/cache/slatedb:rw,uid=10001,gid=10001,mode=0700,size=128m",
        "--tmpfs",
        "/tmp:rw,mode=1777,size=32m",
        "--log-driver",
        "none",
        "--mount",
        "type=bind,src=" + str(key) + ",dst=/run/key,readonly",
        "-p",
        "127.0.0.1::7687",
        *env,
        GRAPH_IMAGE,
    )
    docker("start", cid)
    addr = docker("port", cid, "7687/tcp")
    if not re.fullmatch("127[.]0[.]0[.]1:[0-9]+", addr):
        raise RuntimeError("Expected a loopback binding")
    return "bolt://" + addr, token


def destroy(name):
    path = folder(name)

    def inventory():
        return docker("ps", "-aq", "--filter", "label=clausetrace.review=" + name).splitlines()

    for cid in inventory():
        docker("rm", "-fv", cid)
    if inventory():
        raise RuntimeError("Removal pending")
    if path.exists():
        (path / "key").unlink(missing_ok=True)
        path.rmdir()


def recover():
    for path in ROOT.glob("ct-nda-*"):
        if not path.is_dir() or path.is_symlink() or path != folder(path.name):
            continue
        pid = int(path.name.split("-")[2])
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            destroy(path.name)
