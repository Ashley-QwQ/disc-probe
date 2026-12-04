"""Register the grating card command without loading the numerical solver."""
from pathlib import Path


def _run(args):
    from . import gratingcard
    from .works_link import check_work, image_completed

    if args.preview_angles is not None or args.preview_out is not None:
        return gratingcard.run(args)
    check_work(args)
    gratingcard.run(args)
    image_completed(args)


def add_parser(sub):
    command = sub.add_parser('gratingcard', help='make a DVD picture that changes when the disc is tilted')
    command.add_argument('images', nargs='*', help='two or three pictures, one per target angle')
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument('--angles', nargs='+', type=float, help='target angles in degrees, in picture order')
    source.add_argument('--design', type=Path, help='saved editor work containing one DVD grating group')
    titles = command.add_mutually_exclusive_group()
    titles.add_argument('--titles', nargs='+', help='names to show at each angle (default: picture names)')
    titles.add_argument('--title', dest='titles', action='append', help='one name per angle; repeat in picture order')
    command.add_argument('--axis', choices=('x', 'y'), help='tilt axis through the disc centre (default: x)')
    command.add_argument('--geo', help='measured DVD geometry JSON or run folder (with --design, defaults to the saved workspace geometry)')
    command.add_argument('--lookup', type=Path, help='override the bundled role card response table with an NPZ file')
    command.add_argument('--index', type=Path, help='eligible texture CSV (default: angle-curves-index.csv beside lookup)')
    command.add_argument('--channel-checks', type=Path, help='channel results from the original channel gate')
    command.add_argument('--camera', nargs=3, type=float, metavar=('X', 'Y', 'Z'), help='lens position in disc mm (default: lookup)')
    command.add_argument('--flash', nargs=3, type=float, metavar=('X', 'Y', 'Z'), help='flash position in disc mm (default: lookup)')
    command.add_argument('--centre', nargs=2, type=float, metavar=('X', 'Y'),
                         help='picture centre on the data side in mm (default: 39 0)')
    command.add_argument('--width', type=float, help='picture box width in mm (default: 24)')
    command.add_argument('--r-max', type=float, default=54., help='outer image radius in mm (default: 54)')
    command.add_argument('--output', type=Path, default=Path('iso/grating-card.iso'), help='output ISO path')
    command.add_argument('--preview-angles', nargs='+', type=float,
                         help='model preview angles in degrees (with --design and --preview-out)')
    command.add_argument('--preview-out', type=Path,
                         help='save preview PNGs and JSON metrics here without writing an ISO')
    command.add_argument('--replay', type=Path, help='rebuild an archived weights NPZ or editor work JSON')
    command.add_argument('--json', action='store_true', help='print the result as JSON')
    command.set_defaults(func=_run)
    return command
