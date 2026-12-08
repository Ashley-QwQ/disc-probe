"""Shared, device-free assessment of geometry at the radii actually used."""
import math

RADIUS_TOL_MM = .002
SKIP_EDGE_TOL_MM = .05  # require a measured point close to each side of an exclusion
DVD_PRESET_MM = (25.8, 54.4)
BD_PRESET_MM = (24.0, 58.0)  # a Blu-ray preset is one pitch over the whole spiral, sector 0 to the outer edge
IMAGE_OUTER_MM = 56.0
IMAGE_INNER_MM = {'dvd': 24.5, 'cd': 26.0}
IMAGE_HALF_CELL_MM = .01  # drawing_span includes the edges of the default 20 um cells
DVD_CHECK_MM = (26.2, 57.0)  # the photo target of the DVD check disc (checkdisc.py, starter.py)


def default_range(media, measured_span=None, readable_end_mm=None):
    """Envelope used by the default picture and preset (the CD preset fits its measured span).

    It stops at readable_end_mm, the outermost radius the measurement could read on its disc, when that is
    nearer: a Mini CD ends at about 39 mm and has nothing to measure out at 56 mm (issue #50). A picture
    asked for beyond it is still caught by range_warning against the radii the picture uses.
    """
    if media not in IMAGE_INNER_MM:
        return None
    preset = measured_span if media == 'cd' and measured_span else DVD_PRESET_MM if media == 'dvd' else None
    inner, outer = IMAGE_INNER_MM[media] - IMAGE_HALF_CELL_MM, IMAGE_OUTER_MM + IMAGE_HALF_CELL_MM
    return _within(((min(inner, preset[0]), max(outer, preset[1])) if preset else (inner, outer)), readable_end_mm)


def wanted_range(media, measured_span=None, readable_end_mm=None):
    """What a measurement reaches for: the default range and, on DVD, the check disc's outer edge too.

    The ladder's outermost rung sits at a fixed share of the sectors, which lands from about 56.99 to 57.3 mm
    on full discs; one 5 um short of 57.0 could not make a check disc. Only reached for: a drive that cannot
    read that far still completes against default_range.
    """
    required = default_range(media, measured_span)
    if required and media == 'dvd':
        required = (required[0], max(required[1], DVD_CHECK_MM[1]))
    return _within(required, readable_end_mm)


def _within(required, readable_end_mm):
    if (required and isinstance(readable_end_mm, (int, float)) and math.isfinite(readable_end_mm)
            and required[0] < readable_end_mm < required[1]):
        return (required[0], float(readable_end_mm))
    return required


def readable_end(fit):
    """The outermost radius a measurement could read on its disc, when it recorded one."""
    return (fit.get('coverage') or {}).get('readable_end_mm')


def calibration_gaps(fit, media):
    required = default_range(media, fit.get('measured_span_mm'), readable_end(fit))
    return uncovered_gaps(fit, assess_range(fit, required)) if required else []


def bracketed_intervals(fit):
    """Holes no reading can go into: bands the user skipped and disc identity slots (geo._identity_gaps)."""
    coverage = fit.get('coverage') or {}
    return [*(coverage.get('skipped_intervals_mm') or []), *(coverage.get('identity_intervals_mm') or [])]


def uncovered_gaps(fit, assessment):
    """Keep all gaps except skipped bands and identity slots bracketed by nearby readings."""
    missing = assessment['extrapolated_mm']
    if not bracketed_intervals(fit):
        return missing
    intervals = drawable_intervals(fit, assessment['measured_intervals_mm'] or [])
    return [[lo, hi] for lo, hi in missing if not any(a <= lo + RADIUS_TOL_MM and hi <= b + RADIUS_TOL_MM
                                                     for a, b in intervals)]


def drawable_intervals(fit, measured):
    """Join measured intervals across skips and identity slots only when both boundaries were sampled."""
    skipped = bracketed_intervals(fit)
    intervals = []
    for lo, hi in measured:
        if intervals and any(abs(intervals[-1][1] - a) <= SKIP_EDGE_TOL_MM and abs(lo - b) <= SKIP_EDGE_TOL_MM
                             for a, b in skipped):
            intervals[-1][1] = hi
        else:
            intervals.append([lo, hi])
    return intervals


def assess_range(fit, radius_range):
    lo, hi = map(float, radius_range)
    if not (math.isfinite(lo) and math.isfinite(hi) and 0 <= lo < hi):
        raise ValueError('radius range must be finite, positive and increasing')
    coverage = fit.get('coverage') or {}
    intervals = coverage.get('measured_intervals_mm')
    if intervals is None:
        span = fit.get('measured_span_mm')
        intervals = [span] if span else []
    # Merge intervals within the existing comparison tolerance before projecting
    # them onto the requested ring. Actual holes remain visible to every caller.
    merged = []
    valid = (pair for pair in intervals if isinstance(pair, (list, tuple)) and len(pair) == 2
             and all(isinstance(x, (int, float)) and math.isfinite(x) for x in pair) and pair[1] >= pair[0])
    for a, z in sorted(valid, key=lambda pair: pair[0]):
        if merged and a <= merged[-1][1] + RADIUS_TOL_MM:
            merged[-1][1] = max(z, merged[-1][1])
        else:
            merged.append([float(a), float(z)])
    missing = []
    cursor = lo
    intersects = False
    for a, z in merged:
        if z < cursor - RADIUS_TOL_MM or a > hi + RADIUS_TOL_MM:
            continue
        intersects = True
        if a > cursor + RADIUS_TOL_MM:
            missing.append([cursor, min(float(a), hi)])
        cursor = max(cursor, float(z))
        if cursor >= hi - RADIUS_TOL_MM:
            break
    if not intersects or cursor < hi - RADIUS_TOL_MM:
        missing.append([cursor, hi])
    sigma = None
    cov = fit.get('covariance_uv')
    if cov is not None and 'u' in fit:
        import numpy as np
        from .calscan import _dtheta

        u, v = fit['u'], fit['v']
        bit = fit['bit_nm_assumed'] * 1e-6
        ns = [max(0., math.pi * ((r / bit)**2 - u*u) / v) for r in (lo, hi)]
        g = np.subtract(_dtheta(ns[1], u, v), _dtheta(ns[0], u, v))
        sigma = math.degrees(math.sqrt(max(0., float(g @ np.asarray(cov) @ g))))
    return dict(requested_mm=[lo, hi], measured_intervals_mm=intervals,
                covered_intervals_mm=[[max(a, lo), min(z, hi)] for a, z in merged if min(z, hi) > max(a, lo)],
                extrapolated_mm=missing, covered=bool(merged) and not missing,
                conditional_angle_sigma_deg=sigma,
                largest_unsampled_gap_mm=coverage.get('largest_unsampled_gap_mm'),
                model_bias='unknown between samples; not included in covariance')


def range_warning(fit, radius_range, *, allow_dis_nominal=False):
    if fit.get('model') == 'clv':
        return None
    assessment = assess_range(fit, radius_range)
    if fit.get('media') == 'bd':
        return _bd_range_warning(assessment)
    if not assessment['measured_intervals_mm']:
        # image has already clipped its request to the writable geometry. A
        # compatible DIS conversion supplies that geometry, but no measurements.
        if allow_dis_nominal and fit.get('model') == 'dis_import' and fit.get('image_compatible') is True:
            return None
        return 'Measured radius coverage is unknown; extrapolation cannot be checked.'
    missing = uncovered_gaps(fit, assessment)
    if missing:
        return (f"EXTRAPOLATION: requested radii {assessment['requested_mm']} mm extend outside measured "
                f"intervals {assessment['measured_intervals_mm']} mm; extrapolated radii "
                f"{missing} mm. Local angle sigma does not validate this range.")
    sigma = assessment['conditional_angle_sigma_deg']
    if sigma is not None and sigma > .6 and not fit.get('correction_file'):
        return f'Requested-range angle sigma is {sigma:.2f} deg (conditional on the model); measure this range again.'
    return None


def _bd_range_warning(assessment):
    """A Blu-ray preset is one constant pitch for the whole spiral: DiscImageStudio solves it from
    the inner and outer radii and the sector count. A hole between readings is therefore not
    a separate extrapolation, as it is for a DVD angle map with a varying pitch. The line is held
    by its end points, and what it leaves uncertain is the angle sigma over the range. Nine rungs
    and a recorded area that stops short of the outer edge left every Blu-ray run with holes, so
    the DVD rule refused them all (LTVA, BH10LS30, 2026-12-05)."""
    sigma = assessment['conditional_angle_sigma_deg']
    if sigma is None:
        return 'The Blu-ray fit has no covariance, so its angle uncertainty cannot be checked.'
    if sigma > .6:
        return f'Requested-range angle sigma is {sigma:.2f} deg (conditional on the model); measure this range again.'
    return None
