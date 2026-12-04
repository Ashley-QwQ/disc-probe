"""Experimental, model-based DSV / ECC column conditioning (opt-in).

This is an experiment, not a validated repair. The channel model raises two
plausible causes for drive-side rejection of uniform or vertically periodic DVD
textures:
  1. EFMPlus state-2 DSV runaway caused by consecutive 0x92 bytes (6T/10T run).
  2. Reed-Solomon outer-parity (PO) column DC accumulation when the same byte
     or periodic pattern repeats vertically across a 16-sector ECC block.

The DVD model still shows high bias for some textures, and a fixed PO-offset
pattern can itself produce a high-bias block; the functions below reduce some
model metrics, not every recorded-signal risk. The Blu-ray claim is narrower:
the eight band substitutions are a deterministic byte perturbation of uniform
rows, and its effect on actual recorded symbols has not been measured.

Each function operates strictly on one 2048-byte user-data sector using only
that sector's bytes and its absolute LBA, keeping chunked, multi-worker,
appended (--start-lba), and single-sector verify_iso paths bit-for-bit
consistent without buffering whole 16/32-sector ECC clusters.
"""

from __future__ import annotations

import numpy as np

SECTOR_BYTES = 2048
DVD_ECC_COLS = 172
_PO_BUCKETS = tuple(tuple(range((s * DVD_ECC_COLS) // 16, ((s + 1) * DVD_ECC_COLS) // 16)) for s in range(16))
_COLS_IDX = np.arange(SECTOR_BYTES, dtype=np.int32)
_BD_BANDS = 8
_BD_BAND_WIDTH = 224  # 128 + 8 * 224 = 1920 <= 2048, avoiding sector edges


def guard_92_runs(buf: np.ndarray, *, stride: int = 6, guard_byte: int = 0x5F) -> np.ndarray:
    """Break runs of >=stride consecutive 0x92 bytes via optically matched 0x5F substitution."""
    arr = np.asarray(buf, dtype=np.uint8)
    was_1d = arr.ndim == 1
    out = np.array(arr[None, :] if was_1d else arr, dtype=np.uint8, copy=True)
    if out.shape[0] == 0:
        return out[0] if was_1d else out

    is92 = out == 0x92
    # Quick filter: skip rows whose maximum contiguous 0x92 span cannot reach stride.
    has_run = (is92[:, :-1] & is92[:, 1:]).any(axis=1)
    rows = np.flatnonzero(has_run)
    if len(rows):
        sub_is92 = is92[rows]
        all_92 = sub_is92.all(axis=1)
        if np.any(all_92):
            out[rows[all_92], stride - 1::stride] = guard_byte
        mixed_pos = np.flatnonzero(~all_92)
        if len(mixed_pos):
            mrows = rows[mixed_pos]
            m = sub_is92[mixed_pos]
            last_non92 = np.maximum.accumulate(np.where(~m, _COLS_IDX[None, :], -1), axis=1)
            run_pos = _COLS_IDX[None, :] - last_non92
            replace = m & (run_pos >= stride) & ((run_pos % stride) == 0)
            mview = out[mrows]
            mview[replace] = guard_byte
            out[mrows] = mview
    return out[0] if was_1d else out


def po_positions(lba: int) -> list[tuple[int, int]]:
    """Return deterministic (ecc_column, user_byte_index) pairs perturbed for ``lba``."""
    s = int(lba) & 15
    out = []
    for col in _PO_BUCKETS[s]:
        row = 1 + ((int(lba) * 7 + col * 5) % 10)
        out.append((col, row * DVD_ECC_COLS + col - 12))
    return out


def dvd_perturbed_indices(lba: int) -> set[int]:
    """Byte indices modified by PO column decorrelation for a single DVD sector."""
    return {idx for _, idx in po_positions(lba)}


def _mix_avoiding(old: np.ndarray, step: np.ndarray, forbidden: tuple[int, ...]) -> np.ndarray:
    candidate = ((old.astype(np.uint16) + step.astype(np.uint16)) & 0xFF).astype(np.uint8)
    for bad in forbidden:
        hit = candidate == bad
        if np.any(hit):
            # Pick a distinct replacement byte outside the forbidden set and != old.
            for alt in (0x75, 0x9B, 0x5A, 0xA9):
                if alt not in forbidden:
                    fix = hit & (old != alt)
                    candidate = np.where(fix, np.uint8(alt), candidate)
                    hit = hit & ~fix
            if np.any(hit):
                candidate = np.where(hit, np.uint8(0x6D), candidate)
    return candidate


def break_dvd_po_sector(buf: np.ndarray, start_lba: int) -> np.ndarray:
    """Perturb ~10-11 ECC columns per sector so vertical PO parity never accumulates DC."""
    arr = np.asarray(buf, dtype=np.uint8)
    was_1d = arr.ndim == 1
    out = np.array(arr[None, :] if was_1d else arr, dtype=np.uint8, copy=True)
    n = out.shape[0]
    if n == 0:
        return out[0] if was_1d else out

    lbas = np.arange(int(start_lba), int(start_lba) + n, dtype=np.int64)
    buckets = lbas & 15
    for s in range(16):
        rows = np.flatnonzero(buckets == s)
        if not len(rows):
            continue
        sub_lbas = lbas[rows]
        for col in _PO_BUCKETS[s]:
            r = 1 + ((sub_lbas * 7 + col * 5) % 10)
            idx = r * DVD_ECC_COLS + col - 12
            old = out[rows, idx]
            step = 1 + ((sub_lbas * 13 + col * 29) % 253)
            out[rows, idx] = _mix_avoiding(old, step, (0x92,))
    return out[0] if was_1d else out


def condition_dvd_sectors(buf: np.ndarray, start_lba: int) -> np.ndarray:
    """Apply both DVD ECC PO column decorrelation and 0x92 run guarding."""
    arr = np.asarray(buf, dtype=np.uint8)
    was_1d = arr.ndim == 1
    out = break_dvd_po_sector(arr[None, :] if was_1d else arr, start_lba)
    out = guard_92_runs(out)
    return out[0] if was_1d else out


def condition_bd_sectors(buf: np.ndarray, start_lba: int) -> np.ndarray:
    """Break uniform or vertically periodic Blu-ray sector patterns (~0.39% of bytes)."""
    arr = np.asarray(buf, dtype=np.uint8)
    was_1d = arr.ndim == 1
    out = np.array(arr[None, :] if was_1d else arr, dtype=np.uint8, copy=True)
    n = out.shape[0]
    if n == 0:
        return out[0] if was_1d else out

    lbas = np.arange(int(start_lba), int(start_lba) + n, dtype=np.int64)
    row_idx = np.arange(n, dtype=np.int64)
    for k in range(_BD_BANDS):
        idx = 128 + k * _BD_BAND_WIDTH + ((lbas * 17 + k * 31) % 200)
        old = out[row_idx, idx]
        step = 1 + ((lbas * 19 + k * 41) % 251)
        out[row_idx, idx] = _mix_avoiding(old, step, (0x00, 0xFF, 0x92))
    return out[0] if was_1d else out


def condition_sectors(buf: np.ndarray, start_lba: int, media: str) -> np.ndarray:
    """Condition on-disc textured payload sectors for ``media`` ('dvd', 'bd', ...)."""
    if media == "dvd":
        return condition_dvd_sectors(buf, start_lba)
    if media == "bd":
        return condition_bd_sectors(buf, start_lba)
    arr = np.asarray(buf, dtype=np.uint8)
    return np.array(arr, dtype=np.uint8, copy=True)
