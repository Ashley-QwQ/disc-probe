"""A stream plan yields exactly the ISO synth-image would write, in order and by random access."""

import datetime
import hashlib
import json
import threading

import numpy as np
import pytest

from discprobe import imagedisc, iso9660, photo
from discprobe.synth import layout, stream
from tests.test_synth_layout import stub_dictionary, stub_target

WHEN = datetime.datetime(2026, 11, 30, 12, 0, 0)


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(iso9660, "now", lambda: WHEN)
    monkeypatch.setenv("DISCPROBE_WORKERS", "1")
    target = stub_target(tmp_path / "target.npz")
    dictionary = stub_dictionary(tmp_path / "dict.npz")
    geo = tmp_path / "geo-H-20261129-010101"
    geo.mkdir()
    (geo / "summary.json").write_text(json.dumps({"fit": {"u": 180000., "v": 5.5, "bit_nm_assumed": 133.3,
                                                          "media": "dvd"}}), encoding="utf-8")
    photo.save_manual_l(geo, "dvd", -0.6546)
    return tmp_path, target, dictionary, geo


def _read_all(image):
    with image.open("rb") as source:
        return source.read()


def test_plan_streams_the_iso_byte_for_byte(inputs, monkeypatch):
    tmp_path, target, dictionary, geo = inputs
    iso = tmp_path / "full.iso"
    layout.write_iso(iso, target, dictionary, geo, None)
    expected = iso.read_bytes()
    assert json.loads(iso.with_suffix(".image.json").read_text(encoding="utf-8"))["iso_time"] == WHEN.isoformat()

    planned = tmp_path / "planned.iso"
    plan_file = stream.write_plan(planned, target, dictionary, geo, None)
    assert not planned.exists()
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    assert plan["stream_sha256"] == hashlib.sha256(expected).hexdigest()
    assert plan["verification"]["status"] == "passed"
    assert json.loads(planned.with_suffix(".image.json").read_text(encoding="utf-8"))["stream_plan"] == str(plan_file)

    image = stream.plan_for(planned)
    assert image is not None and image.problems() == []
    assert image.stat().st_size == len(expected)
    assert _read_all(image) == expected                  # random-access view, read front to back
    with image.open("rb") as source:                     # and sampled out of order, as the read-back does
        for lba in (40, 3, 16, 47, 0):
            source.seek(lba * 2048)
            assert source.read(2048) == expected[lba * 2048:(lba + 1) * 2048]

    # In order, through the bounded queue, in one process and across workers.
    for workers, chunk in ((1, imagedisc.CHUNK), (2, 8)):
        monkeypatch.setattr(imagedisc, "CHUNK", chunk)
        feed = image.start_feed(memory=1 << 30, workers=workers)
        try:
            assert feed.wait_ready() > 0
            sink = bytearray()
            for block in feed.blocks():
                sink += block
        finally:
            image.close_feed()
        assert bytes(sink) == expected
        assert feed.report()["sha256"] == plan["stream_sha256"]


def test_plan_refuses_an_existing_iso_and_notices_changed_inputs(inputs):
    tmp_path, target, dictionary, geo = inputs
    iso = tmp_path / "x.iso"
    iso.write_bytes(b"\0" * 2048)
    with pytest.raises(ValueError, match="exists"):
        stream.write_plan(iso, target, dictionary, geo, None)

    planned = tmp_path / "y.iso"
    stream.write_plan(planned, target, dictionary, geo, None)
    assert stream.plan_for(tmp_path / "nothing.iso") is None
    image = stream.plan_for(planned)
    stub_target(target, count=48)                         # same path, different design
    assert any("changed" in problem for problem in image.problems())
    planned.write_bytes(b"\0" * 2048)                    # a real ISO at the path takes precedence
    assert stream.plan_for(planned) is None


def test_feed_stops_on_cancel_without_hanging(inputs, monkeypatch):
    tmp_path, target, dictionary, geo = inputs
    planned = tmp_path / "z.iso"
    stream.write_plan(planned, target, dictionary, geo, None)
    image = stream.plan_for(planned)
    monkeypatch.setattr(imagedisc, "CHUNK", 4)
    feed = image.start_feed(memory=0, workers=1)
    feed.wait_ready()
    cancel = threading.Event()
    cancel.set()

    class Sink:
        def write(self, _):
            raise AssertionError("nothing is written after cancel")

        def flush(self):
            pass

    feed.write_to(Sink(), cancel)
    image.close_feed()
    assert feed.cancel.is_set()


def test_queue_follows_free_memory():
    block = imagedisc.CHUNK * 2048
    assert stream.queue_sizes(None)[0] == stream.MAX_QUEUE - stream.MAX_QUEUE % block
    capacity, prebuffer = stream.queue_sizes(1 << 30)            # 1 GiB free: a quarter, under the cap
    assert capacity == 256 << 20 and prebuffer == capacity // 2
    assert stream.queue_sizes(100 << 20)[0] == stream.MIN_QUEUE  # little free memory: the floor
    assert stream.speed_limit(10 * stream.DVD_1X) == pytest.approx(7.0)


@pytest.mark.skipif(__import__("os").name != "nt", reason="compiles the IMAPI script's C# with fake COM objects")
def test_imapi_reads_the_stream_from_stdin_forward_only(tmp_path):
    import subprocess
    from pathlib import Path
    script = (Path(__file__).resolve().parents[1] / "tools" / "burn_imapi.ps1").read_text(encoding="utf-8")
    source = script.split('-TypeDefinition @"', 1)[1].split('\n"@', 1)[0]
    fake = r'''
public class FakeMaster { public int Count { get { return 1; } } public string this[int i] { get { return "fake"; } } }
public class FakeRecorder {
    public string[] VolumePathNames { get { return new [] { "H:\\" }; } }
    public int[] CurrentProfiles { get { return new [] { 0x11 }; } }
    public void InitializeDiscRecorder(string id) { }
}
public class FakeFormat : IBurnVerification {
    public object Recorder { get; set; }
    public string ClientName { get; set; }
    public int CurrentPhysicalMediaType = 9, CurrentMediaStatus = 2;
    public bool MediaPhysicallyBlank = true;
    public long FreeSectorsOnMedia = 100, NextWritableAddress = 0;
    public int[] SupportedWriteSpeeds = new [] { 5400 };
    public bool BufferUnderrunFreeDisabled = true, ForceMediaToBeClosed = false, ForceOverwrite = true;
    public int CurrentWriteSpeed = 0, Level = -1;
    public long Sum = 0, Bytes = 0;
    public bool IsCurrentMediaSupported(object recorder) { return true; }
    public void SetBurnVerificationLevel(int level) { Level = level; }
    public int GetBurnVerificationLevel() { return Level; }
    public void SetWriteSpeed(int speed, bool cav) { CurrentWriteSpeed = speed; }
    public void CancelWrite() { }
    public void Write(object o) {
        IStream s = (IStream)o;
        STATSTG st; s.Stat(out st, 0);
        s.Seek(0, 2, IntPtr.Zero); s.Seek(0, 0, IntPtr.Zero);       // IMAPI's size probe before reading
        byte[] b = new byte[1000]; IntPtr got = Marshal.AllocHGlobal(4);
        try {
            while (true) { s.Read(b, b.Length, got); int n = Marshal.ReadInt32(got); if (n == 0) break;
                           for (int i = 0; i < n; i++) Sum += b[i]; Bytes += n; }
        } finally { Marshal.FreeHGlobal(got); }
        bool refused = false;
        try { s.Seek(0, 0, IntPtr.Zero); } catch (COMException) { refused = true; }
        if (!refused || st.cbSize != Bytes) throw new Exception("stream contract broken");
    }
}
public static class FakeHarness {
    public static void Run(long bytes) {
        FakeFormat format = new FakeFormat();
        MachineBurn.RunWithFactory("H:", "", 8, true, null,
            name => name.EndsWith("Master2") ? (object)new FakeMaster() :
                    name.EndsWith("Recorder2") ? (object)new FakeRecorder() : format,
            (obj, handler) => { }, (obj, handler) => { }, false, false, -1, "", 43008, streamBytes: bytes);
        Console.WriteLine("STREAM " + format.Bytes + " " + format.Sum);
        bool failed = false;
        try { new InputStream(new System.IO.MemoryStream(new byte[2048]), 4096).Read(new byte[4096], 4096, IntPtr.Zero); }
        catch (System.IO.EndOfStreamException) { failed = true; }
        if (!failed) throw new Exception("a short stream must fail");
        Console.WriteLine("FAKE_STREAM_PASSED");
    }
}
'''
    file = tmp_path / "fake-stream.ps1"
    file.write_text("$ErrorActionPreference='Stop'\nAdd-Type -ReferencedAssemblies System.dll,System.Core.dll,"
                    "Microsoft.CSharp.dll -TypeDefinition @'\n" + source + fake + "\n'@\n[FakeHarness]::Run([long]$args[0])\n",
                    encoding="utf-8-sig")
    data = bytes(np.random.default_rng(1).integers(0, 256, 3 * 2048, dtype=np.uint8))
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(file), str(len(data))],
                            input=data, capture_output=True, timeout=60)
    out = result.stdout.decode("utf-8", "replace")
    assert result.returncode == 0, out + result.stderr.decode("utf-8", "replace")
    assert f"STREAM {len(data)} {sum(data)}" in out and "FAKE_STREAM_PASSED" in out


class _Disc:
    """A recorder and drive that keep whatever the burn sends, and answer READ(10) from it."""

    def __init__(self, sectors):
        from unittest.mock import Mock
        self.data = bytearray()
        self.recorder = Mock()
        self.recorder.inspect.return_value = dict(blank=True, media="dvd", free_sectors=sectors + 100,
                                                  speeds_x=[2.4, 4, 8])
        self.recorder.burn_provenance.return_value = dict(burner="fake", path="fake", mode="fake")

        def write(image, speed, cancel, progress):
            assert getattr(image, "streamed", False) and image.feed.ready.is_set()
            for block in image.feed.blocks():
                self.data += block
            self.speed = speed
            return speed
        self.recorder.write.side_effect = write

    def verifier(self, drive, source, media, cancel, **kw):
        from discprobe import burner
        disc = self

        class Device:
            def __init__(self, _):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def execute(self, cdb, data_len, timeout_s):
                from types import SimpleNamespace
                lba = int.from_bytes(bytes(cdb[2:6]), "big")
                return SimpleNamespace(ok=True, status=0, sense=None, data=bytes(disc.data[lba * 2048:lba * 2048 + data_len]))
        return burner.verify_image(drive, source, media, cancel, device_factory=Device, **kw)


def test_burn_streams_a_plan_and_reads_it_back(inputs):
    from discprobe import burner
    tmp_path, target, dictionary, geo = inputs
    iso = tmp_path / "full.iso"
    layout.write_iso(iso, target, dictionary, geo, None)
    planned = tmp_path / "planned.iso"
    stream.write_plan(planned, target, dictionary, geo, None)
    disc = _Disc(48)
    result = burner.burn("H:", planned, recorder=disc.recorder, yes_write=True, verifier=disc.verifier,
                         state_checker=lambda *a, **k: dict(status="completed"))
    assert bytes(disc.data) == iso.read_bytes()
    assert result["result"] == "completed" and result["verified"]
    assert result["verification"]["ok"] == result["verification"]["sampled_blocks"] > 0
    rows = [json.loads(line) for line in (tmp_path / "planned.iso.burn.jsonl").read_text(encoding="utf-8").splitlines()]
    kinds = [row["type"] for row in rows]
    assert kinds.index("stream_start") < kinds.index("stream_result") < kinds.index("burn_result")
    done = next(row for row in rows if row["type"] == "stream_result")
    assert done["sha256"] == done["plan_sha256"] and done["consumed"] == 48 * 2048
    assert not planned.exists()


def test_burn_slows_down_or_refuses_when_generation_is_too_slow(inputs, monkeypatch):
    from discprobe import burner
    tmp_path, target, dictionary, geo = inputs
    planned = tmp_path / "planned.iso"
    stream.write_plan(planned, target, dictionary, geo, None)
    monkeypatch.setattr(stream, "speed_limit", lambda rate: 3.0)
    disc = _Disc(48)
    result = burner.burn("H:", planned, recorder=disc.recorder, yes_write=True, no_verify=True,
                         state_checker=lambda *a, **k: dict(status="completed"))
    assert disc.speed == 2.4 and result["selected_speed_x"] == 2.4

    other = _Disc(48)
    with pytest.raises(burner.BurnError, match="cannot keep 8x fed; nothing was written"):
        burner.burn("H:", planned, recorder=other.recorder, yes_write=True, speed=8, no_verify=True,
                    state_checker=lambda *a, **k: dict(status="completed"))
    other.recorder.write.assert_not_called()


def test_burn_refuses_a_stale_plan_and_session_options(inputs):
    from discprobe import burner
    tmp_path, target, dictionary, geo = inputs
    planned = tmp_path / "planned.iso"
    stream.write_plan(planned, target, dictionary, geo, None)
    disc = _Disc(48)
    with pytest.raises(burner.BurnError, match="one closed session"):
        burner.burn("H:", planned, recorder=disc.recorder, yes_write=True, keep_open=True, no_verify=True)
    stub_target(target, count=48)
    with pytest.raises(burner.BurnError, match="changed since the plan"):
        burner.burn("H:", planned, recorder=disc.recorder, yes_write=True, no_verify=True)
    disc.recorder.write.assert_not_called()
