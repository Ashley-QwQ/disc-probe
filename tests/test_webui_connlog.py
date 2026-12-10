"""Opt-in connection diagnostics: off by default, and never a token, query or body."""
import json

from discprobe import webui_connlog
from discprobe.webui_connlog import ConnectionLog, redact


def test_off_unless_asked(monkeypatch):
    monkeypatch.delenv(webui_connlog.ENV, raising=False)
    assert ConnectionLog.from_env() is None


def test_redacts_tokens_and_queries():
    assert redact("/home/preview.js?_dp_retry=1-2") == "/home/preview.js"
    assert redact("/api/state?media=cd&token=secret") == "/api/state"
    assert redact("/phone/AbCdEfGhIjKlMnOpQrStUvWx/photo") == "/phone/*"
    assert redact("/api/photos/0123456789abcdef/raw") == "/api/photos/*"
    assert redact("/api/phone-devices/dev-1") == "/api/phone-devices/*"
    assert redact("/api/jobs/" + "a" * 32) == "/api/jobs/*"
    assert redact("/api/jobs/j-12") == "/api/jobs/j-12"


def test_writes_one_json_line_per_event(tmp_path, monkeypatch):
    path = tmp_path / "conn.jsonl"
    monkeypatch.setenv(webui_connlog.ENV, str(path))
    log = ConnectionLog.from_env()
    conn = log.next_id()
    log.write("accept", conn, admitted=True)
    log.write("end", conn, status=200)
    log.close()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["event"] for row in rows] == ["accept", "end"]
    assert all(row["conn"] == conn for row in rows)
