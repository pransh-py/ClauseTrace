"""No containers are started by these control-flow tests."""
from contextlib import asynccontextmanager
import pytest
from scripts import graph_recovery as lab


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None,"new graph residue","peer drift","key reuse","missing marker","worker crash refused"])
async def test_cleanup_and_recovery_gates(monkeypatch,failure):
    owned=[]
    sequence=iter(("B","A","C"))
    committed=False

    @asynccontextmanager
    async def allocate():
        name=next(sequence)
        owned.append(name)
        try:
            yield (name, "A" if name=="C" and failure=="key reuse" else name)
        finally:
            owned.remove(name)

    def crash(node):
        nonlocal committed
        assert node[0]=="A" and owned==["B","A"]
        if failure=="worker crash refused":
            raise RuntimeError("Worker failed")
        committed=True

    async def links(node, clause=None):
        if node[0]=="B":
            return {"peer"} if not committed or failure!="peer drift" else {"drifted"}
        if node[0]=="A":
            return {"topic:share"} if committed and failure!="missing marker" else set()
        return {"topic:share"} if failure=="new graph residue" else set()

    monkeypatch.setattr(lab,"instance",allocate)
    monkeypatch.setattr(lab,"interrupted_write",crash)
    monkeypatch.setattr(lab,"topics",links)
    if failure:
        with pytest.raises(RuntimeError):
            await lab.run()
    else:
        assert (await lab.run())["fresh_node_empty"]
    assert not owned
