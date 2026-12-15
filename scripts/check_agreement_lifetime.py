"""Exercise two separate loopback review processes and interrupt a read on the first."""

import argparse
import base64
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

import httpx


def check(port):
    api = f"http://127.0.0.1:{port}/api/agreements"
    headers = {"x-clausetrace": "1"}
    with (
        httpx.Client(headers=headers, trust_env=False, timeout=90) as a,
        httpx.Client(headers=headers, trust_env=False, timeout=90) as b,
    ):
        keys = [secrets.token_hex(12) for _ in range(2)]
        try:
            for client, tag in zip([a, b], keys):
                body = f"NDA effective 2024-01-02\n1. No copying of {tag} is allowed under these terms."
                r = client.post(
                    api,
                    json={
                        "documents": [
                            dict(name="same.txt", data=base64.b64encode(body.encode()).decode())
                        ]
                    },
                )
                r.raise_for_status()
                client.headers["x-workspace"] = r.json()["key"]
            for client, tag, other in ((a, keys[0], keys[1]), (b, keys[1], keys[0])):
                r = client.post(api, json={"as_of": "2025-06-01"})
                if r.status_code != 200 or other in r.text or tag not in r.text:
                    raise RuntimeError("Isolation failed")
            print("Two simultaneous uploads · same filename · different content")
            print("Each workspace returned only its own text.")
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(a.post, api, json={"question": "Who is allowed to make copies?"})
                time.sleep(0.3)
                if future.done():
                    raise RuntimeError("No overlap during inference")
                end = a.delete(api)
                result = future.result()
                stale = a.get(api)
                other = b.post(api, json={"as_of": "2025-06-01"})
                print("End A during inference    HTTP", end.status_code, end.text)
                print("Interrupted answer A      HTTP", result.status_code)
                print("Revoked access A          HTTP", stale.status_code)
                print("Independent review B      HTTP", other.status_code)
                if not (
                    end.status_code == 200
                    and end.json()["cleanup"]
                    and result.status_code == stale.status_code == 401
                    and other.status_code == 200
                ):
                    raise RuntimeError("Immediate disposal or revocation incomplete")
        finally:
            for client in (a, b):
                if "x-workspace" in client.headers:
                    client.delete(api)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8047)
    check(parser.parse_args().port)
