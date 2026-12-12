"""The pages' side of photo --phi-correction: the read asks for it, the listing shows it, a picture may use it."""
import json
from unittest.mock import Mock

import numpy as np
from PIL import Image
import pytest

from discprobe import pcal, photo, photo_burns, starter, webui
from discprobe.__main__ import main


def bent_curve(shift):
    radii = [25.0 + 2.0 * i for i in range(12)]
    return dict(status="bent", radius_mm=radii, tau_deg=[shift + 0.3 * ((i % 4) - 1.5) for i in range(12)],
                sigma_deg=[0.03] * 12, bend_rms_deg=0.31, bend_max_deg=0.5)


@pytest.fixture
def check(tmp_path):
    run = tmp_path / "results" / "geo-X-20261212-100000"
    run.mkdir(parents=True)
    (run / "summary.json").write_text(json.dumps(dict(fit=dict(media="dvd", bit_nm_assumed=133.3),
        identity=dict(drive="sample drive", device_id="X:"))), encoding="utf-8")
    image = tmp_path / "iso" / "check.iso"
    image.parent.mkdir()
    image.with_suffix(".image.json").write_text(json.dumps(dict(check_disc=True,
        geometry_from=str(run / "summary.json"))), encoding="utf-8")
    log = tmp_path / "iso" / "check.iso.burn.jsonl"
    log.write_text(json.dumps(dict(type="burn_result", result="completed", media="dvd", image=str(image),
        log_path=str(log), time=104, drive="X:", burner="X:", path="Disc Lab", mode="DVD data",
        disc_id="T104")) + "\n", encoding="utf-8")
    return tmp_path, run


def read_with_burn_record(root, run, monkeypatch, L_mm=1.0):
    """photo --burn-record ID --phi-correction run/phi.json, as the pages start it, with a stand-in reader."""
    selected = photo_burns.listing(root, run)["burns"][0]["id"]
    names = []
    for i in range(2):
        path = root / f"pose{i}.png"
        Image.new("RGB", (10, 10), (i, 100, 100)).save(path)
        names.append(str(path))
    reader = Mock(side_effect=[dict(status="ok", L_mm=L_mm, zone_spread_mm=.2, c_deg=angle, phi=bent_curve(angle))
                               for angle in (0, 30)])
    monkeypatch.setattr(pcal, "read_photo", reader)
    monkeypatch.setattr(pcal, "combine", lambda rows: dict(status="ok"))
    monkeypatch.chdir(root)
    main(["photo", "--run", str(run), "--media", "dvd", "--photos", *names, "--burn-record", selected,
          "--phi-correction", str(run / photo.PHI_FILE)])
    assert all(call.kwargs.get("phi") is True for call in reader.call_args_list)
    return selected


def test_the_pages_ask_every_read_for_phi_but_not_a_starter_trial(tmp_path, monkeypatch):
    store = photo.PhotoStore(tmp_path)
    monkeypatch.setattr(store, "run_dir", lambda *_: tmp_path)
    monkeypatch.setattr(store, "get", lambda _, ident: (tmp_path / ident, None, {}))
    argv = store.argv(dict(run="run", media="dvd", photos=["a", "b"]))
    assert argv[argv.index("--phi-correction") + 1] == str(tmp_path / photo.PHI_FILE)
    monkeypatch.setattr(starter, "run_file", lambda folder: folder / starter.FILE)
    assert "--phi-correction" not in store.argv(dict(run="run", media="dvd", photos=["a", "b"]))


def test_a_saved_burn_read_writes_phi_and_a_picture_may_use_it(check, monkeypatch):
    root, run = check
    read_with_burn_record(root, run, monkeypatch)
    record = json.loads((run / "photo.json").read_text(encoding="utf-8"))
    assert record["phi"]["correction"] == str((run / photo.PHI_FILE).resolve())
    assert [p["phi"]["status"] for p in record["photos"]] == ["bent", "bent"]
    assert photo.photo_l(run)["written"] and photo.photo_l(run)["L_mm"] == 1.0
    found = photo.usable_photo_phi(run)
    assert found and found["path"] == str((run / photo.PHI_FILE).resolve()) and found["applied_L_mm"] == 1.0
    # The file took out the photo L, so a picture that does not apply it (or another one) may not use the file.
    assert photo.usable_photo_phi(run, no_photo_l=True) is None
    monkeypatch.setattr(photo, "photo_l", lambda *a, **k: dict(written=True, L_mm=1.5))
    assert photo.usable_photo_phi(run) is None

    # The listing carries each photo's phi status and the read's pooled result, for the wording.
    store = photo.PhotoStore(root / "results")
    for i, name in enumerate(("pose0.png", "pose1.png")):
        ident = store.upload(run.name, (root / name).read_bytes(), "image/png", name)["id"]
        record["per_photo"][i]["id"] = record["photos"][i]["id"] = ident
    (run / "photo.json").write_text(json.dumps(record), encoding="utf-8")
    listing = store.listing(run.name)
    assert [p["phi"]["status"] for p in listing["photos"]] == ["bent", "bent"]
    assert listing["phi"]["status"] == "ok" and listing["phi"]["correction"] is True


def test_a_later_read_without_a_correction_retires_the_old_file(check, monkeypatch):
    root, run = check
    read_with_burn_record(root, run, monkeypatch)
    record = json.loads((run / "photo.json").read_text(encoding="utf-8"))
    record["phi"] = dict(status="no_curve", n_photos=0, correction=None, why="no usable phi(r)")
    (run / "photo.json").write_text(json.dumps(record), encoding="utf-8")
    assert (run / photo.PHI_FILE).is_file() and photo.photo_phi(run) is None
    del record["phi"]
    (run / "photo.json").write_text(json.dumps(record), encoding="utf-8")
    assert photo.photo_phi(run) is None


def test_image_takes_the_photo_correction_only_while_it_fits(check, monkeypatch):
    root, run = check
    read_with_burn_record(root, run, monkeypatch)
    geo = str((run / "summary.json").relative_to(root))
    payload = lambda **args: dict(action="image", media="dvd", drive=None,
                                  args=dict(geo=geo, output="iso/x.iso", **args))
    argv, _ = webui.command(payload(photo_phi=True), root, [])
    assert argv[argv.index("--correction") + 1] == str((run / photo.PHI_FILE).resolve())
    argv, _ = webui.command(payload(photo_phi=False), root, [])
    assert "--correction" not in argv
    with pytest.raises(webui.APIError) as refused:
        webui.command(payload(photo_phi=True, no_photo_l=True), root, [])
    assert refused.value.code == "photo_phi_stale"
    with pytest.raises(webui.APIError):
        webui.command(dict(action="image", media="dvd", drive=None,
                           args=dict(geo="latest", output="iso/x.iso", photo_phi=True)), root, [])
    (run / photo.PHI_FILE).unlink()
    with pytest.raises(webui.APIError, match="no longer fits"):
        webui.command(payload(photo_phi=True), root, [])


def test_a_photo_l_that_image_will_not_apply_stays_in_the_file(check, monkeypatch):
    """Unknown drive, missing burn details: photo_l refuses, so the correction keeps the whole L/r."""
    root, run = check
    read_with_burn_record(root, run, monkeypatch)
    kept = json.loads((run / photo.PHI_FILE).read_text(encoding="utf-8"))
    assert kept["applied_L_mm"] == 1.0
    real = photo.photo_l
    monkeypatch.setattr(photo, "photo_l", lambda *a, **k: dict(written=False, reason="unknown_drive"))
    read_with_burn_record(root, run, monkeypatch)
    whole = json.loads((run / photo.PHI_FILE).read_text(encoding="utf-8"))
    record = json.loads((run / "photo.json").read_text(encoding="utf-8"))
    assert whole["applied_L_mm"] is None and record["offset_mm"] == 1.0
    assert whole["read_id"] == record["phi"]["read_id"] != kept["read_id"]
    r = np.array(whole["spline"]["t"][1:-1])
    assert np.allclose(np.array(whole["spline"]["c"]) - np.array(kept["spline"]["c"]), np.degrees(1.0 / r))
    # A picture that applies no photo L may use it; one that applies the read's L may not.
    assert photo.usable_photo_phi(run) is not None
    monkeypatch.setattr(photo, "photo_l", real)
    assert photo.photo_l(run)["written"] and photo.usable_photo_phi(run) is None
