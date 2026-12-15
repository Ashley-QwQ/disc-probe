"""Saved per-photo readings: a read with them gives exactly what a cold read gives, and adding a photo reads only it.

Also: deleting photos, one photo read per run at a time, and the reader's banded log blur."""
import json
import math
import re
import shutil
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image, ImageOps
import pytest

from discprobe import pcal, photo, webui

GREYS = (60, 120, 180, 220)


def make_run(root, name="geo-test"):
    folder = root / "results" / name
    (folder / "photos").mkdir(parents=True)
    (folder / "summary.json").write_text(json.dumps(dict(identity=dict(drive="test path"), fit=dict(u=1, v=2))),
                                         encoding="utf-8")
    return folder


def shots(folder):
    """Small, distinct photos stored as the web page stores them; their grey picks the synthetic pattern."""
    out = []
    for grey in GREYS:
        image = folder / "photos" / f"{grey:032x}.png"
        Image.new("RGB", (64, 48), (grey, grey - 20, grey - 40)).save(image)
        image.with_suffix(".json").write_text(json.dumps(dict(id=image.stem, name=f"照片 {grey}.png")), encoding="utf-8")
        out.append((image.stem, image))
    return out


def synthetic_polar(L, c, seed):
    """The target as the reader sees it after its geometry stages (as in test_pcal_phi): the real L scan,
    votes, leave-one-out and phi(r) then make a genuine reading, with every key and type a photo gives."""
    design = pcal.design_burn()
    radii = np.arange(pcal.R_MIN, pcal.R_MAX + 1e-6, pcal.DR)
    T = pcal._template_f(design, radii)
    nt = T.shape[1]
    k = np.fft.rfftfreq(nt, 1 / nt)
    G = np.zeros((3,) + T.shape, np.float32)
    for i, r in enumerate(radii):
        shift = (c + L / r) / (2 * math.pi) * nt
        row = np.fft.irfft(np.fft.rfft(T[i]) * np.exp(-2j * math.pi * k * shift / nt), n=nt)
        for ch, gain in enumerate((1.0, -0.6, 0.4)):
            G[ch, i] = gain * row
    G += np.random.default_rng(seed).normal(0, 0.6, G.shape).astype(np.float32)
    return radii, G, np.ones(T.shape, bool)


@pytest.fixture
def reader(monkeypatch):
    """The real reader from the L scan on; each photo's grey chooses its own L, rotation and noise."""
    patterns = {g: synthetic_polar(-0.65 + 0.002 * i, 0.3 * i, seed=i) for i, g in enumerate(GREYS)}
    monkeypatch.setattr(pcal, "initial_h", lambda *a, **k: ([np.eye(3)], {"hough": 1.0}))
    monkeypatch.setattr(pcal, "refine_with_rings",
                        lambda lg, H, d, log=None: (H, {"ring_points": 300, "ring_rms_mm": 0.05, "ring_frac": 0.9}))

    def prepare(lg, H, design=None):
        lg = lg.part(np.float32([0, 63]), np.float32([0, 47]))[0]
        grey = min(GREYS, key=lambda g: abs(math.log(g + 2.0) - float(lg[..., 0].mean())))
        return patterns[grey]
    monkeypatch.setattr(pcal, "prepare_polar", prepare)
    calls = []
    real = pcal.read_photo

    def counted(image, *a, **k):
        calls.append(int(image[0, 0, 0]))
        return real(image, *a, **k)
    monkeypatch.setattr(pcal, "read_photo", counted)
    return calls


def saved(folder):
    """photo.json and phi.json as text, without what differs between two folders or two reads by design."""
    out = {}
    for name in ("photo.json", "phi.json"):
        path = folder / name
        if path.exists():
            text = path.read_text(encoding="utf-8")
            for form in (str(folder), json.dumps(str(folder))[1:-1]):
                text = text.replace(form, "<RUN>")
            out[name] = re.sub(r'"read_id": "[0-9a-f]{16}"', '"read_id": "<ID>"', text)
    return out


def result_text(result, folder):
    text = json.dumps(result, ensure_ascii=False)
    for form in (str(folder), json.dumps(str(folder))[1:-1]):
        text = text.replace(form, "<RUN>")
    return text


@pytest.mark.parametrize("phi", [False, True])
def test_adding_a_photo_reads_only_it_and_matches_a_cold_read(tmp_path, monkeypatch, reader, phi):
    warm = make_run(tmp_path / "warm")
    cold = make_run(tmp_path / "cold")
    inputs = shots(warm)
    cold_inputs = shots(cold)
    extra = lambda folder: dict(phi_out=str(folder / "phi.json")) if phi else {}

    first = photo.analyze(warm, "dvd", inputs[:2], **extra(warm))
    assert sorted(reader) == [60, 120] and (warm / photo.READING_CACHE).is_dir()
    assert first["per_photo"][0]["status"] == "ok"
    reader.clear()
    grown = photo.analyze(warm, "dvd", inputs, **extra(warm))
    assert sorted(reader) == [180, 220], "only the new photos are read"

    reader.clear()
    monkeypatch.setenv("DISCPROBE_PHOTO_CACHE", "0")
    fresh = photo.analyze(cold, "dvd", cold_inputs, **extra(cold))
    assert len(reader) == 4 and not (cold / photo.READING_CACHE).exists()
    assert result_text(grown, warm) == result_text(fresh, cold)
    assert saved(warm) == saved(cold)
    assert grown["verdict"] == "ok" and len(grown["per_photo"]) == 4

    # all of them saved: nothing is read, and still the same
    monkeypatch.delenv("DISCPROBE_PHOTO_CACHE")
    reader.clear()
    again = photo.analyze(warm, "dvd", inputs, **extra(warm))
    assert reader == [] and result_text(again, warm) == result_text(fresh, cold) and saved(warm) == saved(cold)


def test_anything_the_reader_is_given_makes_a_new_reading(tmp_path, monkeypatch):
    folder = make_run(tmp_path)
    inputs = shots(folder)[:2]
    reading = dict(status="ok", L_mm=-0.65, residual_curve=[(27.0, 0.01)], c_deg=1.0)
    with patch.object(pcal, "read_photo", return_value=reading) as read:
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 2
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 2
        photo.analyze(folder, "dvd", inputs, phi_out=str(folder / "phi.json"))     # phi(r) asked for too
        assert read.call_count == 4
        photo.analyze(folder, "cd", inputs)                                         # other media
        assert read.call_count == 6
        photo.analyze(folder, "dvd", inputs, rings_mm=[27.0, 31.0, 35.0, 39.0, 44.0, 50.5, 56.5])
        assert read.call_count == 8
        monkeypatch.setattr(pcal, "reader_version", lambda: "v1")                  # another reader
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 10
        monkeypatch.undo()
        monkeypatch.setattr(photo, "_CODE_SHA", "0" * 64)                          # changed reader source
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 12
        monkeypatch.undo()
        photo.analyze(folder, "dvd", inputs)                                        # nothing changed
        assert read.call_count == 12
        # a changed photo is another photo
        Image.new("RGB", (64, 48), (1, 2, 3)).save(inputs[0][1])
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 13


def test_a_saved_reading_that_does_not_match_is_not_used(tmp_path):
    folder = make_run(tmp_path)
    inputs = shots(folder)[:1]
    with patch.object(pcal, "read_photo", return_value=dict(status="ok", L_mm=-0.65)) as read:
        photo.analyze(folder, "dvd", inputs)
        [entry] = (folder / photo.READING_CACHE).glob("*.json")
        data = json.loads(entry.read_bytes())
        data["key"]["input_sha256"] = "0" * 64                    # copied in from another photo
        entry.write_text(json.dumps(data), encoding="utf-8")
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 2
        entry.write_text("{not json", encoding="utf-8")            # cut short
        photo.analyze(folder, "dvd", inputs)
        assert read.call_count == 3
        assert json.loads(entry.read_bytes())["key"]["input_sha256"] != "0" * 64


def test_readings_json_cannot_give_back_are_not_saved(tmp_path):
    folder = make_run(tmp_path)
    inputs = shots(folder)[:1]
    odd = dict(status="ok", L_mm=np.float64(-0.65))               # a numpy number: JSON would make it a float
    with patch.object(pcal, "read_photo", return_value=odd) as read:
        photo.analyze(folder, "dvd", inputs)
        photo.analyze(folder, "dvd", inputs)
    assert read.call_count == 2 and not list((folder / photo.READING_CACHE).glob("*.json"))


def test_long_side_from_the_header_is_the_decoded_long_side(tmp_path):
    """Saved readings are looked up before decoding: the focal length must come from the header alone."""
    path = tmp_path / "turned.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6                                                 # rotate 90 degrees on display
    exif.get_ifd(0x8769)[0xA405] = 26
    Image.new("RGB", (80, 50), (90, 100, 110)).save(path, exif=exif)
    with Image.open(path) as original:
        header = max(original.size)
        decoded = photo._decode_rgb(original, ImageOps)
    with Image.open(path) as original:
        expected = np.asarray(ImageOps.exif_transpose(original).convert("RGB"))
    assert decoded.shape == (80, 50, 3) and header == max(decoded.shape[:2])
    assert np.array_equal(decoded, expected)
    for mode in ("P", "RGBA", "L"):
        other = tmp_path / f"{mode}.png"
        Image.new("RGB", (30, 20), (10, 200, 30)).convert(mode).save(other)
        with Image.open(other) as a, Image.open(other) as b:
            assert np.array_equal(photo._decode_rgb(a, ImageOps), np.asarray(ImageOps.exif_transpose(b).convert("RGB")))


@pytest.mark.parametrize("sigma", [0.5, 1.3, 3.7])
@pytest.mark.parametrize("rows", [1, 7, 64, 512])
def test_banded_log_blur_is_bit_identical(sigma, rows):
    rgb8 = np.random.default_rng(5).integers(0, 256, (203, 151, 3), dtype=np.uint8)
    whole = np.log(cv2.GaussianBlur(rgb8.astype(np.float32), (0, 0), sigma) + 2.0)
    banded = pcal._log_blur(rgb8, sigma, rows=rows)
    assert banded.dtype == np.float32 and np.array_equal(whole.view(np.uint32), banded.view(np.uint32))


def test_log_cache_holds_one_blur_at_a_time():
    rgb8 = np.random.default_rng(3).integers(0, 256, (40, 30, 3), dtype=np.uint8)
    cache = pcal._LogCache(rgb8)
    first = cache[0.5, 1]
    assert cache[0.5, 1] is first and set(cache) == {(0.5, 1)}
    cache[1.0, 2]
    assert set(cache) == {(1.0, 2)}
    where = np.float32([3, 20]), np.float32([4, 30])
    assert np.array_equal(cache[0.5, 1].part(*where)[0], first.part(*where)[0])   # made again: the same values
    assert set(cache) == {(0.5, 1)}


def test_only_the_part_looked_at_is_blurred_and_samples_stay_bit_identical():
    rgb8 = cv2.GaussianBlur(np.random.default_rng(1).integers(0, 256, (700, 901, 3), dtype=np.uint8), (0, 0), 1.1)
    radii = np.arange(pcal.R_MIN, pcal.R_MAX, pcal.DR)
    for sigma in (0.5, 1.3, 3.7):
        whole = pcal._log_blur(rgb8, sigma)
        image = pcal._LogImage(rgb8, sigma)
        # inside the frame, then moved and grown past it, then partly out on the left
        for px, x in ((3.0, 400.0), (3.2, 430.0), (6.0, 500.0), (3.0, 60.0)):
            H = np.array([[px, 0.2, x], [0.1, 0.9 * px, 350.0], [2e-4, -1e-4, 1.0]])
            assert np.array_equal(pcal.polar_sample(whole, H, radii), pcal.polar_sample(image, H, radii), equal_nan=True)
            if px == 3.0 and x == 400.0:
                assert image.image.shape[0] * image.image.shape[1] < 0.45 * 700 * 901


def test_only_large_photos_with_pixels_to_spare_are_made_smaller():
    assert pcal._shrink(60.0, 12.2e6) == 1                # a 12 MP photo, whatever the candidate
    assert pcal._shrink(39.9, 48.8e6) == 1                # half of it would be under 20 pixels per mm
    assert pcal._shrink(40.0, 48.8e6) == 2 and pcal._shrink(90.0, 200e6) == 4
    # A smooth picture gives the same samples from the half-size photo, asked for at the same positions.
    y, x = np.mgrid[0:600, 0:800].astype(np.float32)
    rgb8 = np.dstack([128 + 60 * np.sin(x / 40), 128 + 60 * np.cos(y / 50), 90 + x / 10]).astype(np.uint8)
    cache = pcal._LogCache(rgb8)
    H = np.array([[4.0, 0, 400.0], [0, 4.0, 300.0], [0, 0, 1.0]])
    radii = np.arange(pcal.R_MIN, pcal.R_MAX, pcal.DR)
    a, b = (pcal.polar_sample(cache[4.0, k], H, radii) for k in (1, 2))
    assert np.nanmax(np.abs(a - b)) < 0.01


# ---------------------------------------------------------------- removing photos, one read per run

def backend_with_photos(tmp_path, n=3):
    folder = make_run(tmp_path)
    backend = webui.Backend(tmp_path, drive_provider=lambda: pytest.fail("photo work must not enumerate drives"))
    rows = []
    for i in range(n):
        Image.new("RGB", (40, 30), (20 * i + 30, 40, 50)).save(path := tmp_path / f"p{i}.png")
        rows.append(backend.photos.upload("geo-test", path.read_bytes(), "image/png", f"p{i}.png"))
    return backend, folder, rows


@pytest.mark.parametrize("cores, env, asked, expected", [
    (2, None, None, 1), (4, None, None, 2), (12, None, None, 4), (64, None, None, 4), (None, None, None, 1),
    (2, "3", None, 3), (12, "x", None, 4), (12, "0", None, 4), (12, "2", 6, 6)])
def test_photo_threads_leave_room_and_can_be_set(monkeypatch, cores, env, asked, expected):
    monkeypatch.setattr(photo.os, "cpu_count", lambda: cores)
    if env is None:
        monkeypatch.delenv("DISCPROBE_PHOTO_THREADS", raising=False)
    else:
        monkeypatch.setenv("DISCPROBE_PHOTO_THREADS", env)
    assert photo.photo_threads(asked) == expected


def test_reader_runs_with_the_thread_budget_and_gives_back_opencv_s_own(tmp_path, monkeypatch, reader):
    folder = make_run(tmp_path)
    inputs = shots(folder)
    seen = []
    real = pcal.read_photo
    monkeypatch.setattr(pcal, "read_photo", lambda *a, **k: (seen.append(cv2.getNumThreads()), real(*a, **k))[1])
    before = cv2.getNumThreads()
    monkeypatch.setenv("DISCPROBE_PHOTO_THREADS", "1")
    photo.analyze(folder, "dvd", inputs[:2])
    assert seen == [1, 1] and cv2.getNumThreads() == before
    photo.run(SimpleNamespace(run=str(folder), media="dvd", photos=[str(p) for _, p in inputs[2:]], rings_mm=None,
                              burner=None, burn_path=None, burn_mode=None, disc_id=None, threads=2))
    assert seen == [1, 1, 2, 2] and cv2.getNumThreads() == before
    with pytest.raises(ValueError):
        photo.run(SimpleNamespace(run=str(folder), media="dvd", photos=[str(inputs[0][1])], rings_mm=None,
                                  burner=None, burn_path=None, burn_mode=None, disc_id=None, threads=0))


def test_photos_read_together_match_one_at_a_time(tmp_path, monkeypatch):
    """Real worker processes and the real reader; a copy, a bad file and the order are reported as before."""
    monkeypatch.setattr(photo, "PARALLEL_MIN_PIXELS", 1)
    monkeypatch.setattr(photo, "_free_memory", lambda: 64 * 2 ** 30)
    out, events = {}, {}
    for threads in (1, 3):
        folder = make_run(tmp_path / str(threads))
        inputs = shots(folder)
        rng = np.random.default_rng(2)
        for _, path in inputs[:1]:      # noise goes through the whole reader, which takes seconds
            Image.fromarray(rng.integers(0, 256, (90, 120, 3), dtype=np.uint8)).save(path)
        copy, bad = folder / "photos" / ("a" * 32 + ".png"), folder / "photos" / ("b" * 32 + ".png")
        shutil.copy(inputs[0][1], copy)
        bad.write_bytes(b"not a picture")
        seen = []
        monkeypatch.setattr(photo.ui, "event", lambda kind, seen=seen, **k: seen.append((kind, k)))
        ran = []
        real = photo._read_together

        def together(jobs, rings, threads, begin, done):
            real(jobs, rings, threads, begin, lambda digest, *a: (ran.append(digest), done(digest, *a)))
        monkeypatch.setattr(photo, "_read_together", together)
        result = photo.analyze(folder, "dvd", inputs + [(copy.stem, copy), (bad.stem, bad)], threads=threads)
        monkeypatch.setattr(photo, "_read_together", real)
        assert len(set(ran)) == len(ran) == (0 if threads == 1 else 4), "every new photo read in a process of its own"
        out[threads] = result_text(result, folder), saved(folder)
        events[threads] = [k["fraction"] for kind, k in seen if kind == "progress"]
    assert out[1] == out[3]
    assert [p["status"] for p in json.loads(out[3][0])["per_photo"]][4:] == ["duplicate_photo", "unreadable_image"]
    for fractions in events.values():
        assert fractions == sorted(fractions) and fractions[-1] == 1.0


def test_a_dead_reading_process_leaves_the_photos_to_be_read_one_at_a_time(tmp_path, monkeypatch, reader):
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool
    folder = make_run(tmp_path)

    class Pool:
        def __init__(self, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False

        def submit(self, *a):
            future = Future()
            future.set_exception(BrokenProcessPool("killed"))
            return future
    monkeypatch.setattr("concurrent.futures.ProcessPoolExecutor", Pool)
    monkeypatch.setattr(photo, "PARALLEL_MIN_PIXELS", 1)
    monkeypatch.setattr(photo, "_free_memory", lambda: 64 * 2 ** 30)
    result = photo.analyze(folder, "dvd", shots(folder), threads=4)
    assert len(reader) == 4 and result["verdict"] == "ok"


@pytest.mark.parametrize("mode", ["serial", "parallel", "broken"])
def test_stop_after_counts_new_failures_and_can_resume(tmp_path, monkeypatch, mode):
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool

    folder = make_run(tmp_path)
    first, second, third, last = shots(folder)
    copy = folder / "copy.png"
    shutil.copy(first[1], copy)
    bad = folder / "bad.png"
    bad.write_bytes(b"invalid photo")
    inputs = [first, ("copy", copy), ("bad", bad), second, third, last]
    called, submitted = [], []

    def read(image, *args, **kwargs):
        grey = int(image[0, 0, 0])
        called.append(grey)
        return dict(status="ok", L_mm=0.1) if grey == 220 else dict(status="no_rim")

    class Pool:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): return False

        def submit(self, fn, filename, *args):
            submitted.append(filename)
            future = Future()
            if mode == "broken" and len(submitted) == 2:
                future.set_exception(BrokenProcessPool("killed"))
            else:
                future.set_result(fn(filename, *args))
            return future

    monkeypatch.setattr(pcal, "read_photo", read)
    monkeypatch.setattr("concurrent.futures.ProcessPoolExecutor", Pool)
    monkeypatch.setattr(photo, "_free_memory", lambda: 64 * 2 ** 30)
    threads = 1 if mode == "serial" else 2
    first_read = photo.analyze(folder, "dvd", inputs, threads=threads, stop_after=2)
    assert called == [60, 120]
    assert submitted == ([] if threads == 1 else [str(first[1]), str(second[1])])
    assert first_read["stopped_early"] == dict(read=2, left=2, statuses={"no_rim": 2})
    assert [p["status"] for p in first_read["per_photo"]] == [
        "no_rim", "duplicate_photo", "unreadable_image", "no_rim", "not_read", "not_read"]
    record = json.loads((folder / "photo.json").read_bytes())
    assert record["photos"][-1]["input_sha256"] is None
    assert record["photos"][-1]["reason_zh"] == first_read["per_photo"][-1]["reason_zh"]
    assert len(list((folder / photo.READING_CACHE).glob("*.json"))) == 2

    called.clear()
    resumed = photo.analyze(folder, "dvd", inputs, threads=threads)
    assert called == [180, 220]
    assert "stopped_early" not in resumed and resumed["provisional_mm"] == 0.1
    fresh = make_run(tmp_path / "fresh")
    a, b, c, d = shots(fresh)
    cold = photo.analyze(fresh, "dvd", [a, ("copy", copy), ("bad", bad), b, c, d], threads=1, stop_after=0)
    assert result_text(resumed, folder) == result_text(cold, fresh)
    assert saved(folder)["photo.json"].replace(folder.name, fresh.name) == saved(fresh)["photo.json"]


def test_stop_after_honours_cached_ok_even_after_new_failures(tmp_path, monkeypatch):
    folder = make_run(tmp_path)
    inputs = shots(folder)
    calls = []

    def read(image, *args, **kwargs):
        grey = int(image[0, 0, 0])
        calls.append(grey)
        return dict(status="ok", L_mm=0.1) if grey == 220 else dict(status="no_rim")

    monkeypatch.setattr(pcal, "read_photo", read)
    photo.analyze(folder, "dvd", [inputs[0], inputs[-1]], threads=1)
    calls.clear()
    result = photo.analyze(folder, "dvd", inputs, threads=1, stop_after=1)
    assert calls == [120, 180]
    assert "stopped_early" not in result and result["provisional_mm"] == 0.1


@pytest.mark.parametrize("threads, photos, free_gib, expected", [
    (4, 20, 32, 4), (4, 2, 32, 2), (12, 20, 32, 12), (1, 20, 32, 1),
    (4, 20, 2, 2), (4, 20, 0.5, 1), (4, 20, None, 4)])
def test_photos_read_at_once_fit_the_cores_and_half_the_free_memory(monkeypatch, threads, photos, free_gib, expected):
    monkeypatch.setattr(photo, "_free_memory", lambda: None if free_gib is None else int(free_gib * 2 ** 30))
    assert photo.photo_workers(threads, [12_192_768] * photos) == expected


def test_delete_removes_the_photos_and_their_saved_readings_only(tmp_path):
    backend, folder, rows = backend_with_photos(tmp_path)
    inputs = [(r["id"], backend.photos.get("geo-test", r["id"])[0]) for r in rows]
    with patch.object(pcal, "read_photo", return_value=dict(status="ok", L_mm=-0.6)):
        photo.analyze(folder, "dvd", inputs)
    assert len(list((folder / photo.READING_CACHE).glob("*.json"))) == 3
    for bad in (["../x"], [rows[0]["id"], "../x"], [], "x", [1], ["F" * 32]):
        with pytest.raises(webui.APIError):
            backend.delete_photos(dict(run="geo-test", photos=bad))
    assert len(backend.photos.listing("geo-test")["photos"]) == 3, "a refused removal removes nothing"
    with pytest.raises(webui.APIError):
        backend.delete_photos(dict(run="geo-other", photos=[rows[0]["id"]]))
    assert backend.delete_photos(dict(run="geo-test", photos=[rows[0]["id"]])) == dict(
        removed=[rows[0]["id"]], already_gone=[], cancelled=[])
    assert [p["id"] for p in backend.photos.listing("geo-test")["photos"]] == [r["id"] for r in rows[1:]]
    assert not list((folder / "photos").glob(rows[0]["id"] + ".*"))
    left = [json.loads(p.read_bytes())["key"]["input_sha256"] for p in (folder / photo.READING_CACHE).glob("*.json")]
    assert sorted(left) == sorted(photo.hashlib.sha256(p.read_bytes()).hexdigest() for _, p in inputs[1:])
    # clear all: the page sends every id it shows
    backend.delete_photos(dict(run="geo-test", photos=[r["id"] for r in rows[1:]]))
    assert backend.photos.listing("geo-test")["photos"] == []
    assert not list((folder / photo.READING_CACHE).glob("*.json"))


def test_removing_a_photo_already_gone_removes_the_rest(tmp_path):
    """Removed in another tab first: the page could not clear it, because one missing id refused the request."""
    backend, folder, rows = backend_with_photos(tmp_path)
    backend.delete_photos(dict(run="geo-test", photos=[rows[1]["id"]]))
    done = backend.delete_photos(dict(run="geo-test", photos=[r["id"] for r in rows] + ["f" * 32]))
    assert done == dict(removed=[rows[0]["id"], rows[2]["id"]], already_gone=[rows[1]["id"], "f" * 32], cancelled=[])
    assert backend.photos.listing("geo-test")["photos"] == [] and not list((folder / "photos").iterdir())
    again = backend.delete_photos(dict(run="geo-test", photos=[rows[0]["id"]]))
    assert again == dict(removed=[], already_gone=[rows[0]["id"]], cancelled=[])


def test_a_photo_removed_while_uploading_is_not_kept(tmp_path):
    backend, folder, rows = backend_with_photos(tmp_path, 1)
    image = (tmp_path / "p0.png").read_bytes()
    before = sorted(p.name for p in (folder / "photos").iterdir())
    # removed before its upload arrives: the upload stores nothing
    key = "a" * 32
    assert backend.delete_photos(dict(run="geo-test", uploads=[key])) == dict(removed=[], already_gone=[], cancelled=[key])
    with pytest.raises(photo.PhotoRemoved):
        backend.photos.upload("geo-test", image, "image/png", "late.png", key=key)
    assert sorted(p.name for p in (folder / "photos").iterdir()) == before
    # arrived already (the page has not heard back yet): removed like any photo
    key = "b" * 32
    row = backend.photos.upload("geo-test", image, "image/png", "landed.png", key=key)
    assert set(row) == {"id", "name", "url", "time"}, "a finished upload looks the same"
    assert backend.delete_photos(dict(run="geo-test", photos=[], uploads=[key])) == dict(
        removed=[row["id"]], already_gone=[], cancelled=[])
    assert sorted(p.name for p in (folder / "photos").iterdir()) == before
    # a key belongs to its run, and only the page's own keys are accepted
    other = make_run(tmp_path, "geo-other")
    backend.photos.upload("geo-other", image, "image/png", "other.png", key="a" * 32)
    assert len(list((other / "photos").glob("*.json"))) == 1
    for bad in (dict(run="geo-test", uploads=["../x"]), dict(run="geo-test", uploads="a" * 32),
                dict(run="geo-test"), dict(run="geo-test", photos=[], uploads=[]), dict(run="geo-test", extra=[], photos=[])):
        with pytest.raises(webui.APIError):
            backend.delete_photos(bad)
    with pytest.raises(ValueError):
        backend.photos.upload("geo-test", image, "image/png", "x.png", key="not a key")
    # bounded: the oldest keys are let go
    for n in range(photo.UPLOAD_KEYS + 5):
        backend.photos.cancelled[("geo-test", f"{n:032x}")] = True
    backend.delete_photos(dict(run="geo-test", uploads=["c" * 32]))
    assert len(backend.photos.cancelled) == photo.UPLOAD_KEYS and ("geo-test", "c" * 32) in backend.photos.cancelled


def test_one_photo_read_per_run_and_no_removal_during_it(tmp_path):
    backend, folder, rows = backend_with_photos(tmp_path, 2)
    (tmp_path / "results" / "geo-other").mkdir()
    (tmp_path / "results" / "geo-other" / "summary.json").write_text("{}", encoding="utf-8")
    backend.jobs["j-running"] = SimpleNamespace(action="photo", exit=None, args=dict(run="geo-test"), drive=None)
    payload = dict(action="photo", args=dict(run="geo-test", media="dvd", photos=[rows[0]["id"]], rings_mm=None))
    with pytest.raises(webui.APIError) as refused:
        backend.start(payload)
    assert refused.value.status == 409 and refused.value.code == "photo_read_running"
    with pytest.raises(webui.APIError) as busy:
        backend.delete_photos(dict(run="geo-test", photos=[rows[0]["id"]]))
    assert busy.value.status == 409 and len(backend.photos.listing("geo-test")["photos"]) == 2
    backend.jobs["j-running"].exit = 0
    assert backend.delete_photos(dict(run="geo-test", photos=[rows[0]["id"]]))["removed"] == [rows[0]["id"]]
