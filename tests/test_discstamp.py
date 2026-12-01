"""Offline stamp geometry, byte mapping, recorder integration and stream ABI."""
from contextlib import nullcontext
import io
import json
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import threading
from unittest.mock import Mock

import numpy as np
from PIL import Image, ImageDraw
import pytest

from discprobe import burner, checkdisc, discid, discstamp, dvd, image_output, imagedisc, iso9660


def save_spec(path, spec):
    path.with_suffix('.image.json').write_text(json.dumps(spec), encoding='utf-8')


@pytest.fixture
def small_iso(tmp_path):
    path = tmp_path / 'small.iso'
    sectors = 2200
    path.write_bytes(random.Random(31).randbytes(sectors * 2048))
    iso9660.add(path, sectors, 'STAMP_TEST')
    spec = dict(media='dvd', u=48 / .0001333, v=3300, bit_nm=133.3, total_sectors=sectors)
    save_spec(path, spec)
    return path, spec


def byte_positions(spec, lbas, phi):
    """Independent DVD layout and angle math, including sync and row gaps."""
    row, col = np.divmod(np.arange(2048) + 12, 172)
    n = (lbas[:, None] * (13 * 2976) + row * 2976 + (col // 91) * 1488
         + 32 + (col % 91) * 16 + 8)
    s = np.sqrt(spec['u']**2 + spec['v'] * n / math.pi)
    r = s * spec['bit_nm'] * 1e-6
    theta = -(s - spec['u']) * (2 * math.pi / spec['v']) + np.deg2rad(phi(r))
    return r * np.cos(theta), r * np.sin(theta)


@pytest.mark.parametrize('model', ['none', 'polynomial', 'spline'])
def test_stamp_bytes(small_iso, model):
    path, spec = small_iso
    if model != 'none':
        # The recorded u already includes L. Applying it again changes the expected bytes.
        spec['photo_l'] = dict(written=True, L_mm=1.7)
        spec['correction'] = 'correction.json'
        correction = dict(radius_valid_mm=[48, 56])
        if model == 'spline':
            correction['spline'] = dict(t=[48, 48, 56, 56], c=[-180, 180], k=1)
            phi = lambda r: 45 * (np.clip(r, 48, 56) - 52)
        else:
            correction['poly_in_x'] = [675, -540]
            phi = lambda r: 45 * (np.clip(r, 48, 56) - 52)
        path.with_name('correction.json').write_text(json.dumps(correction), encoding='utf-8')
        save_spec(path, spec)
    else:
        phi = lambda r: 0

    # F has a different top, middle and bottom, making a flip apparent.
    placement = discstamp.Placement('F')
    stamp = discstamp.build(path, placement)
    original = path.read_bytes()
    expected = bytearray(original)
    affected = []
    cols = (12 + np.arange(2048)) % 172
    sequences = [bytes.fromhex(t) for t in (discstamp.BACKING, *checkdisc.TEXTURES[1:9])]
    mask64 = (1 << 64) - 1
    for start in range(0, spec['total_sectors'], 128):
        lbas = np.arange(start, min(start + 128, spec['total_sectors']))
        x, y = byte_positions(spec, lbas, phi)
        outward = -y - 52.25
        board = (x >= -1.5) & (x < 1.5) & (outward >= -1.9) & (outward < 1.9)
        affected.extend(lbas[board.any(axis=1)].tolist())
        for row, byte in zip(*np.nonzero(board)):
            xx, yy = float(x[row, byte]), float(y[row, byte])
            rr = math.floor((outward[row, byte] + 1.4) / .4)
            cc = math.floor((xx + 1) / .4)
            label = 0
            if 0 <= rr < 7 and 0 <= cc < 5 and ('11111', '10000', '10000', '11110', '10000', '10000', '10000')[rr][cc] == '1':
                tile = math.floor((xx + 60) / .02) + 6000 * math.floor((60 - yy) / .02)
                h = ((tile + discstamp.SEED) * 0x9E3779B97F4A7C15) & mask64
                h = ((h ^ (h >> 30)) * 0xBF58476D1CE4E5B9) & mask64
                h = ((h ^ (h >> 27)) * 0x94D049BB133111EB) & mask64
                label = 1 + (h ^ (h >> 31)) % 8
            lba = int(lbas[row])
            seq = sequences[label]
            scrambler = dvd.MASKS[((lba + 0x30000) >> 4) & 15]
            expected[lba * 2048 + byte] = seq[cols[byte] % len(seq)] ^ int(scrambler[byte])
    assert len(affected) > 3
    assert list(stamp.sectors) == affected
    with stamp.image(path).open() as view:
        assert view.read() == expected
    assert path.read_bytes() == original


def test_direction_against_design_and_arrow(small_iso):
    path, spec = small_iso
    arrow = Path(imagedisc.__file__).parent / 'web/home/design/direction-arrow.json'
    polygon = json.loads(arrow.read_text(encoding='utf-8'))['data_side_mm']
    raster = Image.new('1', (1200, 1200))
    ImageDraw.Draw(raster).polygon([(599.5 + x * 10, 599.5 - y * 10) for x, y in polygon], fill=1)
    design = np.asarray(raster, dtype=bool)
    base = path.with_suffix('.preview.png')
    imagedisc.preview(design, base)
    p = discstamp.Placement('F')
    stamp = discstamp.build(path, p)
    output = discstamp.preview(path, p)
    with Image.open(output) as preview:
        assert preview.getpixel((600, 144)) == (0, 0, 0)  # 12 o'clock arrow
        assert preview.getpixel((591, 1110)) == (226, 226, 226)  # F top bar, 6 o'clock
        assert preview.getpixel((606, 1129)) == (35, 35, 35)  # dark beside the lower stem
    arrow_lbas = imagedisc._sample(design, spec['u'], spec['v'], .0001333, 0, 2200).any(axis=1)
    assert arrow_lbas.any() and not arrow_lbas[list(stamp.sectors)].any()
    x, y = byte_positions(spec, np.array(stamp.sectors), lambda _: 0)
    assert (y[p.sample(x, y)[0]] < -50).all()
    # Clock increases clockwise. 3 o'clock is right of the centre.
    p = discstamp.Placement('A', clock=3)
    with Image.open(discstamp.preview(path, p)) as preview:
        assert preview.getpixel((1122, 600)) in {(35, 35, 35), (226, 226, 226)}
        assert preview.getpixel((77, 600)) == (255, 255, 255)


@pytest.mark.parametrize(('field', 'value', 'message'), [
    ('media', 'cd', discstamp.DVD_ONLY), ('media', 'bd', discstamp.DVD_ONLY),
    ('u', None, discstamp.GEOMETRY), ('v', 'nan', discstamp.GEOMETRY),
    ('correction', 'missing.json', discstamp.CORRECTION),
    ('first_data_lba', 2000, discstamp.FILESYSTEM),
])
def test_stamp_spec_refusals(small_iso, field, value, message):
    path, spec = small_iso
    save_spec(path, {**spec, field: value})
    with pytest.raises(ValueError) as exc:
        discstamp.build(path, discstamp.Placement('5-16'))
    assert str(exc.value).endswith(' / ' + message)


def test_stamp_refuses_overlap_and_tail(small_iso):
    path, spec = small_iso
    p = discstamp.Placement('5-16')
    lba = discstamp.build(path, p).sectors[0]
    for changes, message in [
        (dict(iso9660_lbas=[lba]), discstamp.FILESYSTEM),
        (dict(disc_files=dict(occupied_lba=[[lba, lba + 1]])), discstamp.FILESYSTEM),
        (dict(disc_identity_layout=dict(overwritten_lba=[[lba, lba + 4]])), discstamp.IDENTITY),
    ]:
        save_spec(path, {**spec, **changes})
        with pytest.raises(ValueError, match=message):
            discstamp.build(path, p)
    with path.open('r+b') as stream:
        stream.truncate(600 * 2048)
    save_spec(path, {**spec, 'total_sectors': 600})
    with pytest.raises(ValueError, match=discstamp.END):
        discstamp.build(path, p)
    with pytest.raises(ValueError, match='A–Z'):
        discstamp.Placement('5—16')
    path.with_suffix('.image.json').unlink()
    with pytest.raises(ValueError, match='geometry'):
        discstamp.build(path, p)


def test_stamp_detects_an_older_identity_without_sidecar_layout(small_iso):
    path, spec = small_iso
    spec['v'] = 22000
    save_spec(path, spec)
    with path.open('r+b') as stream:
        stream.seek(discid.LBA * 2048)
        stream.write(discid.encode(discid.create()))
    x, y = byte_positions(spec, np.array([23]), lambda _: 0)
    x, y = float(x[0, 1000]), float(y[0, 1000])
    clock = (3 - math.atan2(y, x) * 12 / math.tau) % 12
    p = discstamp.Placement('A', clock=clock, radius_mm=math.hypot(x, y), height_mm=.12)
    with pytest.raises(ValueError, match=discstamp.IDENTITY):
        discstamp.build(path, p)


def _random_patches(rng, count):
    patches, end = [], 0
    for _ in range(count):
        offset = end + rng.randrange(8)
        data = rng.randbytes(rng.randrange(1, 15))
        patches.append((offset, data))
        end = offset + len(data)
    return patches, end


def test_overlay_matches_old_linear_reads():
    rng = random.Random(459)
    patches, end = _random_patches(rng, 20_000)
    source = rng.randbytes(end + 12)
    with discid.Overlay(io.BytesIO(source), patches) as overlay:
        for _ in range(700):
            start = rng.randrange(len(source) + 20)
            size = rng.choice([0, 1, 2048, 4096, rng.randrange(10_000)])
            want = bytearray(source[start:start + size])
            for offset, patch in patches:
                lo = max(start, offset)
                hi = min(start + len(want), offset + len(patch))
                if lo < hi:
                    want[lo - start:hi - start] = patch[lo - offset:hi - offset]
            overlay.seek(start)
            assert overlay.read(size) == want
            assert overlay.tell() == start + len(want)


@pytest.mark.parametrize('patches', [
    [(-1, b'a')], [(0, b'')], [(4, b'ab'), (5, b'c')],
    [(7, b'a'), (2, b'b')], [(15, b'ab')],
])
def test_overlay_refuses_invalid_segments(patches):
    with pytest.raises(ValueError, match='Patch'):
        discid.Overlay(io.BytesIO(bytes(16)), patches)


def test_burn_and_reread_with_stamp_and_identity(small_iso, monkeypatch):
    path, _ = small_iso
    identity = discid.create()
    with path.open('r+b') as iso:
        iso.seek(discid.LBA * 2048)
        iso.write(discid.encode(identity))
    image_output.mark_checked(path, [])
    original = path.read_bytes()
    rec = Mock()
    rec.inspect.return_value = dict(blank=True, media='dvd', free_sectors=4000, speeds_x=[8])
    rec.write.return_value = 8
    monkeypatch.setattr(burner, 'sample_lbas', lambda _: [0])
    monkeypatch.setattr(burner.disc_identity, 'expected_for_write', Mock(side_effect=AssertionError('hardware')))
    stamp = discstamp.build(path, discstamp.Placement('5-16'))

    def failed(drive, view, media, cancel):
        assert view.patch_bundle().startswith(b'DPPATCH3')
        assert 16 in view.verification_lbas()  # legacy identity block
        assert len(view.verification_lbas()) > 2
        with view.open() as stream:
            stream.seek(discid.LBA * 2048)
            assert discid.decode(stream.read(discid.SIZE))['body']['id'] != identity['body']['id']
        return dict(status='completed', ok=0, differing=1, unreadable=0, untested=0, failures=[])

    with pytest.raises(burner.BurnError, match='Read-back failed'):
        burner.burn('N:', path, yes_write=True, recorder=rec, state_checker=Mock(return_value={'status': 'ok'}),
                    disc_id=True, disc_number='5-16', stamp_number=True, verifier=failed)
    wrote = rec.write.call_args.args[0]
    with pytest.raises(burner.BurnError, match='Read-back failed again'):
        burner.reread('N:', path, verifier=failed)
    blocks = []

    def read(cdb, **_):
        lba, count = struct.unpack_from('>IxH', cdb, 2)
        blocks.append(lba)
        with wrote.open() as stream:
            stream.seek(lba * 2048)
            return Mock(ok=True, data=stream.read(count * 2048))

    dev = Mock(execute=read)
    burner.reread('N:', path, verifier=lambda *args: burner.verify_image(*args, device_factory=lambda _: nullcontext(dev)))
    assert set(blocks) == {0} | wrote.verification_lbas()
    assert path.read_bytes() == original
    assert path.with_suffix('.stamp-preview.png').is_file()
    rows = [json.loads(line) for line in Path(str(path) + '.burn.jsonl').read_text(encoding='utf-8').splitlines()]
    assert next(row for row in rows if row['type'] == 'disc_stamp')['stamp'] == stamp.metadata()
    assert rows[-1]['result'] == 'completed' and rows[-1]['stamp'] == stamp.metadata()


def test_generic_linux_dvd_stdin_and_cd_refusal(small_iso, monkeypatch):
    path, _ = small_iso
    image = discid.PatchImage(path, [(5, b'DVD'), (4091, b'123456')])
    captured = {}

    class Input:
        buffer = io.BytesIO()

        def close(self):
            captured['data'] = self.buffer.getvalue()

    def spawn(argv, **kwargs):
        assert argv[1] == '-use-the-force-luke=tracksize:2200'
        assert '/dev/fake=/dev/fd/0' in argv and kwargs['stdin'] == subprocess.PIPE
        return Mock(stdin=Input(), stdout=iter([]), wait=Mock(return_value=0))

    monkeypatch.setattr(burner, 'tool', lambda value: value)
    burner.LinuxBurner('/dev/fake', 'dvd', popen=spawn).write(image, 8, threading.Event(), Mock())
    with image.open() as stream:
        assert captured['data'] == stream.read()
    with pytest.raises(burner.BurnError, match='DVD only'):
        burner.LinuxBurner('/dev/fake', 'cd', popen=spawn).write(image, 8, threading.Event(), Mock())
    with pytest.raises(burner.BurnError, match='DVD only'):
        burner.burn('N:', path, media='cd', yes_write=True, stamp_number=True, disc_number='5-16')
    with pytest.raises(burner.BurnError, match='requires --disc-number'):
        burner.burn('N:', path, yes_write=True, stamp_number=True)


def test_windows_adapter_passes_generic_package(small_iso, monkeypatch):
    path, _ = small_iso
    view = discid.PatchImage(path, [(0, b'REPLACED'), (50, b'THIS')])
    monkeypatch.setattr(burner, 'tool', lambda value: value)

    def spawn(argv, **_):
        assert Path(argv[argv.index('-Iso') + 1]) == path
        assert Path(argv[argv.index('-IdentityPatch') + 1]).read_bytes() == view.patch_bundle()
        assert argv[argv.index('-IdentityOffset') + 1] == '0'
        return Mock(stdout=iter([]), wait=Mock(return_value=0))

    burner.WindowsDVD('N:', 'dvd', popen=spawn).write(view, 8, threading.Event(), Mock())


@pytest.mark.skipif(os.name != 'nt', reason='PowerShell compiler-only stream test')
def test_windows_stream_matches_python(tmp_path):
    rng = random.Random(410)
    generic, end = _random_patches(rng, 20_000)
    image = tmp_path / 'test.iso'
    image.write_bytes(rng.randbytes(end + 2000))
    legacy = [(43008, b'DPPATCH3' + rng.randbytes(8184))]
    spread = [(offset, rng.randbytes(8192)) for offset in (43008, 95000, 140000, 200000)]
    collision = [(400, rng.randbytes(8192 - 24))]  # same wire size as raw legacy
    source = (Path(__file__).resolve().parents[1] / 'tools/burn_imapi.ps1').read_text(encoding='utf-8')
    # Compile the source by itself, with no script execution or IMAPI calls.
    source = source.split('-TypeDefinition @"', 1)[1].split('\n"@', 1)[0]
    harness = r'''
public static class PatchCompare {
    public static int Run(string image, string bundle, long offset, string cases) {
        using (var s = new IdentityStream(image, bundle, offset))
        using (var input = new System.IO.BinaryReader(System.IO.File.OpenRead(cases))) {
            IntPtr read = Marshal.AllocHGlobal(4);
            try {
                int queries = 0;
                while (input.BaseStream.Position != input.BaseStream.Length) {
                    long start = input.ReadInt64(); int count = input.ReadInt32();
                    byte[] wanted = input.ReadBytes(input.ReadInt32());
                    s.Seek(start, 0, IntPtr.Zero);
                    IStream stream = s;
                    if (queries % 11 == 0) s.Clone(out stream);
                    byte[] got = new byte[count];
                    stream.Read(got, count, read);
                    if (stream != s) ((IDisposable)stream).Dispose();
                    if (Marshal.ReadInt32(read) != wanted.Length) throw new Exception("Wrong read count");
                    for (int i = 0; i < wanted.Length; i++)
                        if (wanted[i] != got[i]) throw new Exception("Patched bytes differ at " + (start + i));
                    queries++;
                }
                return queries;
            } finally { Marshal.FreeHGlobal(read); }
        }
    }
}
'''
    script = tmp_path / 'compare.ps1'
    script.write_text("$ErrorActionPreference='Stop'\nAdd-Type -ReferencedAssemblies System.dll,System.Core.dll,Microsoft.CSharp.dll -TypeDefinition @'\n"
                      + source + harness + "\n'@\n"
                      "foreach ($kind in 'generic','legacy','spread','collision') {\n"
                      "  $offset = if ($kind -in 'legacy','spread') { 43008 } else { 0 }\n"
                      "  [PatchCompare]::Run($args[0], (Join-Path $PSScriptRoot ($kind + '.bin')), $offset, (Join-Path $PSScriptRoot ($kind + '.reads')))\n"
                      "}\n"
                      "foreach ($kind in 'overlap','too-long','trailing','empty-segment','bad-count','overflow') {\n"
                      "  try { [IdentityStream]::new($args[0], (Join-Path $PSScriptRoot ($kind + '.bin')), 0).Dispose() }\n"
                      "  catch { if ($_.Exception.InnerException -is [ArgumentException]) { continue }; throw }\n"
                      "  throw ('Accepted malformed package: ' + $kind)\n}\n", encoding='utf-8-sig')

    for kind, patches in [('generic', generic), ('legacy', legacy), ('spread', spread), ('collision', collision)]:
        view = discid.PatchImage(image, patches)
        if kind == 'spread':
            bundle = b''.join(discid.patch_chunks(b'DPIDPAT2', patches))
        elif kind == 'legacy':
            bundle = legacy[0][1]
        else:
            bundle = view.patch_bundle()
        (tmp_path / f'{kind}.bin').write_bytes(bundle)
        cases = [(end + 1970, 100), (end + 2000, 10), (end + 2100, 10), (43007, 8194), (43008, 0), (51200, 1)]
        cases += [(rng.randrange(end + 2050), rng.randrange(1, 10_000)) for _ in range(400)]
        with view.open() as stream, (tmp_path / f'{kind}.reads').open('wb') as expected:
            for start, count in cases:
                stream.seek(start)
                data = stream.read(count)
                expected.write(struct.pack('<qii', start, count, len(data)) + data)

    for name, data in {
        'overlap': b''.join(discid.patch_chunks(b'DPPATCH3', [(10, b'ab'), (11, b'c')])),
        'too-long': b''.join(discid.patch_chunks(b'DPPATCH3', [(image.stat().st_size, b'ab')])),
        'trailing': b'DPPATCH3' + struct.pack('<I', 0) + b'x',
        'empty-segment': b''.join(discid.patch_chunks(b'DPPATCH3', [(10, b'ab'), (12, b'')])),
        'bad-count': b'DPPATCH3' + struct.pack('<I', 0xffffffff),
        'overflow': b''.join(discid.patch_chunks(b'DPPATCH3', [(2**63 - 1, b'ab')])),
    }.items():
        (tmp_path / f'{name}.bin').write_bytes(data)
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                             '-File', str(script), str(image)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.split() == ['406'] * 4
