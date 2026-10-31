import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from sd_mcp import client

PNG = b"\x89PNG\r\n\x1a\nfake"


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append(body)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode())

    def log_message(self, *a):
        pass


@pytest.fixture()
def fake_server(monkeypatch):
    _Handler.seen = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SD_URL", f"http://127.0.0.1:{srv.server_port}")
    yield _Handler
    srv.shutdown()


def test_build_prompt_nests_steps_and_embeds_seed():
    p = client.build_prompt("a fox", "blurry", 7, 2)
    text, tag = p.split("<sd_cpp_extra_args>")
    assert text == "a fox"
    extra = json.loads(tag.removesuffix("</sd_cpp_extra_args>"))
    assert extra == {"seed": 7, "sample_params": {"sample_steps": 2}, "negative_prompt": "blurry"}
    assert "negative_prompt" not in json.loads(client.build_prompt("x", "", 1, 4).split(">", 1)[1].split("</")[0])


@pytest.mark.parametrize("w,h", [(500, 512), (512, 128), (2048, 512)])
def test_validate_size_rejects_bad(w, h):
    with pytest.raises(client.SDError):
        client.validate_size(w, h)


def test_generate_roundtrip(fake_server):
    png, seed = client.generate("a fox", seed=5, steps=3)
    assert png == PNG and seed == 5
    sent = fake_server.seen[0]
    assert sent["size"] == "512x512" and sent["response_format"] == "b64_json"
    assert '"sample_steps": 3' in sent["prompt"]


def test_generate_unreachable(monkeypatch):
    monkeypatch.setenv("SD_URL", "http://127.0.0.1:9")
    with pytest.raises(client.SDError, match="cannot reach"):
        client.generate("a fox")


def test_empty_prompt_and_steps_rejected():
    with pytest.raises(client.SDError):
        client.generate("  ")
    with pytest.raises(client.SDError):
        client.generate("x", steps=0)


def test_save_names_file_with_seed_and_slug(tmp_path, monkeypatch):
    monkeypatch.setenv("SD_OUTPUT_DIR", str(tmp_path))
    path = client.save(PNG, "A Red Fox, in snow!", 42)
    assert path.read_bytes() == PNG
    assert path.name.endswith("_s42_a-red-fox-in-snow.png")


def test_status_up_and_down(fake_server, monkeypatch):
    assert "is up" in client.status()
    monkeypatch.setenv("SD_URL", "http://127.0.0.1:9")
    assert "DOWN" in client.status(timeout=1)
