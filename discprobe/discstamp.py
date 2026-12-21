"""Build a DVD disc number as a read-only overlay in data-side coordinates."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

from . import i18n

CLOCK = 6.0
RADIUS_MM = 52.25
HEIGHT_MM = 2.8
PADDING_MM = 0.5
SEED = 20261129
# Dark backing. A37062 (the check-disc background) pushed one block of a real design to a
# frame-end |DSV| of 148; this two-line texture stays at 20 alone and 36 over that design.
# Its darkness comes from the LED model (burn_y 0.165 vs 0.521); not yet seen on a disc.
BACKING = 'A2260AA35152FD8D'

# Seven rows of five pixels each. Bit 4 is the left edge of a row.
FONT = {
    '0': (14, 17, 19, 21, 25, 17, 14), '1': (4, 12, 4, 4, 4, 4, 14),
    '2': (14, 17, 1, 2, 4, 8, 31), '3': (30, 1, 1, 14, 1, 1, 30),
    '4': (2, 6, 10, 18, 31, 2, 2), '5': (31, 16, 16, 30, 1, 1, 30),
    '6': (14, 16, 16, 30, 17, 17, 14), '7': (31, 1, 2, 4, 8, 8, 8),
    '8': (14, 17, 17, 14, 17, 17, 14), '9': (14, 17, 17, 15, 1, 1, 14),
    'A': (14, 17, 17, 31, 17, 17, 17), 'B': (30, 17, 17, 30, 17, 17, 30),
    'C': (14, 17, 16, 16, 16, 17, 14), 'D': (30, 17, 17, 17, 17, 17, 30),
    'E': (31, 16, 16, 30, 16, 16, 31), 'F': (31, 16, 16, 30, 16, 16, 16),
    'G': (14, 17, 16, 23, 17, 17, 15), 'H': (17, 17, 17, 31, 17, 17, 17),
    'I': (14, 4, 4, 4, 4, 4, 14), 'J': (7, 2, 2, 2, 2, 18, 12),
    'K': (17, 18, 20, 24, 20, 18, 17), 'L': (16, 16, 16, 16, 16, 16, 31),
    'M': (17, 27, 21, 21, 17, 17, 17), 'N': (17, 25, 21, 19, 17, 17, 17),
    'O': (14, 17, 17, 17, 17, 17, 14), 'P': (30, 17, 17, 30, 16, 16, 16),
    'Q': (14, 17, 17, 17, 21, 18, 13), 'R': (30, 17, 17, 30, 20, 18, 17),
    'S': (15, 16, 16, 14, 1, 1, 30), 'T': (31, 4, 4, 4, 4, 4, 4),
    'U': (17, 17, 17, 17, 17, 17, 14), 'V': (17, 17, 17, 17, 17, 10, 4),
    'W': (17, 17, 17, 21, 21, 27, 17), 'X': (17, 17, 10, 4, 10, 17, 17),
    'Y': (17, 17, 10, 4, 4, 4, 4), 'Z': (31, 1, 2, 4, 8, 16, 31),
    '-': (0, 0, 0, 31, 0, 0, 0), ' ': (0,) * 7,
}


def refusal(message):
    from .zh import TEXT
    return ValueError(f'{TEXT[message]} / {message}')


DVD_ONLY = 'Disc-number stamping is available for DVD only.'
NEED_NUMBER = '--stamp-number requires --disc-number.'
GEOMETRY = 'Disc-number stamping needs the DVD geometry in the ISO .image.json file.'
CORRECTION = 'The DVD angle correction for this ISO could not be loaded.'
LAYOUT = 'The ISO layout record is invalid for disc-number stamping.'
END = 'The disc-number area extends past the end of the ISO.'
FILESYSTEM = 'The disc-number area overlaps protected ISO sectors.'
IDENTITY = 'The disc-number area overlaps disc identity sectors.'


@dataclass(frozen=True)
class Placement:
    number: str
    clock: float = CLOCK
    radius_mm: float = RADIUS_MM
    height_mm: float = HEIGHT_MM

    def __post_init__(self):
        if not isinstance(self.number, str) or not self.number.strip() or len(self.number) > 40:
            raise refusal('Enter a disc number of 1 to 40 characters.')
        if any(char not in FONT for char in self.number):
            raise refusal('The disc number can use only 0–9, A–Z, a hyphen and spaces.')
        if (not all(math.isfinite(x) for x in (self.clock, self.radius_mm, self.height_mm))
                or not 0 <= self.clock <= 12 or self.height_mm <= 0 or self.radius_range[0] <= 0):
            raise refusal('Give a clock position from 0 to 12, a positive letter height and a radius outside the centre.')

    @property
    def angle(self):
        return math.pi / 2 - (self.clock % 12) * math.tau / 12

    @property
    def half_width(self):
        return (len(self.number) * 6 - 1) * (self.height_mm / 14) + PADDING_MM

    @property
    def half_depth(self):
        return self.height_mm / 2 + PADDING_MM

    @property
    def radius_range(self):
        return self.radius_mm - self.half_depth, math.hypot(self.radius_mm + self.half_depth, self.half_width)

    def sample(self, x, y):
        """Return a board mask and a stroke mask at the given design coordinates."""
        import numpy as np

        cos, sin = math.cos(self.angle), math.sin(self.angle)
        across = x * -sin + y * cos
        outward = x * cos + y * sin - self.radius_mm
        board = ((across >= -self.half_width) & (across < self.half_width)
                 & (outward >= -self.half_depth) & (outward < self.half_depth))
        dot = self.height_mm / 7
        rows = np.asarray([FONT[char] for char in self.number], dtype=np.uint8)
        col = np.floor((across + self.half_width - PADDING_MM) / dot)
        row = np.floor((outward + self.height_mm / 2) / dot)
        in_text = (col >= 0) & (col < len(self.number) * 6 - 1) & (col % 6 < 5) & (row >= 0) & (row < 7)
        col = np.where(in_text, col, 0).astype(np.intp)
        row = np.where(in_text, row, 0).astype(np.intp)
        stroke = in_text & (((rows[col // 6, row] >> (4 - col % 6)) & 1) != 0)
        return board, stroke


@dataclass(frozen=True)
class Stamp:
    placement: Placement
    patches: tuple
    sectors: tuple  # file-relative LBAs

    def image(self, path, identity=None):
        from . import discid
        blocks = sorted({lba // 16 * 16 for lba in self.sectors})
        # Spread up to eight reads through the stamp, including both edges.
        count = min(8, len(blocks))
        samples = {blocks[i * (len(blocks) - 1) // max(1, count - 1)] for i in range(count)}
        patches = self.patches
        if isinstance(identity, discid.PatchedImage):
            patches = sorted((*patches, *identity.patches))
            samples.update(identity.verification_lbas())
        return discid.PatchImage(path, patches, verification_lbas=samples)

    def metadata(self):
        from . import discid
        digest = hashlib.sha256()
        for chunk in discid.patch_chunks(discid.PATCH_MAGIC, self.patches):
            digest.update(chunk)
        return dict(number=self.placement.number, clock=self.placement.clock, radius_mm=self.placement.radius_mm,
                    height_mm=self.placement.height_mm, radius_range_mm=list(self.placement.radius_range),
                    sha256=digest.hexdigest(), segments=len(self.patches), sectors=len(self.sectors),
                    bytes=sum(len(data) for _, data in self.patches))


def _correction(path, spec):
    from . import imagedisc

    photo = spec.get('photo_l') or {}
    binding = spec.get('starter_check')
    if isinstance(photo, dict) and photo.get('origin') == 'starter-preset':
        proof = photo.get('provenance') or {}
        binding = dict(path=proof.get('starter'), sha256=proof.get('starter_sha256'))
    try:
        if binding is not None:
            from . import starter
            document, digest = starter.read(binding['path'])
            if digest != binding['sha256']:
                raise ValueError('starter changed')
            return starter.correction(document)
        if spec.get('correction'):
            file = path.parent / spec['correction']
            return imagedisc.load_correction(str(file))
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        raise refusal(CORRECTION) from None
    return None


def _protected(path, spec, first, total):
    from . import discid, iso9660

    def lba(value):
        if type(value) is not int or not 0 <= value <= total:
            raise refusal(LAYOUT)
        return value

    def ranges(values):
        result = [(lba(a), lba(b)) for a, b in values]
        if any(a > b for a, b in result):
            raise refusal(LAYOUT)
        return result

    identity = []
    try:
        filesystem = [(0, max(first, lba(spec.get('first_data_lba', 0)), lba(spec.get('lead_lba', 0))))]
        structures = spec.get('iso9660_lbas', [k for k in iso9660.SECTORS if k < total and not first])
        filesystem.extend((lba(k), lba(k + 1)) for k in structures)
        if not first:
            filesystem.append((0, min(16, total)))
            with path.open('rb') as stream:
                def read_sectors(start, count):
                    stream.seek(start * 2048)
                    return stream.read(count * 2048)

                result = discid.inspect_copies(read_sectors, discid.recorded_total(read_sectors, total))
                identity.extend((c['lba'], c['lba'] + 4) for c in result['copies'] if c['status'] != 'missing')
                extent = discid.extent(read_sectors)
                if extent is not None:
                    identity.append((extent[0], extent[0] + extent[1] // 2048))
        layout = spec.get('disc_identity_layout') or {}
        identity.extend(ranges(layout.get('overwritten_lba', ())))
        files = spec.get('disc_files') or {}
        identity.extend(ranges(files.get('identity_lba', ())))
        filesystem.extend(ranges(files.get('occupied_lba', ())))
    except (AttributeError, TypeError, ValueError):
        raise refusal(LAYOUT) from None
    return identity, filesystem


def _slope_bound(correction):
    """Conservative bound on |d phi / dr| for the clipped correction, in degrees/mm."""
    import numpy as np
    from .imagedisc import Correction, SplineCorrection

    if correction is None:
        return 0.0
    if isinstance(correction, Correction):
        x = max(abs(correction.lo - 40), abs(correction.hi - 40)) / 15
        return float(np.polyval(np.abs(np.polyder(correction.coef)), x)) / 15
    if isinstance(correction, SplineCorrection):
        try:
            # The derivative spline is a convex combination of its coefficients.
            return float(np.max(np.abs(correction.spline.derivative().c)))
        except ValueError:
            pass
    return math.inf


def _bright_labels(x, y):
    import numpy as np
    from .imagedisc import CELL_MM, HALF_MM, SIZE

    ix = np.floor((x + HALF_MM) / CELL_MM).astype(np.uint64)
    iy = np.floor((HALF_MM - y) / CELL_MM).astype(np.uint64)
    h = (ix + iy * SIZE + np.uint64(SEED)) * np.uint64(0x9E3779B97F4A7C15)
    h = (h ^ (h >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
    h = (h ^ (h >> 27)) * np.uint64(0x94D049BB133111EB)
    return 1 + (h ^ (h >> 31)) % 8


def build(path, placement, *, media='dvd'):
    """Plan sorted byte segments for the rectangle, with no writes to the ISO."""
    if media != 'dvd':
        raise refusal(DVD_ONLY)
    from . import image_output

    path = Path(path)
    file_sectors = image_output.finished_stat(path).st_size // 2048
    try:
        spec = json.loads(path.with_suffix('.image.json').read_text(encoding='utf-8'))
        if not isinstance(spec, dict):
            raise TypeError
    except (OSError, ValueError, TypeError):
        raise refusal(GEOMETRY) from None
    if spec.get('media', 'dvd') != 'dvd' or str(spec.get('kind', '')).startswith(('cd-', 'bd-')):
        raise refusal(DVD_ONLY)
    try:
        u, v, bit_mm = (float(spec[key]) for key in ('u', 'v', 'bit_nm'))
    except (ValueError, TypeError, KeyError, OverflowError):
        raise refusal(GEOMETRY) from None
    bit_mm *= 1e-6
    if not all(math.isfinite(x) and x > 0 for x in (u, v, bit_mm)):
        raise refusal(GEOMETRY)
    first = spec.get('first_lba', 0)
    if type(first) is not int or first < 0:
        raise refusal(LAYOUT)
    total = first + file_sectors
    if spec.get('total_sectors', total) != total:
        raise refusal(LAYOUT)

    import numpy as np
    from . import calib, imagedisc
    from .checkdisc import TEXTURES

    bits, byte_bits = calib.sector_bits('dvd', 1)
    r0, r1 = placement.radius_range
    # The sidecar's u is already the one used to write the ISO, including photo L.
    def sector_at(r):
        return (math.pi / v / bits) * (r / bit_mm - u) * (r / bit_mm + u)

    start, stop = sector_at(r0), sector_at(r1)
    if not math.isfinite(stop) or stop > total:
        raise refusal(END)
    if not math.isfinite(start) or start < first:
        raise refusal(FILESYSTEM)
    if r1 > imagedisc.HALF_MM:
        raise refusal(END)
    identity, filesystem = _protected(path, spec, first, total)
    correction = _correction(path, spec)
    palette = np.stack([imagedisc.texture_bytes(t, np.array([0]))[0] for t in (BACKING, *TEXTURES[1:9])])
    patches, covered = [], []
    # Bound the angle over half a sector using d(theta)/dn = 1/s and
    # d(r)/dn = v*b*b/(2*pi*r). The smallest recorded r gives both maxima.
    inner = u * bit_mm
    advance = bits * bit_mm / (2 * inner)
    radius_advance = advance * v * bit_mm / (2 * math.pi)
    angular_margin = (math.atan2(placement.half_width, r0) + advance
                      + math.radians(_slope_bound(correction) * radius_advance) + 1e-9)
    for lo in range(math.floor(start), math.ceil(stop), 128):
        lbas = np.arange(lo, min(lo + 128, math.ceil(stop)))
        if angular_margin < math.pi:
            _, theta = imagedisc._design_polar(u, v, bit_mm, (lbas + .5) * bits, correction)
            if not np.isfinite(theta).all():
                raise refusal(CORRECTION)
            lbas = lbas[np.abs((theta - placement.angle + math.pi) % math.tau - math.pi) <= angular_margin]
            if not len(lbas):
                continue
        r, theta = imagedisc._design_polar(u, v, bit_mm, lbas[:, None] * bits + byte_bits, correction)
        if not np.isfinite(theta).all():
            raise refusal(CORRECTION)
        x, y = r * np.cos(theta), r * np.sin(theta)
        board, strokes = placement.sample(x, y)
        touched = board.any(axis=1)
        if not touched.any():
            continue
        lbas, board, strokes = lbas[touched], board[touched], strokes[touched]
        covered.extend(lbas.tolist())
        labels = np.zeros(board.shape, np.uint8)
        labels[strokes] = _bright_labels(x[touched][strokes], y[touched][strokes])
        user = palette[labels, np.arange(2048)] ^ imagedisc._scramble_masks('dvd', lbas)
        for lba, mask, data in zip(lbas.tolist(), board, user):
            edges = np.flatnonzero(np.diff(mask, prepend=False, append=False))
            for left, right in edges.reshape(-1, 2).tolist():
                offset = (lba - first) * 2048 + left
                part = data[left:right].tobytes()
                if patches and patches[-1][0] + len(patches[-1][1]) == offset:
                    patches[-1][1].extend(part)
                else:
                    patches.append((offset, bytearray(part)))

    if not patches:
        raise refusal('No recorded bytes fall inside the disc-number area.')
    for ranges, message in ((identity, IDENTITY), (filesystem, FILESYSTEM)):
        indices = np.searchsorted(covered, [a for a, _ in ranges])
        if any(i < len(covered) and covered[i] < b for i, (_, b) in zip(indices, ranges)):
            raise refusal(message)
    return Stamp(placement, tuple((offset, bytes(data)) for offset, data in patches),
                 tuple(lba - first for lba in covered))


def preview(iso, placement, output=None):
    """Draw the same straight rectangle on the data-side design preview."""
    import numpy as np
    from PIL import Image, ImageDraw
    from .imagedisc import _grid_coords

    iso = Path(iso)
    base = iso.with_suffix('.preview.png')
    output = Path(output or iso.with_suffix('.stamp-preview.png')).absolute()
    if output.suffix.lower() != '.png' or output.resolve() == base.resolve():
        raise refusal('Choose a separate PNG path for the disc-number preview.')
    if base.exists():
        with Image.open(base) as image:
            image = image.convert('RGB')
    else:
        image = Image.new('RGB', (1200, 1200), 'white')
        draw = ImageDraw.Draw(image)
        draw.ellipse((0, 0, 1199, 1199), fill='#c9c4cc', outline='#8a847a')
        draw.ellipse((525, 525, 674, 674), fill='white', outline='#8a847a')
    width, height = image.size
    x, _ = _grid_coords(width)
    _, y = _grid_coords(height)
    # Restrict pixel sampling to a tight box around the board.
    cos, sin = math.cos(placement.angle), math.sin(placement.angle)
    cx, cy = placement.radius_mm * cos, placement.radius_mm * sin
    dx = placement.half_width * abs(sin) + placement.half_depth * abs(cos)
    dy = placement.half_width * abs(cos) + placement.half_depth * abs(sin)
    xs = np.flatnonzero(np.abs(x[0] - cx) <= dx)
    ys = np.flatnonzero(np.abs(y[:, 0] - cy) <= dy)
    if len(xs) and len(ys):
        box = (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)
        board, strokes = placement.sample(x[:, xs], y[ys, :])
        region = np.array(image.crop(box))
        region[board] = (35, 35, 35)
        region[board & strokes] = (226, 226, 226)
        image.paste(Image.fromarray(region), box[:2])
    # Refresh the preview atomically, even if an existing name is a hard link.
    import os
    import tempfile
    fd, name = tempfile.mkstemp(suffix='.png', dir=output.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            image.save(stream, format='PNG')
        os.replace(name, output)
    finally:
        Path(name).unlink(missing_ok=True)
    return output


def announce(stamp, output, metadata):
    p = stamp.placement
    lo, hi = p.radius_range
    print(i18n.tr('Disc number {number} at {clock} o’clock, r {lo}–{hi} mm, {sectors} sectors.').format(
        number=p.number, clock=f'{p.clock:g}', lo=f'{lo:.2f}', hi=f'{hi:.2f}', sectors=metadata['sectors']), flush=True)
    print(i18n.tr('Disc-number patch: {segments} segments, {bytes} bytes, SHA-256 {sha256}.').format(**metadata), flush=True)
    print(i18n.tr('Disc-number preview: {path}').format(path=output), flush=True)


def add_options(parser):
    parser.add_argument('--stamp-clock', type=float, default=CLOCK,
                        help='clock position on the data side, clockwise from 12 (default: 6)')
    parser.add_argument('--stamp-radius-mm', type=float, default=RADIUS_MM,
                        help='disc-number centre radius in mm (default: 52.25)')
    parser.add_argument('--stamp-height-mm', type=float, default=HEIGHT_MM,
                        help='disc-number letter height in mm (default: 2.8)')


def run(args):
    p = Placement(args.number, args.stamp_clock, args.stamp_radius_mm, args.stamp_height_mm)
    stamp = build(args.iso, p)
    announce(stamp, preview(args.iso, p, args.output), stamp.metadata())
