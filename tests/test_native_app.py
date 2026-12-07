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
    events = SimpleNamespace(initialized=Event(), shown=Event(), closing=Event())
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


@pytest.mark.parametrize("edge", range(1, 9))
def test_frame_drag_keeps_client_ratio(edge):
    from discprobe import native_frame as nf
    frame = (16, 39)
    rect = (100, 50, 1100 + edge * 37, 700 + edge * 11)
    left, top, right, bottom = nf.fit_aspect(rect, edge, frame)
    cw, ch = right - left - frame[0], bottom - top - frame[1]
    assert abs(cw / ch - nf.RATIO) < 2 / ch
    # The edges opposite the dragged one stay where they were.
    from_left = edge in (nf.LEFT, nf.TOPLEFT, nf.BOTTOMLEFT)
    from_top = edge in (nf.TOP, nf.TOPLEFT, nf.TOPRIGHT)
    assert (right if from_left else left) == rect[2 if from_left else 0]
    assert (bottom if from_top else top) == rect[3 if from_top else 1]
    assert nf.fit_aspect((0, 0, 200, 300), nf.BOTTOMRIGHT, frame, min_w=760)[2] == 760 + frame[0]


def test_opening_window_fits_work_area():
    from discprobe import native_frame as nf
    frame, work = (16, 60), (0, 0, 2752, 1870)
    left, top, right, bottom = nf.place_in((256, 245, 2634, 1927), frame, work)
    assert left >= 0 and top >= 0 and right <= work[2] and bottom <= work[3]
    assert abs((right - left - frame[0]) / (bottom - top - frame[1]) - nf.RATIO) < 0.005
    fits = (100, 100, 1216, 100 + round(1100 / nf.RATIO) + frame[1])
    assert nf.place_in(fits, frame, work) == fits
