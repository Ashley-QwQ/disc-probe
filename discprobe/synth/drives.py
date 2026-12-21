"""EFM+ recording models for the independent DVD ISO verifier.

The delayed model follows the choice points in ECMA-267 section 22. The
other policies are sensitivity tests, with the same codeword and RLL rules.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from typing import NamedTuple

import numpy as np


FRAME_BYTES = 91
FRAME_BITS = 32 + 16 * FRAME_BYTES
ROW_SYNC = ((0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (1, 6), (2, 6),
            (3, 6), (4, 6), (1, 7), (2, 7), (3, 7), (4, 7))


@dataclass(frozen=True)
class Boundary:
    state: int = 1
    dsv: int = 0
    level: int = 1


@dataclass(frozen=True)
class Policy:
    name: str
    reverse_ties: bool = False
    dual_representation: bool = True
    early_sync: bool = False
    swap_sync: bool = True
    greedy: bool = False
    saturation: bool = False
    initial: Boundary = Boundary()


BASELINE = Policy("baseline")
VARIANTS = (
    replace(BASELINE, name="reverse_ties", reverse_ties=True),
    replace(BASELINE, name="no_dual_representation", dual_representation=False),
    replace(BASELINE, name="early_sync", early_sync=True),
    replace(BASELINE, name="no_sync_swap", swap_sync=False),
    replace(BASELINE, name="greedy", greedy=True),
    replace(BASELINE, name="saturate_127", saturation=True),
    replace(BASELINE, name="start_plus_40_inverted", initial=Boundary(dsv=40, level=-1)),
    replace(BASELINE, name="start_minus_40_inverted", initial=Boundary(dsv=-40, level=-1)),
)


class Word(NamedTuple):
    bits: int
    state: int
    leading: int
    trailing: int
    delta: int
    polarity: int
    clip_low: int
    clip_high: int


@lru_cache(maxsize=None)
def _word(bits: int, state: int, length: int = 16) -> Word:
    # Prefix NRZI levels for a positive incoming level. A rail-clamped sum is
    # a translation followed by clipping to the translated rail endpoints.
    level, low, high = 1, -127, 127
    levels = []
    for shift in range(length - 1, -1, -1):
        if bits & (1 << shift):
            level = -level
        levels.append(level)
        low = max(-127, low + level)
        high = min(127, high + level)
    return Word(bits, state, length - bits.bit_length(), (bits & -bits).bit_length() - 1,
                sum(levels), level, low, high)


class Path(NamedTuple):
    word: Word
    dsv: int
    level: int


def _advance(dsv: int, level: int, word: Word, saturation: bool) -> Path:
    if saturation:
        dsv = level * min(word.clip_high, max(word.clip_low, level * dsv + word.delta))
    else:
        dsv += level * word.delta
    return Path(word, dsv, level * word.polarity)


def _prefer_second(first: Path, second: Path, policy: Policy) -> bool:
    difference = abs(first.dsv) - abs(second.dsv)
    return difference > 0 or (difference == 0 and policy.reverse_ties)


def _best_next(path, word, alternate, policy):
    first = _advance(path.dsv, path.level, word, policy.saturation)
    second = _advance(path.dsv, path.level, alternate, policy.saturation)
    return second if _prefer_second(first, second, policy) else first


class Encoder:
    """Encode recording-order rows with one configurable DSV policy.

    Tables are state-major, with next states numbered 1 through 4. Sync
    pairs are indexed by previous state, sync category, then primary/secondary.
    """

    def __init__(self, main_words, main_next, sub_words, sub_next, sync_pairs):
        main = tuple(tuple(_word(int(w), int(s)) for w, s in zip(words, states, strict=True))
                     for words, states in zip(main_words, main_next, strict=True))
        sub = tuple(tuple(_word(int(w), int(s)) for w, s in zip(words, states, strict=True))
                    for words, states in zip(sub_words, sub_next, strict=True))
        self.sync = tuple(tuple(tuple(_word(int(bits), 1, 32) for bits in pair) for pair in row)
                          for row in sync_pairs)

        # Cache the legal representations for each reachable byte boundary.
        def options(state, trailing, value):
            primary = main[state - 1][value]
            if value < 88:
                return primary, sub[state - 1][value], False
            other = main[3 if state == 1 else 0][value]
            if state in (1, 4) and 2 <= trailing + other.leading <= 10:
                return primary, other, True
            return primary, None, False

        self.options = tuple(tuple(tuple(options(state, trailing, value) for value in range(256))
                                   for trailing in range(11)) for state in range(1, 5))

    def _replay(self, words, boundary, saturation):
        dsv, level = boundary.dsv, boundary.level
        for word in words:
            _, dsv, level = _advance(dsv, level, word, saturation)
        return Boundary(words[-1].state, dsv, level)

    def _frame(self, data, category, boundary, policy):
        primary, secondary = self.sync[boundary.state - 1][category]
        saturate = policy.saturation
        first = _advance(boundary.dsv, boundary.level, primary, saturate)
        second = _advance(boundary.dsv, boundary.level, secondary, saturate)
        words = [primary]
        pending_sync = True
        pending_word = False

        if policy.greedy:
            if _prefer_second(first, second, policy):
                first = second
            words[0] = first.word
            pending_sync = False

        for value in data:
            # The alternatives at an earlier byte may have different next states.
            # A choice point closes the preceding interval before opening a new one.
            word, alternate, dual = self.options[first.word.state - 1][first.word.trailing][value]
            can_branch = alternate is not None and (policy.dual_representation or not dual)
            branching = can_branch
            if pending_word:
                other_word, other_alternate, other_dual = (
                    self.options[second.word.state - 1][second.word.trailing][value])
                branching |= other_alternate is not None and (policy.dual_representation or not other_dual)

            if branching:
                if pending_sync:
                    # The reference compares at the preceding byte. The
                    # early-commit policy includes the current byte in that
                    # decision, before retaining its delayed word alternatives.
                    sync_a, sync_b = first, second
                    if policy.early_sync:
                        sync_a = _best_next(first, word, alternate, policy)
                        sync_b = _best_next(second, word, alternate, policy)
                    if _prefer_second(sync_a, sync_b, policy):
                        first = second
                        words[0] = secondary
                    pending_sync = False
                if pending_word:
                    use_second = _prefer_second(first, second, policy)
                    can_branch_second = other_alternate is not None and (policy.dual_representation or not other_dual)
                    # If only the losing stream can branch, both continue
                    # along their prescribed representation for this byte.
                    winner_can_branch = can_branch_second if use_second else can_branch
                    if winner_can_branch:
                        if use_second:
                            first = second
                            words.extend(other_suffix)
                            word, alternate, dual = other_word, other_alternate, other_dual
                        else:
                            words.extend(first_suffix)
                        pending_word = False
                    else:
                        alternate = None

            if dual and alternate is not None and policy.dual_representation and first.word.state == 4:
                word, alternate = alternate, word
            candidate = _advance(first.dsv, first.level, word, saturate)
            if alternate is not None and (policy.dual_representation or not dual):
                second = _advance(first.dsv, first.level, alternate, saturate)
                if policy.greedy:
                    first = second if _prefer_second(candidate, second, policy) else candidate
                    words.append(first.word)
                    continue
                first_suffix, other_suffix = [word], [alternate]
                pending_word = True
            elif pending_word:
                second = _advance(second.dsv, second.level, other_word, saturate)
                first_suffix.append(word)
                other_suffix.append(other_word)
            else:
                words.append(word)
                if pending_sync:
                    second = _advance(second.dsv, second.level, word, saturate)
            first = candidate

        if pending_word:
            if _prefer_second(first, second, policy):
                first = second
                words.extend(other_suffix)
            else:
                words.extend(first_suffix)
        if pending_sync and _prefer_second(first, second, policy):
            first = second
            words[0] = secondary

        result = Boundary(first.word.state, first.dsv, first.level)
        if policy.swap_sync and not -64 <= result.dsv <= 63:
            words[0] = primary if words[0] == secondary else secondary
            swapped = self._replay(words, boundary, saturate)
            if abs(swapped.dsv) < abs(result.dsv):
                result = swapped
            else:
                words[0] = primary if words[0] == secondary else secondary
        return words, result

    def encode_rows(self, rows, policy: Policy = BASELINE, boundary: Boundary | None = None,
                    first_row: int = 0):
        """Return bipolar levels per frame, frame-end counter values and the boundary."""
        boundary = policy.initial if boundary is None else boundary
        rows = np.asarray(rows, dtype=np.uint8)
        if rows.ndim != 2 or rows.shape[1] != 2 * FRAME_BYTES or not len(rows):
            raise ValueError("expected nonempty recording rows of 182 bytes each")
        packed = bytearray()
        ends = []
        initial_level = boundary.level
        for index, row in enumerate(rows):
            data = row.tobytes()
            categories = ROW_SYNC[(first_row + index) % len(ROW_SYNC)]
            for half, category in enumerate(categories):
                start = half * FRAME_BYTES
                words, boundary = self._frame(data[start:start + FRAME_BYTES], category, boundary, policy)
                packed.extend(words[0].bits.to_bytes(4, "big"))
                packed.extend(b"".join(word.bits.to_bytes(2, "big") for word in words[1:]))
                ends.append(boundary.dsv)
        transitions = np.unpackbits(np.frombuffer(packed, np.uint8))
        levels = (1 - 2 * np.bitwise_xor.accumulate(transitions).astype(np.int8)) * initial_level
        return levels.reshape(-1, FRAME_BITS), np.asarray(ends), boundary
