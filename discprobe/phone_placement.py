"""Phone orientation for a lens and flash lined up toward the disc's 12 o'clock."""
import json
import math
from pathlib import Path

PLACEMENT = json.loads((Path(__file__).parent / 'web/home/design/phone-placement.json').read_text(encoding='utf-8'))
IPHONE_OFFSET = tuple(PLACEMENT['iphone17pro'])
OFFSET_FORMAT = 'Enter two numbers in mm as X,Y. Looking at the back of the upright phone, right and up are positive.'
OFFSET_RANGE = 'The flash must be 10–60 mm from the 1× lens after rounding.'
UNKNOWN_DIRECTION = 'The flash direction is unknown. The placement sheet assumes the iPhone 17 Pro turn.'


def flash_distance(offset):
    """Length of an offset measured from the lens on the upright phone's back."""
    if not (isinstance(offset, (list, tuple)) and len(offset) == 2
            and all(type(v) in (int, float) for v in offset)):
        return None
    try:
        distance = math.hypot(*offset)
    except OverflowError:
        return None
    return distance if math.isfinite(distance) else None


def rounded_flash_mm(distance):
    """Select the whole-millimetre distance used by the custom colour tables."""
    if type(distance) in (int, float) and 9.5 <= distance < 60.5:
        return math.floor(distance + .5)
    return None


def parse_offset(value):
    try:
        offset = tuple(float(component) for component in value.split(','))
    except ValueError:
        raise ValueError(OFFSET_FORMAT) from None
    distance = flash_distance(offset)
    if distance is None:
        raise ValueError(OFFSET_FORMAT)
    if rounded_flash_mm(distance) is None:
        raise ValueError(OFFSET_RANGE)
    return offset


def offset_argv(argv):
    """Let argparse consume a negative X,Y as the value of --flash-offset."""
    result = []
    for arg in argv:
        if result and result[-1] == '--flash-offset' and arg.startswith('-') and ',' in arg and not arg.startswith('--'):
            result[-1] += '=' + arg
        else:
            result.append(arg)
    return result


def phone_axes(offset):
    """Unit vectors for phone right and top in the placement sheet's x-right, y-up frame."""
    x, y = offset
    distance = math.hypot(x, y)
    # Each shared matrix maps the measured vector to a phone axis after turning the flash to 12 o'clock.
    return {axis: tuple((a * x + b * y) / distance for a, b in matrix)
            for axis, matrix in PLACEMENT['axes_from_flash'].items()}
