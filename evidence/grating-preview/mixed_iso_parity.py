"""Byte-compare ordinary and grating-only DVD images with the card's starting tree."""
import argparse
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'grating-backend'))
from iso_parity import CLOCK, REPO, archived, digest, git, run

BASE = '98e19cb8'


def verify(scratch):
    with TemporaryDirectory(prefix='mixed-iso-parity-', dir=scratch) as temp:
        temp = Path(temp)
        clock, before, after = [temp / key for key in ('clock', 'before', 'after')]
        for folder in (clock, before, after):
            folder.mkdir()
        (clock / 'sitecustomize.py').write_text(CLOCK, encoding='utf-8')
        fixtures = '''import json
from pathlib import Path
from PIL import Image, ImageDraw
from discprobe.editor_colour import DIRECTION_ARROW

arrow = json.loads(DIRECTION_ARROW.read_text(encoding='utf-8'))
points = arrow['data_side_mm']
cx, cy = 0, -(52.8 + 43.5) / 2
width, height = 6.96, 52.8 - 43.5
marker = dict(id='marker', kind='image', width=width, height=height, x=cx, y=cy,
              shape=dict(type='polygon', points=[[(x-cx)/width, (-y-cy)/height] for x,y in points]))
picture = dict(id='picture', kind='image', width=6, height=8, x=39, y=0, shape=dict(type='rectangle'))
work = dict(media='dvd', layers=[picture, marker], materials=[dict(id='background', spec='B9'),
            dict(id='dark', spec='A5'), dict(id='arrow', spec='RND')],
            assignments=[dict(id='mark', layer='marker', material='arrow')])
Path('ordinary.discdesign').write_text(json.dumps(work), encoding='utf-8')
for name, xy in [('one', (4, 4, 14, 26)), ('two', (18, 4, 28, 26))]:
    image = Image.new('RGBA', (32,32))
    ImageDraw.Draw(image).ellipse(xy, fill=(240, 170, 100, 255))
    image.save(name + '.png')
'''
        (clock / 'fixtures.py').write_text(fixtures, encoding='utf-8')
        cmds = {
            'ordinary': ['image', '--geo', 'geometry.json', '--no-photo-l', '--r-max', '54',
                         '--design-npy', 'ordinary.npy', '--textures-file', 'ordinary.textures.json'],
            'grating': ['gratingcard', 'one.png', 'two.png', '--angles', '0', '6', '--axis', 'x',
                        '--geo', 'geometry.json', '--centre', '39', '0', '--width', '5'],
        }
        with archived(BASE, temp, extra=('discprobe/synth',)) as old:
            # Generate identical, shared inputs with the current fixture generator.
            for work in (before, after):
                u, bit, sectors = 180518.44062237992, 133.3, 8192
                v = math.pi * ((54.6 / (bit * 1e-6))**2 - u*u) / (sectors * 38688)
                fit = dict(u=u, v=v, bit_nm_assumed=bit, measured_span_mm=[24, 58])
                (work / 'geometry.json').write_text(json.dumps(dict(fit=fit)), encoding='utf-8')
                run(REPO, clock, work, [str(clock / 'fixtures.py')])
            for source, work in ((old, before), (REPO, after)):
                run(source, clock, work, ['-m', 'discprobe', 'compose', 'ordinary.discdesign', '--out', 'ordinary.npy'])
                for name, args in cmds.items():
                    run(source, clock, work, ['-m', 'discprobe', *args, '--output', name + '.iso'])
        rows = {}
        for name in cmds:
            old, new = (folder / (name + '.iso') for folder in (before, after))
            expected = old.read_bytes()
            assert expected[16*2048+813:16*2048+829] == b'2026120212000000'
            assert new.read_bytes() == expected, name
            rows[name] = dict(bytes=len(expected), before_sha256=digest(old), after_sha256=digest(new), byte_equal=True)
        label_name = 'grating.labels.npy'
        assert (before / label_name).read_bytes() == (after / label_name).read_bytes()
        assert (before / 'ordinary.npy').read_bytes() == (after / 'ordinary.npy').read_bytes()
        return dict(base=git('rev-parse', BASE).decode().strip(), iso=rows, grating_labels_equal=True, ordinary_labels_equal=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output.resolve()
    output.write_text(json.dumps(verify(output.parent), indent=2) + '\n', encoding='utf-8')
