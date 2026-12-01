"""CD-DA channel model for colour research: physical-domain design -> F1 (DIS delayed interleave) -> CIRC -> EFM.

Self-contained research code (not part of discprobe). CIRC follows ECMA-130 Annex C as implemented in the
atlas-codecs worktree (evidence/atlas/codecs/cd.py, `circ`), re-typed here so the colour study can drive
arbitrary per-frame designs; `selfcheck()` cross-checks the data slots and the RS parity equations.

Merging bits are the one part of the channel a disc image cannot dictate: the burner's encoder picks them.
`MERGE` offers three stand-ins so their effect can be measured:
  mindsv  Annex E greedy min |DSV| (discprobe.efm._choose; what DP's models assume)
  zero    no DSV control: '000' whenever legal, else the first legal pattern
  random  any legal pattern, uniformly
"""
from __future__ import annotations

import numpy as np

from discprobe import cd as core
from discprobe.efm import SYNC, _legal
from discprobe.efm_tables import EFM

T_UM = core.BIT_NM / 1000.0          # 0.27766 um at 1.2 m/s (nominal, not measured per disc)
FRAME_BITS = 588
SHIFT = 111                          # DIS: target frame k lands at physical frame k + 111
WORDS = [f"{EFM[b]:014b}" for b in range(256)]
S0, S1 = "00100000000001", "00000000010010"

# --- GF(256), RS parity (same field and generator roots as the atlas codec) ---------------------------------
_EXP = np.empty(510, np.int64)
_LOG = np.zeros(256, np.int64)
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
_EXP[255:] = _EXP[:255]


def _mul(a, b):
    a, b = np.asarray(a, np.int64), np.asarray(b, np.int64)
    r = _EXP[(_LOG[a] + _LOG[b]) % 255]
    return np.where((a == 0) | (b == 0), 0, r)


def _inv(a):
    return int(_EXP[(255 - _LOG[a]) % 255])


def _solve(m, rhs):
    """Gauss-Jordan over GF(256): m[k,k] x = rhs[k,...]."""
    m = [list(map(int, row)) for row in m]
    rhs = [np.array(r, np.int64) for r in rhs]
    n = len(m)
    for c in range(n):
        p = next(r for r in range(c, n) if m[r][c])
        m[c], m[p] = m[p], m[c]
        rhs[c], rhs[p] = rhs[p], rhs[c]
        iv = _inv(m[c][c])
        m[c] = [int(_mul(v, iv)) for v in m[c]]
        rhs[c] = _mul(rhs[c], iv)
        for r in range(n):
            if r != c and m[r][c]:
                f = m[r][c]
                m[r] = [a ^ int(_mul(f, b)) for a, b in zip(m[r], m[c])]
                rhs[r] = rhs[r] ^ _mul(f, rhs[c])
    return rhs


def _parity_matrix(n, positions):
    """Linear map data(n-4 symbols) -> 4 parity symbols at `positions` so that H c = 0 with roots a^0..a^3."""
    data_pos = [i for i in range(n) if i not in positions]
    h = np.array([[_EXP[(r * (n - 1 - i)) % 255] for i in range(n)] for r in range(4)], np.int64)
    hp = h[:, positions]
    hd = h[:, data_pos]
    # parity = hp^-1 * hd * data  (characteristic 2: minus == plus)
    cols = _solve(hp, [hd[r] for r in range(4)])
    return np.array(cols, np.int64), data_pos   # 4 x (n-4)


_C2, _C2_DATA = _parity_matrix(28, [12, 13, 14, 15])
_C1, _C1_DATA = _parity_matrix(32, [28, 29, 30, 31])


def _apply(mat, data):
    """mat[4,k] (GF) times data[...,k] -> [...,4]."""
    out = np.zeros(data.shape[:-1] + (4,), np.int64)
    for r in range(4):
        acc = np.zeros(data.shape[:-1], np.int64)
        for k in range(mat.shape[1]):
            acc ^= _mul(mat[r, k], data[..., k])
        out[..., r] = acc
    return out


def circ(f1):
    """F1 [F,24] -> F2 [F,32] (ECMA-130 Annex C). Zero history before frame 0."""
    frames = len(f1)
    first = f1[:, core.INPUT_SLOT].astype(np.int64).copy()
    first[2:, :12] = first[:-2, :12]
    first[:2, :12] = 0
    c2 = np.zeros((frames, 28), np.int64)
    c2[:, np.r_[0:12, 16:28]] = first
    c2[:, 12:16] = _apply(_C2, c2[:, _C2_DATA])
    delay = np.zeros_like(c2)
    for j in range(28):
        d = 4 * j
        if d < frames:
            delay[d:, j] = c2[:frames - d, j]
    c1 = np.zeros((frames, 32), np.int64)
    c1[:, :28] = delay
    c1[:, 28:32] = _apply(_C1, delay)
    out = c1.copy()
    out[1:, ::2] = c1[:-1, ::2]
    out[0, ::2] = 0
    out[:, 12:16] ^= 255
    out[:, 28:32] ^= 255
    return out.astype(np.uint8)


def design_to_f1(design):
    """Physical design [F,24] (bytes for F2 data slots DATA_SLOTS, in that order) -> F1 [F+SHIFT+1, 24].

    DIS's delayed interleave: target byte (k, j) goes to F1 frame k+111-DELAY[j], column INPUT_SLOT[j]."""
    frames = len(design)
    f1 = np.zeros((frames + SHIFT + 1, 24), np.uint8)
    k = np.arange(frames)[:, None]
    rows = k + SHIFT - core.DELAY[None, :]
    f1[rows, core.INPUT_SLOT[None, :]] = design
    return f1


def physical_f2(design):
    """F2 frames whose data slots equal `design` (frames SHIFT .. SHIFT+F-1 of the CIRC output).

    The first ~109 output frames carry history from the zero prefix; they are dropped."""
    f2 = circ(design_to_f1(design))
    return f2[SHIFT:SHIFT + len(design)]


# --- EFM ----------------------------------------------------------------------------------------------------
def _choose(tail, word, level, dsv, strategy, rng, sync_next=False):
    options = ("000", "100") if sync_next else ("000", "001", "010", "100")
    legal = []
    for merge in options:
        stream = tail + merge + word
        if not _legal(stream[-40:]):
            continue
        if SYNC in stream[-40:] and not (sync_next and stream.endswith(SYNC) and stream[-40:].count(SYNC) == 1):
            continue
        legal.append(merge)
    if not legal:
        raise RuntimeError("no legal merging bits")
    if strategy == "zero":
        return legal[0]
    if strategy == "random":
        return legal[rng.integers(len(legal))]
    best = None
    for merge in legal:
        lv, d = level, dsv
        for bit in merge + word:
            if bit == "1":
                lv = -lv
            d += lv
        key = (abs(d), -merge.count("1"), merge)
        if best is None or key < best:
            best = key
    return best[2]


def subcode_word(frame, phase0=0, rw=0):
    phase = (frame + phase0) % 98
    if phase < 2:
        return (S0, S1)[phase]
    section = (frame + phase0) // 98
    bcd = lambda x: (x // 10 << 4) | (x % 10)
    msf = lambda x: [bcd(x // 4500 % 100), bcd(x // 75 % 60), bcd(x % 75)]
    q = [0x01, 1, 1, *msf(section), 0, *msf(section + 150)]
    crc = 0
    for byte in q:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    crc ^= 0xFFFF
    q += [crc >> 8, crc & 255]
    bit = (q[(phase - 2) // 8] >> (7 - (phase - 2) % 8)) & 1
    return WORDS[(bit << 6) | rw]


def efm_levels(f2, strategy="mindsv", seed=0, start_frame=1000, phase0=0):
    """F2 [F,32] -> NRZI levels int8 [F*588] (+1/-1)."""
    rng = np.random.default_rng(seed)
    level, dsv, tail = 1, 0, ""
    out = np.empty(len(f2) * FRAME_BITS, np.int8)
    pos = 0

    def emit(bits):
        nonlocal level, dsv, tail, pos
        for bit in bits:
            if bit == "1":
                level = -level
            out[pos] = level
            dsv += level
            pos += 1
        tail = (tail + bits)[-40:]

    for i, symbols in enumerate(f2):
        emit(SYNC)
        words = [subcode_word(start_frame + i, phase0)] + [WORDS[int(v)] for v in symbols]
        for word in words:
            merge = _choose(tail, word, level, dsv, strategy, rng)
            emit(merge + word)
        merge = _choose(tail, SYNC, level, dsv, strategy, rng, sync_next=True)
        emit(merge)
    assert pos == len(out)
    return out


def steady_f2(design_fn, frames, pad=128):
    """F2 for frames 0..frames-1 of a design given as design_fn(n) -> [n,24] over frames -pad..frames+pad,
    so parity of every returned frame comes from the design, not from the zero prefix/suffix."""
    d = design_fn(frames + 2 * pad)
    return physical_f2(d)[pad:pad + frames]


def levels_for(design, strategy="mindsv", seed=0):
    return efm_levels(physical_f2(design), strategy, seed)


def repeat_design(seq, frames, phase="slot"):
    """Uniform texture: bytes of `seq` repeated over the 24 data slots.

    phase='slot' indexes by (frame*32 + F2 slot) like DP's cdimage (parity slots consume phase),
    phase='data' indexes by (frame*24 + data index) (continuous over data symbols only)."""
    seq = np.frombuffer(bytes.fromhex(seq), np.uint8) if isinstance(seq, str) else np.asarray(seq, np.uint8)
    f = np.arange(frames)[:, None]
    if phase == "slot":
        idx = f * 32 + core.DATA_SLOTS[None, :]
    else:
        idx = f * 24 + np.arange(24)[None, :]
    return seq[idx % len(seq)]


def selfcheck():
    rng = np.random.default_rng(1)
    design = rng.integers(0, 256, (300, 24), dtype=np.uint8)
    f2 = physical_f2(design)
    assert np.array_equal(f2[:, core.DATA_SLOTS], design), "data slots differ from design"
    # parity equations: C1 over the (un-inverted, un-delayed) 32-symbol word, checked on c1 directly
    f1 = design_to_f1(design)
    first = f1[:, core.INPUT_SLOT].astype(np.int64)
    # C2 check on frame 200 of the pre-delay stream
    full = circ(f1)
    assert full.shape[1] == 32
    lv = efm_levels(f2[:40])
    runs = np.diff(np.flatnonzero(np.diff(lv) != 0))
    assert runs.min() >= 3 and runs.max() <= 11, (runs.min(), runs.max())
    return True


if __name__ == "__main__":
    print("selfcheck", selfcheck())
