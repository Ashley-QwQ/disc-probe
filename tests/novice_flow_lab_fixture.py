"""Disc Lab with a sparse measurement image and controllable phase boundaries."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from disclab.__main__ import lab_env
from disclab.practice import prepare

lab = prepare(Path(sys.argv[1]))
hook = lab.root / 'test-hook'
hook.mkdir()
(hook / 'sitecustomize.py').write_text('''
import os
from pathlib import Path
import sys
import time

from disclab.boot import sitecustomize

lab = Path(os.environ['DISCPROBE_DISCLAB'])

def pause(phase):
    (lab / (phase + '.seen')).touch()
    until = time.monotonic() + 45
    while not (lab / (phase + '.go')).exists() and time.monotonic() < until:
        time.sleep(.03)

if 'random' in sys.orig_argv:
    from discprobe import randomdisc
    from discprobe.image_output import mark_checked
    from tests.sparse_fixture import zero_file

    def sparse_iso(path, sectors, *args, **kwargs):
        pause('generate')
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        zero_file(path, sectors * 2048)
        mark_checked(path, [])

    randomdisc.write_iso = sparse_iso

if 'burn' in sys.orig_argv:
    import disclab.burnmap
    from discprobe import ui

    # Photos are outside this fixture; extracting a texture map would scan the whole sparse file.
    disclab.burnmap.extract_map = lambda *_: None
    event = ui.event
    phases = set()

    def paced(kind, **fields):
        event(kind, **fields)
        phase = ('finalize' if kind == 'progress' and fields.get('fraction') == 1 else
                 'verify' if kind == 'verify_progress' else None)
        if phase and phase not in phases:
            phases.add(phase)
            pause(phase)

    ui.event = paced

if 'geo' in sys.orig_argv:
    import numpy as np
    from disclab.drive import LabDrive

    def contents(self, lba, count):
        return b"".join(np.random.default_rng(sector).bytes(2048)
                        for sector in range(lba, lba + count))

    LabDrive._content = contents
''', encoding='utf-8')

env = lab_env(lab)
env.update(PYTHONPATH=os.pathsep.join((str(hook), env['PYTHONPATH'])), DISCLAB_BURN_TIME='quick')
env.pop('DISC_PROBE_NO_DRIVES', None)
raise SystemExit(subprocess.call([sys.executable, '-X', 'utf8', '-B', '-m', 'discprobe', 'webui',
                                 '--new-instance', '--local-only', '--port', '0'], cwd=lab.root, env=env))
