#!/usr/bin/env python3
"""Fetch public NDA examples or replay a complete, line-numbered web export.

Full agreements stay in ignored .local/nda-examples, never in the fixture.
For SEC requests set --user-agent to your real organization/contact as requested
by SEC fair-access policy. A 403/429 aborts; there is no retry or bypass.
The --web-export path accepts complete exports from an authorized web reader;
its bytes are preserved alongside the text and identified as reader exports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests/fixtures/nda_examples.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class BodyText(HTMLParser):
    """Keep body text, paragraph breaks and table-cell separation, including footers."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.body = False
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.body = True
        if tag in {"script", "style"}:
            self.skip += 1
        if self.body and tag in {"p", "div", "tr", "br", "hr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip -= 1
        if self.body and tag in {"p", "div", "tr"}:
            self.parts.append("\n")
        if self.body and tag in {"td", "th"}:
            self.parts.append("\t")
        if tag == "body":
            self.body = False

    def handle_data(self, data):
        if self.body and not self.skip:
            self.parts.append(data)


def html_text(data: bytes) -> str:
    parser = BodyText()
    parser.feed(data.decode("utf-8"))
    return (
        "\n".join(
            re.sub(r"[ \t\r\f\v]+", " ", line).strip()
            for line in "".join(parser.parts).replace("\xa0", " ").splitlines()
        ).strip()
        + "\n"
    )


def web_documents(data: bytes) -> list[str]:
    """Validate every numbered line is present, then drop only reader metadata."""
    documents = []
    for block in re.split(r"\n-{20,}\n", data.decode("utf-8")):
        expected = re.search(r"Total lines: (\d+)", block)
        numbered = re.findall(r"^L(\d+): ?(.*)$", block, re.MULTILINE)
        if not expected:
            continue
        if [int(n) for n, _ in numbered] != list(range(int(expected.group(1)))):
            raise ValueError("Incomplete web export; do not use a truncated agreement")
        # Line zero is the EDGAR file-type/filename wrapper, not contract text.
        documents.append("\n".join(text for _, text in numbered[1:]).strip() + "\n")
    return documents


def split_documents(example: dict, documents: list[str]) -> list[str]:
    if example.get("split_heading"):
        if len(documents) != 1:
            raise ValueError("Expected one combined exhibit")
        text = documents[0]
        offset = text.index(example["split_heading"])
        # EXECUTION VERSION immediately precedes the amendment heading.
        previous = text.rfind("EXECUTION VERSION", 0, offset)
        if previous >= 0 and not text[previous:offset].replace("EXECUTION VERSION", "").strip():
            offset = previous
        return [text[:offset].strip() + "\n", text[offset:].strip() + "\n"]
    return documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id")
    parser.add_argument("--web-export", type=Path)
    parser.add_argument("--user-agent", help="Real organization and contact for SEC fair access")
    parser.add_argument(
        "--verify", action="store_true", help="Check existing files against the independent fixture"
    )
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    example = next((item for item in manifest["examples"] if item["id"] == args.id), None)
    if example is None:
        parser.error("Unknown example ID")
    directory = ROOT / ".local/nda-examples" / args.id
    directory.mkdir(parents=True, exist_ok=True)
    documents = []
    if not args.verify:
        if args.web_export:
            data = args.web_export.read_bytes()
            documents = web_documents(data)
            source = directory / "source.web.txt"
            if source.resolve() != args.web_export.resolve():
                source.write_bytes(data)
        else:
            if not args.user_agent:
                parser.error("--user-agent is required for network fetches; use a real contact")
            for index, url in enumerate(dict.fromkeys(doc["url"] for doc in example["documents"])):
                with urlopen(
                    Request(url, headers={"User-Agent": args.user_agent}), timeout=30
                ) as response:
                    data = response.read()
                (directory / f"source-{index + 1:02}.html").write_bytes(data)
                documents.append(html_text(data))
                time.sleep(0.2)
        documents = split_documents(example, documents)
        if len(documents) != len(example["documents"]):
            raise ValueError("Source/document count mismatch")
        for specification, document in zip(example["documents"], documents):
            (directory / specification["file"]).write_text(document, encoding="utf-8")
    for doc in example["documents"]:
        data = (directory / doc["file"]).read_bytes()
        actual = sha256(data)
        expected = doc.get("text_sha256")
        # HTML and reader renderers differ in whitespace. Never silently call
        # either byte-identical; the frozen reader-text hash is explicit.
        if expected and actual != expected:
            raise ValueError(
                f"{doc['file']}: text hash differs ({actual}); inspect formatting/source drift"
            )
        text = re.sub(r"\s+", " ", data.decode())
        for anchor in doc.get("anchors", []):
            if re.sub(r"\s+", " ", anchor) not in text:
                raise ValueError(f"Missing independent anchor: {anchor}")
        print(f"{directory / doc['file']} sha256={actual}")


if __name__ == "__main__":
    main()
