"""Compare complete fixed-clock grating design ISOs with the card's base commit."""
import argparse
import base64
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'grating-backend'))
from iso_parity import CLOCK, REPO, archived, digest, git, run

BASE = '6c08cd1'


def documents(workspace):
    u, bit, sectors = 180518.44062237992, 133.3, 8192
    v = math.pi * ((54.6 / (bit * 1e-6))**2 - u*u) / (sectors * 38688)
    fit = dict(u=u, v=v, bit_nm_assumed=bit, measured_span_mm=[24, 58])
    (workspace / 'geometry.json').write_text(json.dumps(dict(fit=fit)), encoding='utf-8')
    layers = []
    for i, angle in enumerate((6, -2.5, 0)):
        pixels = bytearray()
        for y in range(24):
            for x in range(36):
                inside = (x - 11 - 6*i)**2 + (y - 12)**2 < 100
                pixels.extend((200-20*i, 150+20*i, 90+i*55, 255) if inside else (0, 0, 0, 0))
        layers.append(dict(id=i+1, name=f'Picture {i+1}', group='g', kind='image', x=39, y=0,
                           width=4.32, visible=i == 2, angle=angle,
                           raster=dict(width=36, height=24, rgba=base64.b64encode(pixels).decode('ascii'))))
    work = dict(format='disc-probe design', version=2, media='dvd', geo='geometry.json',
                groups=[dict(id='g', mode='grating', axis='x')], layers=layers)
    (workspace / 'card.discdesign').write_text(json.dumps(work), encoding='utf-8')


def verify():
    with TemporaryDirectory(prefix='grating-iso-parity-') as folder:
        scratch = Path(folder)
        clock, old, new = [scratch / name for name in ('clock', 'base', 'current')]
        for directory in (clock, old, new):
            directory.mkdir()
        (clock / 'sitecustomize.py').write_text(CLOCK, encoding='utf-8')
        for workspace in (old, new):
            documents(workspace)
        command = ['-m', 'discprobe', 'gratingcard', '--design', 'card.discdesign', '--output', 'card.iso']
        with archived(BASE, scratch) as source:
            run(source, clock, old, command)
        run(REPO, clock, new, command)
        base, current = old / 'card.iso', new / 'card.iso'
        expected = base.read_bytes()
        assert expected[16*2048+813:16*2048+829] == b'2026120212000000'
        assert current.read_bytes() == expected
        assert base.with_suffix('.labels.npy').read_bytes() == current.with_suffix('.labels.npy').read_bytes()
        return dict(base=git('rev-parse', BASE).decode().strip(), work='three overlapping DVD grating frames',
                    timestamp_utc='2026-12-02T12:00:00Z', bytes=len(expected),
                    iso_sha256=dict(base=digest(base), current=digest(current)), byte_equal=True, labels_equal=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output
    output.write_text(json.dumps(verify(), indent=2) + '\n', encoding='utf-8')
