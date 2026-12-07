"""Exercise renderer negotiation without requiring a GUI on the test host."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

from discprobe import native_app, webui
import pytest


def test_missing_webview2_reuses_browser_service(tmp_path, monkeypatch, capsys):
    record = dict(port=8765, token="local", mode="local-only")
    monkeypatch.setattr(native_app, "service", lambda config: record)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(native_app, "user_state", lambda: tmp_path)
    # Simulate pywebview falling back to its legacy Windows renderer.
    class Event:
        def __iadd__(self, handler):
            self.handler = handler
            return self
    events = SimpleNamespace(initialized=Event(), closing=Event())
    def start(*args, **kwargs):
        assert kwargs["gui"] == "edgechromium"
        assert events.initialized.handler("mshtml") is False
    monkeypatch.setitem(sys.modules, "webview", SimpleNamespace(
        create_window=lambda *args, **kw: SimpleNamespace(events=events), start=start, settings={}))
    opened = Mock()
    monkeypatch.setattr(native_app.web_instance, "_open", opened)
    native_app.launch({"mode": "local-only"})
    opened.assert_called_once_with("http://127.0.0.1:8765/home/?token=local")
    assert "WebView2 Runtime" in capsys.readouterr().err


@pytest.mark.parametrize("action", sorted(webui.DRIVE_ACTIONS))
def test_mac_drive_actions_explain_offline_mode(action, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(webui.APIError, match="Mac 暂不支持接光驱"):
        webui.command({"action": action}, Path.cwd(), [])
