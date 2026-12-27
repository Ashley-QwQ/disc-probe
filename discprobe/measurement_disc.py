"""Read-only suitability checks for a full random-data measurement disc."""


def recorded_length(disc):
    return {True: disc.get('sectors'), False: disc.get('recorded_sectors')}.get(disc.get('closed'))


def short_recording(disc, expected=None):
    """Only diagnose a known nonblank disc, far below a full image.

    With no capacity evidence, restrict the fallback to at most 4096 sectors.
    A burn that stopped partway usually leaves the disc open. READ CAPACITY can then describe the whole
    medium, so an open disc is judged by its track's recorded end (recorded_sectors) alone.
    An unknown length is not evidence of an interrupted burn.
    """
    sectors = recorded_length(disc)
    capacity = expected or disc.get('capacity_sectors')
    if disc.get('blank') is not False:
        return None
    if type(sectors) is not int or sectors <= 0:
        return None
    limit = capacity * .01 if type(capacity) is int and capacity > 0 else 4096
    if sectors > limit:
        return None
    ending = ('Erase this rewritable disc and burn again.' if disc.get('rewritable') else
              'Replace it with a blank disc and burn again.')
    return (f'This disc has only the beginning recorded ({sectors} sectors, about '
            f'{sectors * 2048 / 1048576:.0f} MB). Burning probably stopped partway; '
            f'it cannot be used for measurement. {ending}')
