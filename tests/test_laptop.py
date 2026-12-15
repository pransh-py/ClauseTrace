"""Exercise the optional server with isolated loopback HTTP only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from contextlib import contextmanager

import pytest

from clausetrace.laptop import Reader, parse, render, endpoint, ALIAS, ReaderError


def result(**changes):
    return {**dict(content="A\n[2]", model=ALIAS, stop_type="eos", truncated=False,
                   tokens_evaluated=119, tokens_predicted=5), **changes}


@pytest.mark.parametrize("url",["http://example.org","https://example.org","http://laptop.xyz.ts.net",
                                "http://127.0.0.1:1234/extra","https://user@pc.test.ts.net",
                                "https://pc.test.ts.net.attacker.test","https://pc.test.ts.net/?k=1",
                                "http://127.0.0.1:0","http://localhost:8080"])
def test_unapproved_address(url):
    with pytest.raises(ValueError):
        endpoint(url)


def test_valid_private_addresses():
    assert endpoint("https://laptop.test.ts.net") == ("laptop.test.ts.net",443,True)
    assert endpoint("http://127.0.0.1:8828") == ("127.0.0.1",8828,False)


@pytest.mark.parametrize("change", [
    {"content":"A"}, {"content":"B\n[0]"}, {"content":"B\n[3]"}, {"content":"B\n[01]"},
    {"content":"C\n[1]"}, {"content":"A\n[1]\ncomment"}, {"content":None},
    {"model":"unrelated"}, {"stop_type":"limit"}, {"truncated":True}, {"tokens_evaluated":False},
    {"tokens_predicted":0}, {"tokens_predicted":500}, {"stop_type":"none"},
])
def test_invalid_answer(change):
    with pytest.raises(ReaderError):
        parse(result(**change), [3,5])


def test_label_and_citation_positions():
    assert parse(result(),[3,5]) == ("Entailment",[5])
    assert parse(result(content="C"),[3,5]) == ("NotMentioned",[])
    assert parse(result(content="B\n[11]"),list(range(25,38)))==("Contradiction",[35])
    prompt=render("Statement",[1,0],["First","Second"])
    assert "[1] Second\n[2] First\nStatement\nStatement\nAnswer:" in prompt
    assert prompt.endswith("<think>\n\n</think>\n\n")


@contextmanager
def serve(status=200, payload=None):
    seen=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_POST(self):
            request=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path, self.headers["Authorization"], request))
            self.send_response(status)
            if status==302:
                self.send_header("Location","http://127.0.0.1:1")
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(payload or json.dumps(result()).encode())

    with ThreadingHTTPServer(("127.0.0.1",0), Handler) as srv:
        thread=threading.Thread(target=srv.serve_forever,args=(.01,),daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{srv.server_port}",seen
        finally:
            srv.shutdown()
            thread.join()


def test_reading_has_no_ambient_proxy_or_identity(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY","http://127.0.0.1:1")
    with serve() as (url, seen):
        answer,cited,usage=Reader(url,"k"*64).classify("Claim?",[1,0],["Alpha","Beta"])
        assert answer=="Entailment" and cited==[0] and usage["input_tokens"]==119
        (path,auth,body),=seen
        assert path=="/completion" and auth=="Bearer "+"k"*64
        assert body["temperature"]==0 and not body["cache_prompt"] and not body["stream"]
        assert body["n_predict"]==16 and "grammar" in body


@pytest.mark.parametrize("status,payload",[(302,None),(429,None),(503,None),(200,b"not json"),
                                           (200,b"X"*160000),(200,b'{"content":"x","content":"y"}')])
def test_errors_never_expose_credentials_or_switch_providers(status,payload):
    with serve(status,payload) as (url, seen):
        with pytest.raises(ReaderError) as err:
            Reader(url,"k"*64).classify("My statement",[0,1],["A","B"])
        assert len(seen)==1
        assert "My statement" not in str(err.value) and "k"*64 not in str(err.value)
