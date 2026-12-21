"""Build offline DVD check discs and CD photo targets from measured geometry."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

import numpy as np
from PIL import Image

TARGET_SHA256 = '052d1835137d0b9173251d14ea44212b85acef2e8eb7c3970957114991565be7'
FEATURES = Path(__file__).with_name('data') / 'check_target_features.png'
# Chosen for RITEKF1 DVD-R; unverified on other batches. Order is label identity.
# Source: docs/goals/calib-simple/layout_round2.json, textures.
TEXTURES = (
    'A37062', 'DD5AA565C8A4A565',
    '66C47EC0E4B6D9A37595759971AD66A67EC0E27BF894EE75B4CAEB66AD',
    'CC67', 'F9', '957CD4D880B2D5F2BDD2CB98FBD1D2DBD49569ECD8C5DBD2',
    '8DCDE6FBC0CDCBD5A3', 'E683D7787D15C08ED5912A978345D8858D8F2A2AFB8B',
    '8D91858EC8859195D18B92', 'RND',
)
RANDOM = ((24.6, 26.0), (57.85, 58.198))
CD_TARGET_MM = (26.2, 57.2)
BD_TARGET_MM = (26.2, 57.2)
# Runs of mostly 3T and mostly 6T, the pair DiscImageStudio's Blu-ray pictures use. A Blu-ray drive inserts DC
# control bits that keep marks and spaces near half and half whatever the byte, so a duty-cycle pair (the A5/B9
# of calibdisc) has nothing to show; only run length, and the diffraction it causes, differs. Not yet seen in a
# phone photo: the first burn is the test (docs: research/bd-1210/PLAN.md).
BD_TEXTURES = ('AA', '44')
# A Blu-ray recording unit is 32 sectors; a burner writes whole units.
BD_UNIT_SECTORS = 32
BD_GUARD_MM = 57.6
DIS_PRESET_REFUSAL = ('导入的 DiscImageStudio 预设不能用来做检查盘：照片要对照 disc-probe 的 geo 测量来量，'
                      '结果也存进那次测量。请用这批盘的 geo 测量（在别的文件夹就把旧的 results 拷过来）。 / '
                      'A check disc cannot be made from an imported DiscImageStudio preset: the photos are '
                      'measured against a disc-probe geo run and their result is saved to it. Use the geo run '
                      'this batch was measured with (copy the old results folder across if it is elsewhere).')


def build_design() -> np.ndarray:
    """Rebuild target_B + round2.artifacts at the original 20 um cell centres.

    The PNG is the original boolean features.npy, losslessly packed as one bit
    per cell. Keep the uint64 hash, radius inequalities and row order unchanged.
    """
    with Image.open(FEATURES) as image:
        if image.mode != '1' or image.size != (6000, 6000):
            raise ValueError('The packaged check-disc feature map is invalid.')
        features = np.asarray(image, dtype=bool)
    labels = np.empty((6000, 6000), dtype=np.uint8)
    axis = (np.arange(6000) + .5) * .02 - 60
    ix = np.arange(6000, dtype=np.uint64)[None, :]
    for y0 in range(0, 6000, 200):
        radius = np.hypot(axis[None, :], axis[y0:y0+200, None])
        iy = np.arange(y0, y0+len(radius), dtype=np.uint64)[:, None]
        with np.errstate(over='ignore'):
            h = (ix + iy * 6000 + np.uint64(20261111)) * np.uint64(0x9E3779B97F4A7C15)
            h = (h ^ (h >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
            h = (h ^ (h >> 27)) * np.uint64(0x94D049BB133111EB)
            h = h ^ (h >> 31)
        bright = (1 + h % 8).astype(np.uint8)
        block = bright.copy()
        block[features[y0:y0+len(radius)]] = 0  # polarity B
        rim = (radius >= 57.1) & (radius <= 57.7)
        block[rim] = bright[rim]
        block[(radius < 24.6) | (radius > 58.)] = 9
        for lo, hi in RANDOM:
            block[(radius >= lo) & (radius < hi)] = 9
        labels[y0:y0+len(radius)] = block
    return labels


def _pn_target(annulus, textures):
    """The reader's PN code at the same 20 um cell centres as the recorded trial, inside `annulus`, with the
    12 o'clock arrow; label 0 and 1 are textures[0] and textures[1], the arrow's MIX texture is appended."""
    from . import gratingcard, imagedisc, pcal

    target = pcal.design_burn()
    axis = (np.arange(imagedisc.SIZE) + .5) * imagedisc.CELL_MM - imagedisc.HALF_MM
    labels = np.empty((len(axis), len(axis)), np.uint8)
    lo, hi = annulus
    for row in range(0, len(axis), 256):
        x, y = axis[None, :], -axis[row:row + 256, None]
        r = np.hypot(x, y)
        labels[row:row + len(y)] = (target.value(r, np.arctan2(y, x)) > .5) & (r >= lo) & (r <= hi)
    textures = list(textures)
    # The CARDB arrow (r=43.51–52.77 mm) fits inside the measured annulus.
    # Its distinct MIX texture replaces the PN code only inside the arrow.
    gratingcard.add_arrow(labels, textures, annulus)
    return target, labels, textures


def build_cd_design():
    """Use the reader's PN code at the same 20 um cell centres as the recorded trial."""
    return _pn_target(CD_TARGET_MM, ['AA', '0D'])


def build_bd_design():
    """The CD photo target, laid out on a Blu-ray with BD_TEXTURES."""
    return _pn_target(BD_TARGET_MM, BD_TEXTURES)


def cd_target_sectors(document, requested):
    from . import burn_gate, cd

    total = requested
    if total is None:
        last = (document.get('setup') or {}).get('last_lba')
        if type(last) is not int or last < 0:
            raise ValueError('The geo run has no known sector count; give --sectors N.')
        # The standard 80-minute trial left closure room for Windows IMAPI.
        total = min(last + 1, burn_gate.cd_image_sectors())
    cd.check_capacity(total)
    return total


def run_cd(args):
    from . import burn_gate, cd, cdimage, coverage, guide, image_output, imagedisc, job_io, starter, tiledisc, ui
    from .__main__ import _warn_other_run
    from .works_link import check_work, image_completed

    path = Path(args.geo).resolve()
    if path.is_dir():
        path /= 'summary.json'
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
        fit = document['fit']
        setup = document.get('setup') or {}
        if document.get('format') == starter.FORMAT or fit.get('media') != 'cd' or setup.get('first_track_audio'):
            raise ValueError('Use the geo run for a data CD to make its photo target.')
        if fit.get('model') == 'dis_import':
            raise ValueError(DIS_PRESET_REFUSAL)
        geometry = tuple(float(fit[k]) for k in ('u', 'v', 'bit_nm_assumed'))
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError('Use the geo run folder or its summary.json with a data CD geometry fit.') from None
    if not all(np.isfinite(x) and x > 0 for x in geometry):
        raise ValueError('The CD geometry fit must have positive finite u, v and bit length.')
    if warning := coverage.range_warning(fit, CD_TARGET_MM):
        raise ValueError('The measured geometry must cover the CD photo target from 26.2 to 57.2 mm. ' + warning)
    total = cd_target_sectors(document, args.sectors)
    if total <= cdimage.sectors_to_radius(*geometry, 57.6):
        raise ValueError('The CD image needs room for the seven target rings and the outer guard at 57.6 mm.')

    args.geo = str(path)
    _warn_other_run(args, fit)
    correction = imagedisc.load_correction(args.correction) if args.correction else None
    if not args.output:
        args.output = 'iso/cd-target-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.iso'
    check_work(args)
    job_io.check_space(args.output, job_io.iso_size(total))
    target, design, textures = build_cd_design()
    layout = 'mode2form1'
    meta = dict(check_disc=True, design=target.name, geometry_from=str(path),
                rings_mm=[r for r, _, _ in target.rings], cd_sector_layout=layout,
                correction=str(Path(args.correction).resolve()) if args.correction else None, along_track_frames=0)
    if mid := burn_gate.measurement_mid(path):
        meta['calibration_mid'] = mid
    previous = cd.sector_layout()
    cd.set_sector_layout(layout)
    try:
        with ui.writing(args.output, total) as log:
            spec = cdimage.write_iso(args.output, design, *geometry, total, textures=textures,
                                     correction=correction, meta=meta, log=log)
            problems = image_output.verify_generated(args.output, cdimage.verify_iso, design, *geometry, total,
                                                     textures=textures, correction=correction, samples=300)
            if not problems:
                from .iso_recipes import capture_picture
                capture_picture(args.output, spec, design, correction)
    finally:
        cd.set_sector_layout(previous)
    if problems:
        raise ValueError('CD target verification failed: ' + '; '.join(problems[:5]))
    print(f'Verified: 300 sampled sectors match the design. Spec: {spec}')
    tiledisc.preview(design, textures, str(Path(args.output).with_suffix('.preview.png')))
    print(f'CD Mode 2 Form 1 cdrdao TOC: {cd.write_cdrdao_toc(args.output, layout)}')
    image_completed(args)
    ui.iso_ready(args.output)
    print('Use another blank data CD from the same batch. Use the burn page or a Mode 2 Form 1 burner.')
    print(f'After burning, photograph it from the page (or photo --media cd --run {guide.quote(str(path.parent))} '
          '--photos <files> --disc-id <code>).')


def bd_geometry(fit):
    """(u, v, bit_nm) for imagedisc from either Blu-ray fit: the angle ladder measures u and v itself, the
    constant-linear-speed fit measures r0 and the pitch, which are the same spiral (calibdisc.geometry)."""
    from . import calibdisc

    if fit.get('model') == 'clv':
        bit = 74.5
        u, v = calibdisc.geometry(float(fit['r0_mm']), float(fit['pitch_um']), bit)
        return u, v, bit
    return tuple(float(fit[k]) for k in ('u', 'v', 'bit_nm_assumed'))


def bd_start_psn(setup, spare):
    """The physical sector of LBA 0, which seeds the scrambling: None for the data zone's own start.

    A BD-RE is usually formatted with spare areas (the drive's default format), which moves LBA 0 past the
    inner spare area; the geo run cannot tell, so a BD-RE needs the user to say which."""
    from . import imagedisc

    name = str((setup or {}).get('profile_name') or '')
    if spare is None:
        if 'BD-RE' in name:
            raise ValueError('This geometry was measured on a BD-RE. A BD-RE formatted with spare areas (the usual '
                             'format) starts its sectors after the inner spare area, which changes the scrambling: '
                             'add --bd-re-spare, or --bd-no-spare if it was formatted without spare areas.')
        return None
    return imagedisc.BD_SPARE_START_PSN if spare else None


def run_bd(args):
    """The CD photo target on a Blu-ray: same PN code, rings and arrow, every byte where the LDC puts it."""
    from . import coverage, guide, image_output, imagedisc, job_io, tiledisc, ui
    from .works_link import check_work, image_completed

    path = Path(args.geo).resolve()
    if path.is_dir():
        path /= 'summary.json'
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
        fit = document['fit']
        setup = document.get('setup') or {}
        if not (fit.get('model') == 'clv' or fit.get('media') == 'bd'):
            raise ValueError('This geometry was not measured on a Blu-ray; use --media dvd or --media cd.')
        if fit.get('model') == 'dis_import':
            raise ValueError(DIS_PRESET_REFUSAL)
        u, v, bit = bd_geometry(fit)
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError('Use the geo run folder or its summary.json with a Blu-ray geometry fit.') from None
    if not all(np.isfinite(x) and x > 0 for x in (u, v, bit)):
        raise ValueError('The Blu-ray geometry fit must have positive finite radius, pitch and bit length.')
    if warning := coverage.range_warning(fit, list(BD_TARGET_MM)):
        raise ValueError('The measured geometry does not cover the photo target from 26.2 to 57.2 mm reliably; '
                         'measure this batch again. ' + warning)
    start_psn = bd_start_psn(setup, args.bd_spare)
    total = args.sectors
    if total is None:
        last = setup.get('last_lba')
        if type(last) is not int or last < 0:
            raise ValueError('The geo run has no known sector count; give --sectors N.')
        total = last + 1
    if type(total) is not int or total <= 0:
        raise ValueError('Give a positive sector count.')
    total -= total % BD_UNIT_SECTORS
    sector_bits = imagedisc.BD_RUB_BITS / BD_UNIT_SECTORS
    if bit * 1e-6 * np.sqrt(u * u + v * total * sector_bits / np.pi) <= BD_GUARD_MM:
        raise ValueError(f'The image needs room for the target rings and the outer guard at {BD_GUARD_MM} mm; '
                         'give the sector count of the whole blank (info prints it).')
    args.geo = str(path)
    if not args.output:
        args.output = 'iso/bd-check-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.iso'
    check_work(args)
    job_io.check_space(args.output, job_io.iso_size(total))
    extras = dict(media='bd', start_psn=start_psn)
    meta = dict(check_disc=True, design=None, geometry_from=str(path), experimental=True,
                geometry_model=fit.get('model') or 'angle ladder')
    if correction := _run_correction(fit, path):
        extras['correction'], meta['correction'] = correction
    target, design, textures = build_bd_design()
    meta.update(design=target.name, rings_mm=[r for r, _, _ in target.rings])
    print('Experimental Blu-ray photo check disc: the AA/44 textures have not been seen in a phone photo yet.')
    with ui.writing(args.output, total) as log:
        spec = imagedisc.write_iso(args.output, design, u, v, bit, total, textures=textures, lead_lba=0,
                                   meta=meta, log=log, **extras)
        problems = image_output.verify_generated(args.output, imagedisc.verify_iso, design, u, v, bit, total,
                                                 textures=textures, lead_lba=0, samples=300, **extras)
    if problems:
        raise ValueError('Check-disc verification failed: ' + '; '.join(problems[:5]))
    print(f'Verified: 300 sampled sectors match the design. Spec: {spec}')
    tiledisc.preview(design, textures, str(Path(args.output).with_suffix('.preview.png')))
    image_completed(args)
    ui.iso_ready(args.output)
    for line in guide.burn_steps(args.output, 'bd'):
        print(line)
    print('After burning, photograph it and read the photos with photo --media bd --run '
          f'{guide.quote(str(path.parent))} --photos <files> --disc-id <code>.')


def _run_correction(fit, path):
    """The geo run's automatic angle correction and its path, or None."""
    from . import imagedisc

    if not fit.get('correction_file'):
        return None
    # Lay the target out as image will lay the picture out: with the run's automatic angle correction. Without
    # it a bent disc keeps its bend on the check disc, the photos see an S rather than c + L/r and are refused
    # (shape_not_1_over_r), and a milder bend would be counted twice, once in L and once in the correction
    # (Disc Lab, S-shaped pitch 2 deg peak, 2026-12-05).
    name = fit['correction_file']
    if Path(name).name != name:
        raise ValueError('invalid automatic correction filename')
    if fit.get('completion_status') == 'correction_unvalidated':
        raise ValueError('The angle correction of this geo run failed independent validation, so a check disc '
                         'laid out with it would not test the geometry. Measure this batch again.')
    source = path.parent / name
    if not source.is_file():
        raise ValueError('The automatic angle correction is missing; restore correction.json for this geo run.')
    print(f'Using the automatic angle correction: {source}')
    return imagedisc.load_correction(str(source)), str(source.resolve())


def target_sectors(document, requested, trial):
    total = requested
    if trial:
        if total is not None and total != document['capacity_sectors']:
            raise ValueError('A starter check disc uses the writable capacity of the identified blank DVD.')
        total = document['capacity_sectors']
    if total is None:
        last = (document.get('setup') or {}).get('last_lba')
        if type(last) is not int or last < 0:
            raise ValueError('The geo run has no known sector count; give --sectors N.')
        total = last + 1
    if type(total) is not int or total <= 32:
        raise ValueError('Give a sector count greater than 32 so the check disc can be written and verified.')
    return total


def run(args):
    """Build and verify a target using timing geometry only, before any photo L."""
    from . import coverage, guide, image_output, imagedisc, job_io, starter, ui
    from .works_link import check_work, image_completed

    path = Path(args.geo)
    if path.is_dir():
        path /= 'summary.json'
    trial = starter.is_record(path)
    try:
        document, trial_sha = starter.read(path) if trial else (json.loads(path.read_text(encoding='utf-8')), None)
        if not trial and document.get('format') == starter.FORMAT:
            raise ValueError('Use the original starter.json with its check-disc records.')
        fit = document['fit']
        if fit.get('media') == 'cd':
            raise ValueError('This geometry was measured on a CD; add --media cd.')
        if fit.get('media', 'dvd') != 'dvd':
            raise ValueError('Use DVD geometry or a data CD run with --media cd.')
        if fit.get('model') == 'dis_import':
            # Its photos are read against a geo run and their result is saved there; an imported preset is
            # neither, and laying the target out from u and v alone would also drop the preset's pitch terms.
            raise ValueError(DIS_PRESET_REFUSAL)
        u, v, bit = (float(fit[k]) for k in ('u', 'v', 'bit_nm_assumed'))
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError('Use the geo run folder or its summary.json with a DVD geometry fit.') from None
    if not all(np.isfinite(x) and x > 0 for x in (u, v, bit)):
        raise ValueError('The DVD geometry fit must have positive finite u, v and bit length.')
    warning = None if trial else coverage.range_warning(fit, list(coverage.DVD_CHECK_MM))
    if warning:
        raise ValueError('The measured geometry does not cover the photo target reliably from 26.2 to 57.0 mm; '
                         're-measure this batch with the new geo; no new burn is needed. ' + warning)
    total = target_sectors(document, args.sectors, trial)
    if not args.output:
        args.output = 'iso/check-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.iso'
    check_work(args)
    job_io.check_space(args.output, job_io.iso_size(total))
    design = build_design()
    meta = dict(check_disc=True, design='pcal round2', geometry_from=str(path.resolve()), experimental=True)
    extras = {'dsv_safe': getattr(args, 'dsv_safe', False)}
    if not trial and (correction := _run_correction(fit, path)):
        extras['correction'], meta['correction'] = correction
    if trial:
        from PIL import ImageDraw
        from .pcal_assist import arrow_polygon
        mask = Image.new('1', design.shape[::-1])
        ImageDraw.Draw(mask).polygon([(x / .02 + 2999.5, 2999.5 - y / .02) for x, y in arrow_polygon()], fill=1)
        design[np.asarray(mask)] = 9
        extras['correction'] = starter.correction(document)
        meta.update(starter_check=starter.target(path.resolve(), document, trial_sha), calibration_mid=document['mid'])
    print('Experimental photo check disc; textures chosen for RITEKF1 DVD-R, unverified on other batches.')
    with ui.writing(args.output, total) as log:
        spec = imagedisc.write_iso(args.output, design, u, v, bit, total,
                                  textures=TEXTURES, lead_lba=0, meta=meta, log=log, **extras)
        problems = image_output.verify_generated(args.output, imagedisc.verify_iso, design, u, v, bit, total,
                                                  textures=TEXTURES, lead_lba=0, samples=300, **extras)
        if not problems:
            from .iso_recipes import capture_picture
            capture_picture(args.output, spec, design, extras.get('correction'))
    if problems:
        raise ValueError('Check-disc verification failed: ' + '; '.join(problems[:5]))
    print(f'Verified: 300 sampled sectors match the design. Spec: {spec}')
    if trial:
        preview = np.where(design == 9, 110, np.where(design == 0, 35, 226)).astype('uint8')
        Image.fromarray(preview).resize((1200, 1200), Image.Resampling.BOX).save(Path(args.output).with_suffix('.preview.png'))
    image_completed(args)
    ui.iso_ready(args.output)
    if trial:
        print(f'用 discprobe burn 刻录并记录盘号 / Use discprobe burn to record a check-disc number: {args.output}')
    else:
        for line in guide.burn_steps(args.output):
            print(line)
    print('After burning, photograph it from the page (or photo --run '
          f'{guide.quote(str(path.parent))} --disc-id <code>).')


def command(args):
    try:
        if getattr(args, 'bd_spare', None) is not None and args.media != 'bd':
            raise ValueError('--bd-re-spare and --bd-no-spare are for --media bd.')
        if getattr(args, 'dsv_safe', False) and args.media != 'dvd':
            raise ValueError('--dsv-safe is for DVD check discs.')
        if args.media == 'cd':
            run_cd(args)
        elif args.media == 'bd':
            if args.correction:
                raise ValueError('--correction applies to the CD photo target; a Blu-ray uses its geo run\'s own.')
            run_bd(args)
        elif args.correction:
            raise ValueError('--correction applies to the CD photo target. DVD check discs use the original layout.')
        else:
            run(args)
    # OSError (disk full, no permission, ...) goes on to the CLI's job I/O handler, which names the cause.
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
