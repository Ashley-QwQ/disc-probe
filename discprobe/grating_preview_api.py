"""A small, cancellable cache of solved grating previews for the editor."""
import base64
from collections import OrderedDict
from dataclasses import dataclass
from io import BytesIO
import re
from threading import Event, Lock

from .i18n import tr

MAX_SESSIONS = 3
SESSION = re.compile(r'[0-9a-f]{32}')


class Cancelled(Exception):
    pass


class Expired(Exception):
    pass


@dataclass
class Session:
    request: int
    stopped: Event
    preview: object = None

    def check(self):
        if self.stopped.is_set():
            raise Cancelled()


def png(image):
    with BytesIO() as out:
        image.save(out, format='PNG', compress_level=1)
        return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode('ascii')


class GratingPreviews:
    def __init__(self):
        self.sessions = OrderedDict()
        self.lock = Lock()
        self.solving = Lock()
        self.setup = None

    def handle(self, payload):
        from . import gratingcard as core
        from .grating_design import prepare

        if not isinstance(payload, dict):
            raise ValueError(tr('Invalid grating preview request.'))
        key, request = payload.get('session'), payload.get('request')
        operation = payload.get('operation')
        if (not isinstance(key, str) or not SESSION.fullmatch(key)
                or type(request) is not int or not 0 <= request < 2**53):
            raise ValueError(tr('Invalid grating preview request.'))
        if operation == 'frame':
            angle = core.preview_angles([payload.get('angle')], limit=1)[0]
            quality = payload.get('quality')
            if quality not in ('quick', 'fine'):
                raise ValueError(tr('Invalid grating preview request.'))
        elif operation not in ('prepare', 'cancel'):
            raise ValueError(tr('Invalid grating preview request.'))

        with self.lock:
            previous = self.sessions.get(key)
            if previous is not None and request <= previous.request:
                raise Cancelled()
            preview = previous.preview if previous is not None and operation == 'frame' else None
            if operation == 'frame' and preview is None:
                raise Expired()
            if previous is not None:
                previous.stopped.set()
            entry = self.sessions[key] = Session(request, Event(), preview)
            self.sessions.move_to_end(key)
            while len(self.sessions) > MAX_SESSIONS:
                self.sessions.popitem(last=False)[1].stopped.set()

        if operation == 'cancel':
            return {}
        if operation == 'frame':
            frame = png(preview.render(angle, quality, entry.check))
            entry.check()
            return dict(angle_deg=angle, quality=quality, png=frame)

        # One initial solve at a time. A superseded solve checks for cancellation between
        # groups of cells. The angle slider only renders from the prepared weights.
        with self.solving:
            entry.check()
            design = prepare(payload.get('document'), allow_ordinary=True)
            if self.setup is None:
                self.setup = core.response_setup()
            preview = core.solve_preview(design, *self.setup, check=entry.check)
            preview.prepare_exposure(entry.check)
            report = core.preview_report(preview, entry.check)
            report['targets'] = [png(image) for image in preview.targets()]
            report['visibility'] = dict(box_mm=[(design.box[0] * 120 / core.GRID) - 60,
                                                (design.box[1] * 120 / core.GRID) - 60,
                                                design.width, (design.box[3] - design.box[1]) * 120 / core.GRID],
                                        images=[png(image) for image in preview.overlays(entry.check)])
            report['thresholds']['tilt_separation_deg'] = core.TILT_SPAN_WARNING
            with self.lock:
                entry.check()
                entry.preview = preview
        return report
