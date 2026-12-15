"""Time a complete preview in a new disposable session on a loopback test app."""
import json
import os
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit

import httpx


def run(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port
            or parsed.username or parsed.password or parsed.path != "/" or parsed.query or parsed.fragment):
        raise ValueError("Use a disposable local application at http://127.0.0.1 with a port")
    with httpx.Client(base_url=url,headers={"X-ClauseTrace":"1"},timeout=10,trust_env=False) as client:
        session = client.post("/api/session",json={}).raise_for_status().json()
        client.headers["X-Review-ID"] = session["generation"]
        version = session["version"]
        try:
            for count in (5,24):
                for n in range(5,count):
                    row = dict(recipient="Sample",role=("lender","purchaser","other")[n%3],
                               file="Fictional",date_on="2014-07-03")
                    request = dict(action="add",entry=row,version=version)
                    version = client.post("/api/change",json=request).raise_for_status().json()["version"]
                elapsed = []
                request = dict(version=version,action="preview",evidence=dict(closing=True))
                for i in range(35):
                    start = perf_counter()
                    response = client.post("/api/change",json=request).raise_for_status()
                    ms = (perf_counter()-start)*1000
                    obj = response.json()
                    if (obj["version"]!=version or obj["newly_ready"]!=["A01","A02"]
                            or len(obj["rows"])!=count):
                        raise ValueError("Unexpected preview response")
                    if i>=4:
                        elapsed.append(ms)
                print(json.dumps(dict(count=count,previews=len(elapsed),median_ms=round(median(elapsed),3),
                            gains=[item["gain"] for item in obj["alternatives"]],response_bytes=len(response.content))))
        finally:
            client.delete("/api/session").raise_for_status()


if __name__=="__main__":
    run(os.environ["CT_SITE"])
