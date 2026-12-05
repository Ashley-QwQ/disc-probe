"""EFMPlus modulation with DSV control, one 91-byte sync frame at a time.

A port of DiscImageStudio's EfmPlusEncoder (GPL-3.0-or-later, commit 46fa699), which
implements ECMA-267: SYNC primary/secondary choice, main/substitution choice for bytes
0..87, state 1/4 alternatives for bytes 88..255, and the smaller-|DSV| stream wins
(ties go to stream 1). Levels are 1 = land, 0 = pit; DSV counts land +1, pit -1.

Used to predict what a burner records for given scrambled-domain bytes Q, in particular
how far pit/land coverage can be pushed away from 50 % before DSV control pulls it back.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .efmplus_tables import MAIN_NEXT, MAIN_WORDS, SUB_NEXT, SUB_WORDS

BYTES_PER_FRAME = 91
BITS_PER_FRAME = 1488

# [state group (1/2 -> 0, 3/4 -> 1)][primary -> 0, secondary -> 1][category SY0..SY7]
SYNC = (
    ((0x12440011, 0x04040011, 0x10040011, 0x08040011, 0x20040011, 0x22440011, 0x24840011, 0x24440011),
     (0x12040011, 0x04440011, 0x10440011, 0x08440011, 0x20440011, 0x22040011, 0x20840011, 0x24040011)),
    ((0x92040011, 0x84440011, 0x90440011, 0x82440011, 0x88440011, 0x89040011, 0x90840011, 0x88840011),
     (0x92440011, 0x84040011, 0x90040011, 0x82040011, 0x88040011, 0x81040011, 0x80440011, 0x80840011)),
)

# Sync categories of the two sync frames in each of a sector's 13 rows (ECMA-267).
ROW_SYNC = ((0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (1, 6), (2, 6), (3, 6), (4, 6),
            (1, 7), (2, 7), (3, 7), (4, 7))


@dataclass(frozen=True)
class Boundary:
    state: int = 1
    dsv: int = 0
    land: bool = True


def main(value: int, state: int) -> tuple[int, int]:
    i = value * 4 + state - 1
    return MAIN_WORDS[i], MAIN_NEXT[i]


def sub(value: int, state: int) -> tuple[int, int]:
    i = value * 4 + state - 1
    return SUB_WORDS[i], SUB_NEXT[i]


def sync_word(state: int, category: int, primary: bool) -> int:
    return SYNC[0 if state <= 2 else 1][0 if primary else 1][category]


def _build_word_tables():
    """Precompute RLL(2,10), parity, DSV deltas, and 16-bit channel transition rows for all 2048 entries."""
    words = MAIN_WORDS + SUB_WORDS
    nexts = MAIN_NEXT + SUB_NEXT
    n = len(words)
    min_z = [0] * n
    max_z = [0] * n
    trail = [0] * n
    parity = [False] * n
    dsv_true = [0] * n
    next_0 = [0] * n
    bits = np.empty((n, 16), dtype=np.uint8)
    for idx, (w, nx) in enumerate(zip(words, nexts)):
        lead = 16 - w.bit_length()
        min_z[idx] = 2 - lead
        max_z[idx] = 10 - lead
        trail[idx] = (w & -w).bit_length() - 1
        next_0[idx] = nx - 1
        dsv = 0
        land = True
        par = 0
        row = bits[idx]
        for k in range(16):
            t = (w >> (15 - k)) & 1
            row[k] = t
            if t:
                land = not land
                par ^= 1
            dsv += 1 if land else -1
        parity[idx] = bool(par)
        dsv_true[idx] = dsv

    two_min = tuple(max(min_z[v * 4], min_z[v * 4 + 3]) for v in range(256))
    two_max = tuple(min(max_z[v * 4], max_z[v * 4 + 3]) for v in range(256))

    sync_bits = np.empty((2, 2, 8, 32), dtype=np.uint8)
    sync_par = [[None, None], [None, None]]
    sync_dsv = [[None, None], [None, None]]
    for grp in range(2):
        for p_idx in range(2):
            pars = []
            dsvs = []
            for cat in range(8):
                w = SYNC[grp][p_idx][cat]
                dsv = 0
                land = True
                par = 0
                row = sync_bits[grp, p_idx, cat]
                for k in range(32):
                    t = (w >> (31 - k)) & 1
                    row[k] = t
                    if t:
                        land = not land
                        par ^= 1
                    dsv += 1 if land else -1
                pars.append(bool(par))
                dsvs.append(dsv)
            sync_par[grp][p_idx] = tuple(pars)
            sync_dsv[grp][p_idx] = tuple(dsvs)
        for cat in range(8):
            assert sync_par[grp][0][cat] != sync_par[grp][1][cat]

    return (
        tuple(min_z), tuple(max_z), tuple(trail), tuple(parity), tuple(dsv_true), tuple(next_0),
        two_min, two_max, bits, sync_bits,
        (tuple(sync_par[0]), tuple(sync_par[1])),
        (tuple(sync_dsv[0]), tuple(sync_dsv[1])),
    )


(
    _T_MIN_Z, _T_MAX_Z, _T_TRAIL, _T_PARITY, _T_DSV, _T_NEXT,
    _TWO_MIN_Z, _TWO_MAX_Z, _WORD_BITS, _SYNC_BITS, _SYNC_PAR, _SYNC_DSV,
) = _build_word_tables()


def encode_frame(data: bytes | np.ndarray, category: int, b: Boundary) -> tuple[np.ndarray, Boundary]:
    """Encode one sync frame; returns its 1488 channel levels (1 = land) and the end boundary."""
    if len(data) != BYTES_PER_FRAME:
        raise ValueError("a sync frame has 91 bytes")
    if isinstance(data, np.ndarray):
        seq = data.tolist() if np.issubdtype(data.dtype, np.integer) else [int(v) for v in data.tolist()]
    elif isinstance(data, (bytes, bytearray)):
        seq = data
    else:
        seq = [int(v) for v in data]

    t_min_z, t_max_z = _T_MIN_Z, _T_MAX_Z
    t_trail, t_par, t_dsv, t_next = _T_TRAIL, _T_PARITY, _T_DSV, _T_NEXT
    two_min, two_max = _TWO_MIN_Z, _TWO_MAX_Z

    grp = 0 if b.state <= 2 else 1
    b_land = bool(b.land)
    b_dsv = int(b.dsv)

    sd0 = _SYNC_DSV[grp][0][category]
    sd1 = _SYNC_DSV[grp][1][category]
    if not b_land:
        sd0, sd1 = -sd0, -sd1

    st1 = st2 = 0
    dsv1, dsv2 = b_dsv + sd0, b_dsv + sd1
    land1 = b_land ^ _SYNC_PAR[grp][0][category]
    land2 = b_land ^ _SYNC_PAR[grp][1][category]
    z1 = z2 = 0
    prim1, prim2 = 0, 1
    path1: list[int] = []
    path2: list[int] = []

    for value in seq:
        if value <= 87:
            if abs(dsv1) <= abs(dsv2):
                st2, dsv2, land2, z2, prim2 = st1, dsv1, land1, z1, prim1
                path2 = path1.copy()
            else:
                st1, dsv1, land1, z1, prim1 = st2, dsv2, land2, z2, prim2
                path1 = path2.copy()
            i1 = (value << 2) | st1
            i2 = 1024 | i1
        else:
            c1 = (st1 == 0 or st1 == 3) and (two_min[value] <= z1 <= two_max[value])
            c2 = (st2 == 0 or st2 == 3) and (two_min[value] <= z2 <= two_max[value])
            if c1 and abs(dsv1) <= abs(dsv2):
                st2, dsv2, land2, z2, prim2 = st1, dsv1, land1, z1, prim1
                path2 = path1.copy()
                i1 = value << 2
                i2 = i1 | 3
            elif c2 and abs(dsv2) < abs(dsv1):
                st1, dsv1, land1, z1, prim1 = st2, dsv2, land2, z2, prim2
                path1 = path2.copy()
                i1 = value << 2
                i2 = i1 | 3
            else:
                i1 = (value << 2) | st1
                i2 = (value << 2) | st2

        if not (t_min_z[i1] <= z1 <= t_max_z[i1]) or not (t_min_z[i2] <= z2 <= t_max_z[i2]):
            raise ValueError("EFMPlus word would violate RLL(2,10)")
        d1, d2 = t_dsv[i1], t_dsv[i2]
        dsv1 += d1 if land1 else -d1
        dsv2 += d2 if land2 else -d2
        land1 ^= t_par[i1]
        land2 ^= t_par[i2]
        z1, z2 = t_trail[i1], t_trail[i2]
        st1, st2 = t_next[i1], t_next[i2]
        path1.append(i1)
        path2.append(i2)

    if abs(dsv1) <= abs(dsv2):
        win_st, win_dsv, win_land, win_prim, win_path = st1, dsv1, land1, prim1, path1
    else:
        win_st, win_dsv, win_land, win_prim, win_path = st2, dsv2, land2, prim2, path2

    if not -64 <= win_dsv <= 63:
        alt_prim = 1 - win_prim
        cur_sd = sd0 if win_prim == 0 else sd1
        alt_sd = sd1 if win_prim == 0 else sd0
        # Primary and secondary sync words have opposite parity, so swapping sync flips all data DSVs.
        alt_dsv = b_dsv + alt_sd - (win_dsv - b_dsv - cur_sd)
        if abs(alt_dsv) < abs(win_dsv):
            win_prim = alt_prim
            win_dsv = alt_dsv
            win_land = not win_land

    t = np.empty(BITS_PER_FRAME, dtype=np.uint8)
    t[:32] = _SYNC_BITS[grp, win_prim, category]
    np.take(_WORD_BITS, win_path, axis=0, out=t[32:].reshape(BYTES_PER_FRAME, 16))
    np.cumsum(t, dtype=np.uint8, out=t)
    if b_land:
        t += 1
    t &= 1
    return t, Boundary(win_st + 1, win_dsv, win_land)


def encode_rows(rows: np.ndarray, b: Boundary = Boundary(), first_row: int = 0) -> tuple[np.ndarray, Boundary]:
    """Encode recording-frame rows (N x 182 bytes); row i uses ROW_SYNC[(first_row + i) % 13]."""
    arr = np.asarray(rows, dtype=np.uint8)
    if arr.ndim == 2 and arr.shape[0] > 0 and arr.shape[1] == 2 * BYTES_PER_FRAME:
        out = np.empty(arr.shape[0] * 2 * BITS_PER_FRAME, dtype=np.uint8)
        pos = 0
        for i in range(arr.shape[0]):
            row = arr[i]
            cats = ROW_SYNC[(first_row + i) % 13]
            for half in range(2):
                lv, b = encode_frame(row[91 * half:91 * (half + 1)], cats[half], b)
                out[pos:pos + BITS_PER_FRAME] = lv
                pos += BITS_PER_FRAME
        return out, b
    out_list = []
    for i, row in enumerate(arr):
        cats = ROW_SYNC[(first_row + i) % 13]
        for half in range(2):
            lv, b = encode_frame(row[91 * half:91 * (half + 1)], cats[half], b)
            out_list.append(lv)
    return np.concatenate(out_list), b
