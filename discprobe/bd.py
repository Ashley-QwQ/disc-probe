"""Blu-ray main-data scrambling (ISO/IEC 30190), for writing chosen recorded bytes.

The drive XORs the 2048 user bytes of every sector with a scrambling sequence before the 1-7PP
modulation. To make the recorded (scrambled-domain) byte equal Q, the host writes P = Q XOR S.

The register is the ISO/IEC 30190 one: 16 bits, feedback `bit15 ^ bit14 ^ bit12 ^ bit3` shifted in
at the low end, eight steps per byte, the low byte leaving first. The sequence starts fresh at the
first byte of every sector from `seed = (lba + 0x100000) >> 5`, so the 32 sectors of a data block
share one seed and one sequence.

DVD has a 15-bit register and sixteen preset seeds chosen by the sector number (see `dvd.py`); a
Blu-ray burner runs a different one, so a picture compensated with the DVD table comes out as flat
noise on a Blu-ray -- readable, legal, and invisible. This module is the table Blu-ray needs.

The register is linear in its initial state, so the sixteen sequences for the sixteen basis states
can be precomputed once and any sector's mask is an XOR of the ones its seed selects. That is what
makes masking a 12-million-sector image cheap instead of a per-byte loop.
"""

from __future__ import annotations

import numpy as np

SECTOR_BYTES = 2048
DATA_START_PSN = 0x100000     # a Blu-ray's physical sector 0 sits at this LBA offset
BLOCK_SECTORS = 32            # sectors that share one seed


def _sequence(state: int) -> np.ndarray:
    """The 2048 mask bytes one initial register state produces."""
    reg = state & 0xFFFF
    out = np.empty(SECTOR_BYTES, dtype=np.uint8)
    for i in range(SECTOR_BYTES):
        out[i] = reg & 0xFF
        for _ in range(8):
            lsb = ((reg >> 15) ^ (reg >> 14) ^ (reg >> 12) ^ (reg >> 3)) & 1
            reg = ((reg << 1) | lsb) & 0xFFFF
    return out


# The register always starts with bit 15 set (`0x8000 | (seed & 0x7FFF)`), and XOR is linear, so the
# sequence for any seed is the 0x8000 one XORed with the basis sequences of the seed's set bits.
# Splitting the 15 seed bits into 8 low bits (256) and 7 high bits (128, with 0x8000 baked in)
# lets any seed's 2048-byte sequence be formed with one uint64 XOR from a 768 KiB cache-resident table.
_BASIS = np.stack([_sequence(0x8000)] + [_sequence(1 << k) for k in range(15)])


def _build_split_tables() -> tuple[np.ndarray, np.ndarray]:
    lo = np.zeros((1, SECTOR_BYTES), dtype=np.uint8)
    for k in range(8):
        lo = np.concatenate((lo, lo ^ _BASIS[1 + k]), axis=0)
    hi = _BASIS[0:1].copy()
    for k in range(7):
        hi = np.concatenate((hi, hi ^ _BASIS[9 + k]), axis=0)
    return lo.view(np.uint64), hi.view(np.uint64)


_LO_U64, _HI_U64 = _build_split_tables()


def seed(lba: int, start_psn: int = DATA_START_PSN) -> int:
    """The 16-bit register seed of the sector at this LBA, as the drive computes it."""
    return (int(lba) + int(start_psn)) >> 5


def sequence(s: int) -> np.ndarray:
    """The 2048 mask bytes of one seed."""
    s15 = int(s) & 0x7FFF
    return (_LO_U64[s15 & 0xFF] ^ _HI_U64[s15 >> 8]).view(np.uint8)


def masks(lbas: np.ndarray, start_psn: int = DATA_START_PSN) -> np.ndarray:
    """The (sectors x 2048) mask of a run of consecutive LBAs."""
    start_psn = int(start_psn)
    if isinstance(lbas, memoryview):
        # A memoryview can describe buffers whose element iteration numpy cannot
        # do (for example a non-native endian format); let numpy see the buffer.
        lbas = np.asarray(lbas)
    if isinstance(lbas, np.ndarray):
        # asarray drops MaskedArray subclasses to their backing data, which is how
        # the base implementation read them (the mask was never applied).
        arr = np.asarray(lbas)
        if arr.ndim == 0:
            raise TypeError("lbas must be a 1D sequence of LBAs")
        n = arr.shape[0]
        if n == 0:
            return np.empty((0, SECTOR_BYTES), dtype=np.uint8)
        if arr.dtype == object:
            seeds15 = np.fromiter(
                (((int(x) + start_psn) >> 5) & 0x7FFF for x in arr),
                dtype=np.uint16,
                count=n,
            )
        elif np.issubdtype(arr.dtype, np.integer):
            u = arr if arr.dtype == np.uint64 else arr.astype(np.uint64, copy=False)
            seeds15 = (((u + np.uint64(start_psn)) >> np.uint64(5)) & np.uint64(0x7FFF)).astype(np.uint16)
        else:
            # Float inputs were already inexact before they reached us; match the old cast.
            u = arr.astype(np.uint64)
            seeds15 = (((u + np.uint64(start_psn)) >> np.uint64(5)) & np.uint64(0x7FFF)).astype(np.uint16)
    else:
        items = list(lbas)
        n = len(items)
        if n == 0:
            return np.empty((0, SECTOR_BYTES), dtype=np.uint8)
        # Python ints keep their low bits exactly; np.asarray would infer float64 for
        # values near 2**63 and round the seed away.
        seeds15 = np.fromiter(
            (((int(x) + start_psn) >> 5) & 0x7FFF for x in items),
            dtype=np.uint16,
            count=n,
        )

    if n <= 64:
        return (_LO_U64[seeds15 & 0xFF] ^ _HI_U64[seeds15 >> 8]).view(np.uint8)

    uniq, inv = np.unique(seeds15, return_inverse=True)
    if uniq.shape[0] * 2 < n:
        uniq_seq = _LO_U64[uniq & 0xFF] ^ _HI_U64[uniq >> 8]
        return uniq_seq[inv].view(np.uint8)
    return (_LO_U64[seeds15 & 0xFF] ^ _HI_U64[seeds15 >> 8]).view(np.uint8)


def payload_for(q: int, lbas: np.ndarray, start_psn: int = DATA_START_PSN) -> np.ndarray:
    """User bytes whose recorded main data is all Q, for a run of consecutive sectors."""
    return masks(lbas, start_psn=start_psn) ^ np.uint8(q)


def recorded(payload: np.ndarray, lba: int, start_psn: int = DATA_START_PSN) -> np.ndarray:
    """Recorded-domain bytes the drive will modulate for one sector's payload."""
    return np.asarray(payload, dtype=np.uint8) ^ sequence(seed(lba, start_psn=start_psn))

def texture_stats(value: str | int) -> dict:
    """What one recorded byte does to the channel: transitions and the digital sum it leaves.

    The drive scrambles the payload, so the *recorded* byte is the picture texture, and it is the
    recorded byte the 1-7PP modulator sees.  A byte of 0x00 or 0xFF gives seven gaps with no
    transition at all and a digital sum of -8 or +8: the modulator still emits a legal stream, but
    it is a long run for the PLL to coast through, which is what a burnt "pure black" picture runs
    into (L-EC failures, a drive that stops timing).  Mid-grey textures such as A5 and B9 keep six
    and four of the seven gaps changing and the sum within two, so the servo keeps its edges while
    the duty cycle still differs enough to be seen.
    """
    byte = int(value, 16) if isinstance(value, str) else int(value)
    if not 0 <= byte <= 0xFF:
        raise ValueError(f"BD texture byte must be in 0x00..0xFF, got {value!r}")
    bits = [(byte >> k) & 1 for k in range(7, -1, -1)]        # the byte leaves the host MSB first
    gaps = sum(1 for i in range(7) if bits[i] != bits[i + 1])
    return {"byte": f"{byte:02X}", "gaps_with_a_transition": gaps, "gaps": 7,
            "digital_sum": sum(1 if b else -1 for b in bits),
            "marks": sum(bits)}


def check_textures(dark: str, light: str, *, fewest: int = 3, widest: int = 4) -> dict:
    """Refuse a texture pair that would burn a picture the servo cannot follow."""
    out = {"dark": texture_stats(dark), "light": texture_stats(light)}
    for role, stats in out.items():
        if stats["gaps_with_a_transition"] < fewest or abs(stats["digital_sum"]) > widest:
            raise ValueError(
                f"the {role} texture {stats['byte']} leaves only "
                f"{stats['gaps_with_a_transition']} of 7 gaps with a transition and a digital sum "
                f"of {stats['digital_sum']:+d}; a picture burnt with it can read back as an "
                f"L-EC error. A5 and B9 are the pair that keeps the servo's edges: six and four "
                f"gaps change, sums 0 and +2")
        if stats["byte"] in ("00", "FF"):
            raise ValueError(f"{stats['byte']} is black or white, not a grey: pick a texture with "
                             f"transitions in it (A5 and B9 are the pair)")
    return out
