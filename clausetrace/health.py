"""Wait for a verified Bolt query on this deployment's node."""
import asyncio
from .graph import EvidenceGraph


async def check():
    for i in range(30):
        graph = EvidenceGraph("ct_health")
        try:
            await graph.graph.initialize()
            await graph.links()
            print("HydraDB and SelfGraph ready")
            return
        except Exception:
            if i == 29:
                raise
            await asyncio.sleep(1)
        finally:
            await graph.close()


if __name__ == "__main__":
    asyncio.run(check())
