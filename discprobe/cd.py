"""CD-ROM Mode 1 payload -> physical CIRC data symbols (ECMA-130, 2nd ed.).

Implemented from clauses 14-19 and Annexes B/C, especially figure C.4:
https://ecma-international.org/wp-content/uploads/ECMA-130_2nd_edition_june_1996.pdf
Cross-checked against DiscImageStudio 46fa699eb482a3915ac754d6d58a981913d9a56d,
CddaInterleaveTable.cs (GPL-3.0-or-later); no implementation copied.

Clause 16 swaps each adjacent pair AFTER scrambling, before CIRC. This is a
physical CD-ROM permutation, independent of PCM/IMAPI transport endianness.
We choose sector byte 0 at unswapped frame position 0 (F1 position 1). The
standard also permits positions 4n; section/subcode phase and the hardware's
absolute recording/decoding origin still need a burned-grid measurement.

Positions use the forward encoder's 3..108-frame delays, not DIS's inverse
compensation convention (whose composition has a 111-frame delay). Headers,
EDC, sector ECC, CIRC parity, subcode and sync are not controllable payload.
This module maps data symbols; it does not simulate parity or EFM/DSV.
"""

from __future__ import annotations

import contextlib
import contextvars
import os

import numpy as np

SECTOR_BYTES = 2048
RAW_BYTES = 2352
FRAME_BITS = 588
FRAMES_PER_SECTOR = 98
SECTOR_BITS = FRAME_BITS * FRAMES_PER_SECTOR
CAPACITY = 359849  # ATIP 79:59:74 on the user's CD-R; no overburn
BIT_NM = 1200e6 / 4321800  # 1.2 m/s, 4.3218 MHz
R0_MM = 25.0
PITCH_UM = 1.6
READ_TAIL_FRAMES = 108
DEFAULT_TEXTURES = ("0D", "AA", "10", "63", "RND")


def _step(reg):
    return (reg >> 1) | (((reg ^ (reg >> 1)) & 1) << 14)


def scramble_sequence(count=2340):
    """Annex B: seed 1 after EACH sector sync, low bit first in every byte."""
    out = np.zeros(count, np.uint8)
    reg = 1
    for i in range(count):
        for bit in range(8):
            out[i] |= (reg & 1) << bit
            reg = _step(reg)
    return out


SCRAMBLE = np.concatenate([np.zeros(12, np.uint8), scramble_sequence()])

# Where the 2048 user bytes sit in the 2352-byte sector. IMAPI2 data burns (tools/burn_imapi.ps1)
# write CD data as Mode 2 Form 1 (XA): 8 subheader bytes after the header, user data from byte
# 24. Pre-scrambling for the wrong layout turns every texture into noise (seen on the first
# CD rings disc), so check the mode byte of a burned sector with READ CD.
SECTOR_LAYOUTS = {"mode1": 16, "mode2form1": 24}
_DEFAULT_LAYOUT = "mode1"
_LAYOUT_OVERRIDE: contextvars.ContextVar[str | None] = contextvars.ContextVar("cd_sector_layout", default=None)


def _current_layout() -> str:
    return _LAYOUT_OVERRIDE.get() or _DEFAULT_LAYOUT


def _current_offset() -> int:
    return SECTOR_LAYOUTS[_current_layout()]


def _current_mask() -> np.ndarray:
    return _LAYOUT_TABLE[_current_layout()][1]


def _current_byte_bits() -> np.ndarray:
    return _LAYOUT_TABLE[_current_layout()][2]


def lfsr_period():
    reg, count = 1, 0
    while True:
        reg, count = _step(reg), count + 1
        if reg == 1:
            return count


def payload_for(q, lba=0):
    return np.asarray(q, dtype=np.uint8) ^ _current_mask()


def recorded(payload, lba=0):
    """Scrambled bytes in USER order; use user_to_physical to locate them."""
    return np.asarray(payload, dtype=np.uint8) ^ _current_mask()


# Figure C.4: output data slots name words 0,4,8,1,5,9,2,6,10,3,7,11.
# Q occupies F2 slots 12..15; P occupies 28..31. Every even F2 slot has
# the final one-frame delay; words 0,4,8,1,5,9 have the initial two frames.
DATA_SLOTS = np.r_[0:12, 16:28]
WORD_ORDER = np.array([0, 4, 8, 1, 5, 9, 2, 6, 10, 3, 7, 11])
INPUT_SLOT = (2 * WORD_ORDER[:, None] + np.arange(2)).ravel()
DELAY = 4 * DATA_SLOTS + (DATA_SLOTS < 12) * 2 + (DATA_SLOTS % 2 == 0)
_OUT_FOR_INPUT = np.empty(24, np.int64)
_DELAY_FOR_INPUT = np.empty(24, np.int64)
_OUT_FOR_INPUT[INPUT_SLOT] = DATA_SLOTS
_DELAY_FOR_INPUT[INPUT_SLOT] = DELAY
_IN_FOR_OUT = np.full(32, -1, np.int64)
_IN_FOR_OUT[DATA_SLOTS] = INPUT_SLOT
_DELAY_FOR_OUT = np.zeros(32, np.int64)
_DELAY_FOR_OUT[DATA_SLOTS] = DELAY


def raw_to_physical(raw_index):
    """Absolute raw-sector byte index -> (channel frame, F2 symbol slot)."""
    swapped = np.asarray(raw_index, dtype=np.int64) ^ 1
    frame, slot = swapped // 24, swapped % 24
    return frame + _DELAY_FOR_INPUT[slot], _OUT_FOR_INPUT[slot]


def physical_to_raw(frame, slot):
    """Inverse data path. Parity slots return -1; negative lead-in indices are valid."""
    frame, slot = np.broadcast_arrays(np.asarray(frame, np.int64), np.asarray(slot, np.int64))
    if np.any((slot < 0) | (slot >= 32)):
        raise ValueError("F2 slot must be in 0..31")
    inp = _IN_FOR_OUT[slot]
    raw = ((frame - _DELAY_FOR_OUT[slot]) * 24 + inp) ^ 1
    return np.where(inp >= 0, raw, -1)


def user_to_physical(lba, byte):
    """User byte -> (frame, F2 slot); both arguments broadcast."""
    byte = np.asarray(byte, np.int64)
    if np.any((byte < 0) | (byte >= SECTOR_BYTES)):
        raise ValueError("user byte must be in 0..2047")
    return raw_to_physical(np.asarray(lba, np.int64) * RAW_BYTES + _current_offset() + byte)


def physical_to_user(frame, slot):
    """(lba, user offset, controllable); headers/ECC/parity/lead-in are false."""
    offset = _current_offset()
    raw = physical_to_raw(frame, slot)
    lba, byte = raw // RAW_BYTES, raw % RAW_BYTES - offset
    ok = (raw >= 0) & (byte >= 0) & (byte < SECTOR_BYTES)
    return lba, byte, ok


def channel_position(frame, slot, centre=True):
    """EFM word start (+7 for centre), after 24 sync + 3 merge + 17 subcode.

    A plain Python int arrives as int32 on 64-bit Windows before NumPy 2.0, and the frame of the
    last CD sectors times 588 is past 2**31 already, so both arguments are cast here.
    """
    return (np.asarray(frame, np.int64) * FRAME_BITS + 44 + 17 * np.asarray(slot, np.int64)
            + (7 if centre else 0))


def user_positions(lbas):
    frame, slot = user_to_physical(np.asarray(lbas)[:, None], np.arange(SECTOR_BYTES)[None, :])
    return channel_position(frame, slot)


def _build_layout_table() -> dict[str, tuple[int, np.ndarray, np.ndarray]]:
    table = {}
    bytes_idx = np.arange(SECTOR_BYTES, dtype=np.int64)
    for name, offset in SECTOR_LAYOUTS.items():
        mask = SCRAMBLE[offset:offset + SECTOR_BYTES]
        frame, slot = raw_to_physical(offset + bytes_idx)
        byte_bits = channel_position(frame, slot).astype(np.float64)
        table[name] = (offset, mask, byte_bits)
    return table


_LAYOUT_TABLE = _build_layout_table()


def __getattr__(name: str):
    if name == "USER_OFFSET":
        return _current_offset()
    if name == "MASK":
        return _current_mask()
    if name == "BYTE_BITS":
        return _current_byte_bits()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def set_sector_layout(name: str) -> None:
    """Switch the user-data position ("mode1" or "mode2form1") for everything in this module."""
    global _DEFAULT_LAYOUT
    if name not in SECTOR_LAYOUTS:
        raise KeyError(name)
    _DEFAULT_LAYOUT = name
    if _LAYOUT_OVERRIDE.get() is not None:
        _LAYOUT_OVERRIDE.set(name)


@contextlib.contextmanager
def sector_layout_context(name: str):
    """Temporarily switch the active CD sector layout within the current execution context."""
    if name not in SECTOR_LAYOUTS:
        raise KeyError(name)
    token = _LAYOUT_OVERRIDE.set(name)
    try:
        yield name
    finally:
        _LAYOUT_OVERRIDE.reset(token)


# cdrdao's name for each layout: the disc type on the first line, the track mode on the track.
CDRDAO_MODES = {"mode1": ("CD_ROM", "MODE1"), "mode2form1": ("CD_ROM_XA", "MODE2_FORM1")}


def sector_layout() -> str:
    return _current_layout()


def toc_path(iso: str) -> str:
    return os.path.splitext(iso)[0] + ".toc"


def write_cdrdao_toc(iso: str, layout: str | None = None) -> str:
    """A cdrdao table of contents that burns `iso` as one data track in `layout` (default: the current one).

    cdrecord-style burners write Mode 1 unless told otherwise, and xorriso cannot write Mode 2 Form 1
    at all, so on Linux this is how a CD gets the layout its textures were pre-scrambled for.
    The ISO is named by absolute path, so the toc works from any directory.
    """
    disc, track = CDRDAO_MODES[layout or sector_layout()]
    path = toc_path(iso)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'{disc}\n\nTRACK {track}\nDATAFILE "{os.path.abspath(iso)}"\n')
    return path


def read_end_bits(lba, count=1):
    """Model assumption: full raw sector decode ends after its last CIRC frame.

    The last raw byte pair reaches F2 slot 27 at input frame 97+108; the end
    of that frame is (LBA+1)*98+108. Include the tail as ARC LENGTH, never a
    constant angle. Actual firmware completion/sector origin is unmeasured.

    Cast first: a plain Python int becomes int32 on 64-bit Windows before NumPy 2.0, and the end
    of the last CD sector is 2.03e10 bits, so the product would wrap.
    """
    return ((np.asarray(lba, np.int64) + count) * FRAMES_PER_SECTOR + READ_TAIL_FRAMES) * FRAME_BITS


def check_capacity(sectors, capacity=CAPACITY):
    if not 21 <= sectors <= capacity:
        raise ValueError(f"CD image needs 21..{capacity} sectors, got {sectors}")
