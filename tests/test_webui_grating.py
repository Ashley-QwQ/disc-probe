"""The web page's grating card route: argument checks, picture upload, read-back. No solver, no drive."""
import http.client
import io
import json
import threading

from PIL import Image
import pytest

from discprobe import webui
from tests.iso_fixture import write_checked_iso


def png(size=(8, 6), mode="RGBA"):
    out = io.BytesIO()
    Image.new(mode, size, (200, 40, 40, 255) if mode == "RGBA" else (200, 40, 40)).save(out, "PNG")
    return out.getvalue()


def pictures(root, n=2):
    ids = []
    folder = root / webui.GRATING_DIR
    folder.mkdir(exist_ok=True)
    for i in range(n):
        ids.append(f"{i:032x}")
        (folder / f"{ids[-1]}.png").write_bytes(png())
    return ids


def request(root, **args):
    base = dict(pictures=pictures(root), angles=[0, 6], geo="results/geo-X-20261201-000000/summary.json",
                output="iso/card.iso")
    return dict(action="gratingcard", media="dvd", args={**base, **args})


def test_command_builds_the_core_arguments(tmp_path):
    argv, drive = webui.command(request(tmp_path, titles=["Open", "Shut"], axis="y", centre=[39, 0], width=24, lang="zh"),
                                tmp_path, [])
    assert drive is None
    tail = argv[argv.index("gratingcard") + 1:]
    folder = tmp_path / webui.GRATING_DIR
    assert tail[:2] == [str(folder / f"{0:032x}.png"), str(folder / f"{1:032x}.png")]
    assert tail[2:] == ["--angles", "0.0", "6.0", "--titles", "Open", "Shut", "--axis", "y",
                        "--geo", str((tmp_path / "results/geo-X-20261201-000000/summary.json").resolve()),
                        "--output", str((tmp_path / "iso/card.iso").resolve()),
                        "--centre", "39.0", "0.0", "--width", "24.0", "--lang", "zh", "--json"]


@pytest.mark.parametrize("change", [
    dict(pictures=["../x"]), dict(pictures=[f"{9:032x}", f"{8:032x}"]), dict(angles=[0]), dict(angles=[0, 16]),
    dict(angles=[0, float("nan")]), dict(angles=[0, True]), dict(titles=["-x", "y"]), dict(titles=["a"]),
    dict(titles=["a\nb", "c"]), dict(axis="z"), dict(geo="latest"), dict(output="iso/card.png"),
    dict(output="elsewhere/card.iso"), dict(output="../card.iso"), dict(centre=[1]), dict(width=0), dict(lang="fr"),
])
def test_command_refuses_bad_requests(tmp_path, change):
    with pytest.raises(webui.APIError):
        webui.command(request(tmp_path, **change), tmp_path, [])


def test_command_refuses_other_media_drives_and_flags(tmp_path):
    for payload in (dict(request(tmp_path), media="cd"), dict(request(tmp_path), drive="H:"),
                    {**request(tmp_path), "args": {**request(tmp_path)["args"], "replay": "x.npz"}}):
        with pytest.raises(webui.APIError):
            webui.command(payload, tmp_path, [dict(id="H:")])


def test_upload_read_back_and_space_over_http(tmp_path):
    backend = webui.Backend(tmp_path, drive_provider=lambda: [])
    server = webui.Server(backend, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        c.request("POST", "/api/grating-picture", png((5, 7)), {"Content-Type": "image/png"})
        reply = c.getresponse()
        saved = json.loads(reply.read())
        assert reply.status == 200 and (saved["width"], saved["height"]) == (5, 7)
        with Image.open(tmp_path / webui.GRATING_DIR / (saved["id"] + ".png")) as kept:
            assert kept.mode == "RGBA" and kept.size == (5, 7)
        c.request("POST", "/api/grating-picture", b"not a picture", {"Content-Type": "image/png"})
        reply = c.getresponse(); reply.read()
        assert reply.status == 400
        c.request("POST", "/api/grating-picture", png(), {"Content-Type": "text/plain"})
        reply = c.getresponse(); reply.read()
        assert reply.status == 415

        (tmp_path / "iso").mkdir()
        write_checked_iso(tmp_path / "iso/card.iso", bytes(4096))
        c.request("GET", "/api/grating-card?iso=iso/card.iso")
        reply = c.getresponse(); reply.read()
        assert reply.status == 404                        # an ISO, but not a grating card
        (tmp_path / "iso/card.view.md").write_text("# 怎么看\n- +6°  闭眼\n", encoding="utf-8")
        (tmp_path / "iso/card.preview.png").write_bytes(png())
        c.request("GET", "/api/grating-card?iso=iso/card.iso")
        card = json.loads(c.getresponse().read())
        assert card == dict(path="iso/card.iso", bytes=4096, sectors=2, viewing_guide="# 怎么看\n- +6°  闭眼\n", preview=True)
        c.request("GET", "/api/grating-preview?iso=iso/card.iso")
        reply = c.getresponse()
        assert reply.status == 200 and reply.getheader("Content-Type") == "image/png" and reply.read() == png()
        c.request("GET", "/api/grating-preview?iso=../card.iso")
        reply = c.getresponse(); reply.read()
        assert reply.status == 400
        c.request("GET", "/api/grating-space")
        space = json.loads(c.getresponse().read())
        assert space["free_bytes"] > 0 and space["folder"].endswith("iso")
        c.close()
    finally:
        backend.close(); server.shutdown(); server.server_close(); thread.join()
