"""Operator-only demo. The server receives only a fixed, published claim and numbered excerpts."""
import asyncio
import json
from time import perf_counter

from clausetrace import terms
from clausetrace.config import HOME
from clausetrace.engine import Engine, Encoder
from clausetrace.laptop import Reader, ALIAS, ReaderError
from clausetrace.prepare import verify_models

CLAIM = "The receiving party must destroy every copy after a written request, including routine backups."


async def main():
    reader = Reader.from_env()
    verify_models()
    engine = Engine(HOME / "reader")
    engine.answerer = reader
    engine.encoder = Encoder()
    try:
        doc, refs = terms.read()
        start = perf_counter()
        await engine.index(doc)
        setup = (perf_counter() - start)*1000
        result = await terms.check(engine, CLAIM, doc, refs)
        readings = {}
        for arm, item in result["contexts"].items():
            readings[arm] = {
                "label": item["label"], "source_tokens": item["tokens"],
                "retrieval_ms": item["retrieval_ms"], "inference_ms": item["inference_ms"],
                "citations": [{"text":refs[i]["text"],"link":terms.PAGE+"#L"+str(refs[i]["line"])}
                              for i in item["citation_ids"]],
                "retrieval_path":item["path"],"metered_api_usd":0.0}
        print(json.dumps({"source": terms.PAGE, "model_alias": ALIAS,
                          "claim": CLAIM, "index_ms":setup, "readings":readings,
                          "benchmark":False}, indent=2))
    finally:
        await engine.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ReaderError as exc:
        raise SystemExit(str(exc)) from None
