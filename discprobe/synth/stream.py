"""Burn a synthesized DVD without writing its ISO to disk: generate the sectors in order and hand them to the drive.

`synth-image --stream` makes the plan, not the image. It runs the whole generation once (every sector, nothing kept),
checks a sample of sectors against Q as `synth-image` does, and records the inputs' and the stream's SHA-256 beside
the ISO path in `X.iso.stream.json`. `burn --iso X.iso` then finds no ISO but this plan, generates the same bytes
again and feeds them to the recorder, through a bounded queue that is filled before writing starts.

The bytes are a function of the plan alone (the ISO 9660 time is part of it), so the read-back after burning
regenerates the blocks it samples, and `X.iso` made from the same inputs and time is byte-identical to the stream.

Lessons taken from DiscImageStudio's streaming burns: a 64 MiB host queue was too small for some USB slim drives
(underrun at 3x, fixed with a larger buffer), and IMAPI seeks to the end and back before reading.
"""

from __future__ import annotations

from collections import deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
from types import SimpleNamespace

import numpy as np

from .. import dvd, imagedisc, iso9660
from ..qos import keep_full_speed
from . import layout

PLAN_SUFFIX = ".stream.json"
VOLUME_ID = "DISCPROBE_SYNTH"
KIND = "dvd-synth-stream"
VERSION = 1
SECTOR = dvd.SECTOR_BYTES
DVD_1X = 675 * SECTOR                       # bytes per second at 1x
SPEED_MARGIN = 0.7                          # burn at no more than this share of the measured generation rate
MIN_QUEUE, MAX_QUEUE = 64 << 20, 256 << 20


def plan_path(iso) -> Path:
    return Path(str(Path(iso).resolve()) + PLAN_SUFFIX)


def sha256(path, block=8 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while data := stream.read(block):
            digest.update(data)
    return digest.hexdigest()


def available_memory():
    """Bytes of physical memory free for new allocations, or None when the system will not say."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                            ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                            ("page_total", ctypes.c_uint64), ("page_free", ctypes.c_uint64),
                            ("virtual_total", ctypes.c_uint64), ("virtual_free", ctypes.c_uint64),
                            ("extended", ctypes.c_uint64)]
            status = Status(length=ctypes.sizeof(Status))
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.available)
            return None
        with open("/proc/meminfo", encoding="ascii") as stream:
            for line in stream:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, AttributeError):
        pass
    return None


def queue_sizes(memory=None):
    """(capacity, prebuffer) in bytes: a quarter of free memory, kept within 64-256 MiB; prebuffer half of it."""
    memory = available_memory() if memory is None else memory
    chunk = imagedisc.CHUNK * SECTOR
    capacity = MAX_QUEUE if memory is None else max(MIN_QUEUE, min(MAX_QUEUE, memory // 4))
    capacity -= capacity % chunk
    return capacity, capacity // 2


class Generator:
    """The image's sectors, by random access or in order. Owns the open target until `close`."""

    def __init__(self, target_path, dict_path, when):
        self.stack = ExitStack()
        try:
            self.target = layout._Target(target_path, self.stack)
            self.dictionary = layout._load_dictionary(dict_path)
        except BaseException:
            self.stack.close()
            raise
        self.total = self.target.total
        self.size = self.total * SECTOR
        self.header = iso9660.sectors(self.total, VOLUME_ID, when=when)
        self.spans = list(layout._spans(self.target))
        self._starts = np.array([lba for lba, _, _ in self.spans])
        self._cached = (None, None)

    def close(self):
        self.stack.close()

    def items(self):
        """Every piece of the image in LBA order: ('header', lba) or ('span', index)."""
        pieces = [(lba, ("header", lba)) for lba in self.header] + \
                 [(lba, ("span", i)) for i, (lba, _, _) in enumerate(self.spans)]
        return [piece for _, piece in sorted(pieces)]

    def span_values(self, index):
        lba, count, designed = self.spans[index]
        return lba, count, self.target.read(lba, count) if designed else None

    def span_bytes(self, index):
        if self._cached[0] == index:
            return self._cached[1]
        q, _ = layout._chunk_bytes(self.dictionary, self.target.textures, *self.span_values(index))
        data = q.tobytes()
        self._cached = (index, data)
        return data

    def read(self, lba, count):
        """`count` sectors from `lba`, as bytes."""
        if lba < 0 or count < 0 or lba + count > self.total:
            raise ValueError("read outside the image")
        out = bytearray()
        position, end = lba, lba + count
        while position < end:
            if position in self.header:
                out += self.header[position]
                position += 1
                continue
            index = int(np.searchsorted(self._starts, position, side="right")) - 1
            start, length, _ = self.spans[index]
            if not start <= position < start + length:
                raise ValueError(f"no generator for LBA {position}")
            stop = min(end, start + length)
            if (position, stop) == (start, start + length) or self._cached[0] == index:
                data = self.span_bytes(index)
                out += data[(position - start) * SECTOR:(stop - start) * SECTOR]
            else:                               # sectors are independent: work out only the ones asked for
                designed = self.spans[index][2]
                values = self.target.read(position, stop - position) if designed else None
                q, _ = layout._chunk_bytes(self.dictionary, self.target.textures, position, stop - position, values)
                out += q.tobytes()
            position = stop
        return bytes(out)

    def ordered(self, workers=None, cancel=None):
        """Yield the whole image in order, as byte blocks; parallel workers keep a few spans in flight."""
        workers = imagedisc.workers() if workers is None else workers
        items = self.items()
        if workers <= 1:
            for kind, key in items:
                if cancel is not None and cancel.is_set():
                    return
                yield self.header[key] if kind == "header" else self.span_bytes(key)
            return
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                                 initargs=(self.dictionary, self.target.textures)) as pool:
            pending = deque()
            for kind, key in items:
                if cancel is not None and cancel.is_set():
                    break
                pending.append(self.header[key] if kind == "header" else
                               pool.submit(_worker_span, *self.span_values(key)))
                while len(pending) > 2 * workers or (pending and isinstance(pending[0], bytes)):
                    head = pending.popleft()
                    yield head if isinstance(head, bytes) else head.result()
            while pending and not (cancel is not None and cancel.is_set()):
                head = pending.popleft()
                yield head if isinstance(head, bytes) else head.result()
            for future in pending:
                if not isinstance(future, bytes):
                    future.cancel()


_WORKER = ()


def _init_worker(dictionary, textures):
    global _WORKER
    keep_full_speed()
    _WORKER = dictionary, textures


def _worker_span(lba, count, values):
    q, _ = layout._chunk_bytes(*_WORKER, lba, count, values)
    return q.tobytes()


class Reader(io.RawIOBase):
    """A seekable, read-only file view of a generated image (for the read-back after burning)."""

    def __init__(self, generator):
        super().__init__()
        self.generator, self.position = generator, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        base = (0, self.position, self.generator.size)[whence]
        if base + offset < 0:
            raise ValueError("negative seek position")
        self.position = base + offset
        return self.position

    def readinto(self, buffer):
        size = self.generator.size
        if self.position >= size:
            return 0
        stop = min(size, self.position + len(buffer))
        first, last = self.position // SECTOR, (stop + SECTOR - 1) // SECTOR
        data = self.generator.read(first, last - first)
        piece = data[self.position - first * SECTOR:stop - first * SECTOR]
        buffer[:len(piece)] = piece
        self.position += len(piece)
        return len(piece)

    def close(self):
        if not self.closed:
            self.generator.close()
        super().close()


class Feed:
    """Generate in order on a background thread into a bounded queue; the recorder side drains it."""

    def __init__(self, generator, *, capacity, prebuffer, workers=None):
        self.generator, self.capacity, self.prebuffer = generator, capacity, min(prebuffer, generator.size)
        block = imagedisc.CHUNK * SECTOR
        self.queue = queue.Queue(maxsize=max(2, capacity // block))
        self.cancel = threading.Event()
        self.ready = threading.Event()
        self.failure = None
        self.produced = self.consumed = 0
        self.empty_waits = 0                 # the recorder side found the queue empty after writing began
        self.started = self.first_block = self.ready_at = None
        self.digest = hashlib.sha256()
        self._thread = threading.Thread(target=self._produce, args=(workers,), daemon=True)

    def start(self):
        self.started = time.monotonic()
        self._thread.start()
        return self

    def _produce(self, workers):
        try:
            for block in self.generator.ordered(workers, self.cancel):
                if self.first_block is None:
                    self.first_block = time.monotonic()
                while not self.cancel.is_set():
                    try:
                        self.queue.put(block, timeout=.2)
                        break
                    except queue.Full:
                        continue
                if self.cancel.is_set():
                    return
                self.produced += len(block)
                if self.produced >= self.prebuffer and not self.ready.is_set():
                    self.ready_at = time.monotonic()
                    self.ready.set()
            if self.produced != self.generator.size:
                raise ValueError(f"generated {self.produced} bytes; the image has {self.generator.size}")
        except BaseException as exc:          # surfaced to the recorder side and to the caller
            self.failure = exc
        finally:
            self.ready.set()
            while True:                       # the end marker; never block forever on a full, abandoned queue
                try:
                    self.queue.put(None, timeout=.2)
                    break
                except queue.Full:
                    if self.cancel.is_set():
                        break

    def wait_ready(self, cancel=None):
        """Block until the prebuffer is full; return the measured generation rate in bytes per second."""
        while not self.ready.wait(.2):
            if cancel is not None and cancel.is_set():
                self.close()
                raise InterruptedError("cancelled while filling the buffer")
        if self.failure is not None:
            raise self.failure
        begin = self.first_block or self.started
        return self.produced / max(1e-6, (self.ready_at or time.monotonic()) - begin)

    def blocks(self):
        """Drain the queue in order. Raises if generation failed or stopped short."""
        while True:
            try:
                block = self.queue.get_nowait()
            except queue.Empty:
                self.empty_waits += 1
                block = self.queue.get()
            if block is None:
                if self.failure is not None:
                    raise self.failure
                if self.consumed != self.generator.size:
                    raise ValueError(f"stream stopped at {self.consumed} of {self.generator.size} bytes")
                return
            self.digest.update(block)
            self.consumed += len(block)
            yield block

    def write_to(self, sink, cancel):
        """Copy every block to a binary sink (a recorder's stdin); stop on cancel."""
        for block in self.blocks():
            if cancel.is_set():
                self.close()
                return
            sink.write(block)
        sink.flush()

    def close(self):
        self.cancel.set()
        while self._thread.is_alive():
            try:                                # let a blocked put return
                self.queue.get_nowait()
            except queue.Empty:
                pass
            self._thread.join(.1)

    def report(self):
        return dict(bytes=self.generator.size, produced=self.produced, consumed=self.consumed,
                    queue_bytes=self.capacity, prebuffer_bytes=self.prebuffer, empty_waits=self.empty_waits,
                    sha256=self.digest.hexdigest() if self.consumed == self.generator.size else None)


class GeneratedImage:
    """What the recorder needs from an ISO (stat, open('rb'), path), for an image that exists only as a plan."""

    streamed = True                       # recorders feed `feed` to the drive instead of opening `path`

    def __init__(self, iso):
        self.path = Path(iso).resolve()
        self.plan_path = plan_path(self.path)
        try:
            self.plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"串流计划无法读取 / Cannot read the stream plan {self.plan_path}: {exc}") from None
        if not isinstance(self.plan, dict) or self.plan.get("kind") != KIND or self.plan.get("version") != VERSION:
            raise ValueError(f"不是本版本的串流计划 / Not a version-{VERSION} stream plan: {self.plan_path}")
        self.total = int(self.plan["total_sectors"])
        self.size = self.total * SECTOR
        self.when = datetime.datetime.fromisoformat(self.plan["iso_time"])
        self.feed = None

    def problems(self):
        """Why this plan must not be burned (empty when it may)."""
        plan, found = self.plan, []
        if plan.get("verification", {}).get("status") != "passed":
            found.append("the plan did not pass its check")
        for key in ("target", "dictionary"):
            path = Path(plan[key + "_path"])
            try:
                if path.stat().st_size != plan[key + "_size"] or sha256(path) != plan[key + "_sha256"]:
                    found.append(f"{key} {path} changed since the plan was made")
            except OSError:
                found.append(f"{key} {path} is missing")
        return found

    def generator(self):
        return Generator(self.plan["target_path"], self.plan["dictionary_path"], self.when)

    def stat(self):
        return SimpleNamespace(st_size=self.size)

    def open(self, mode="rb"):
        if mode != "rb":
            raise ValueError("a generated image is read-only")
        return io.BufferedReader(Reader(self.generator()), buffer_size=16 * SECTOR)

    def start_feed(self, *, memory=None, workers=None):
        capacity, prebuffer = queue_sizes(memory)
        self.feed = Feed(self.generator(), capacity=capacity, prebuffer=prebuffer, workers=workers).start()
        return self.feed

    def close_feed(self):
        if self.feed is not None:
            self.feed.close()
            self.feed.generator.close()


def plan_for(iso):
    """The GeneratedImage for `iso` when only its stream plan exists; None when the ISO is there (or neither)."""
    path = Path(iso).resolve()
    if path.exists() or not plan_path(path).exists():
        return None
    return GeneratedImage(path)


def speed_limit(rate):
    """Fastest DVD multiple this generation rate keeps fed, with margin."""
    return SPEED_MARGIN * rate / DVD_1X


def write_plan(output, target_path, dict_path, geo, correction, *, progress=None):
    """Generate every sector once (kept nowhere), check samples against Q, and record the plan beside `output`."""
    output, target_path, dict_path, geo = (Path(v).resolve() for v in (output, target_path, dict_path, geo))
    correction = Path(correction).resolve() if correction else None
    if geo.is_dir():
        geo /= "summary.json"
    if output.suffix.lower() != ".iso":
        raise ValueError("--output must end in .iso")
    if output.exists():
        raise ValueError(f"{output} 已存在；串流计划只在没有 ISO 时使用 / {output} exists; "
                         "a stream plan is used only where there is no ISO. Choose another --output.")
    when = iso9660.now()
    generator = Generator(target_path, dict_path, when)
    try:
        geometry = layout._geometry(geo, correction, output, generator.target)
        samples = layout._sample_lbas(generator.target, {})
        wanted, seen = set(int(lba) for lba in samples), {}
        digest = hashlib.sha256()
        produced, started, next_report = 0, time.monotonic(), 0.0
        for block in generator.ordered():
            digest.update(block)
            first, last = produced // SECTOR, (produced + len(block)) // SECTOR
            for lba in [lba for lba in wanted if first <= lba < last]:
                seen[lba] = block[(lba - first) * SECTOR:(lba - first + 1) * SECTOR]
            produced += len(block)
            fraction = produced / generator.size
            if progress and (fraction >= next_report or fraction == 1):
                progress(fraction)
                next_report = fraction + .2
        elapsed = time.monotonic() - started
        if produced != generator.size:
            raise ValueError(f"generated {produced} bytes; the image has {generator.size}")
        # The sectors as streamed, against Q worked out one sector at a time (as synth-image checks its ISO).
        problems = []
        for lba in samples:
            recorded = np.frombuffer(seen[int(lba)], dtype=np.uint8)
            recorded = recorded ^ imagedisc._scramble_masks("dvd", np.array([lba]))[0]
            values = generator.target.read(lba, 1) if generator.target.lba0 <= lba < generator.target.end else None
            expected, _ = layout._sector_q(generator.dictionary, generator.target.textures, lba, 1, values)
            mismatch = np.flatnonzero(recorded != expected[0])
            if mismatch.size:
                problems.append(f"LBA {lba}, byte {mismatch[0]} differs from Q")
        if problems:
            raise ValueError("串流自查失败 / Stream verification failed. " + ", ".join(problems[:5]))
        if bytes(generator.read(16, 1)[:7]) != b"\x01CD001\x01":
            raise ValueError("ISO 9660 volume descriptor is missing from the stream")
        plan = {"kind": KIND, "version": VERSION, "media": "dvd", **geometry,
                "total_sectors": generator.total, "first_lba": 0, "channel_bits_per_sector": layout.SECTOR_BITS,
                "iso_time": when.isoformat(), "volume_id": VOLUME_ID, "stream_sha256": digest.hexdigest(),
                "target_path": str(target_path), "target_size": target_path.stat().st_size,
                "target_sha256": sha256(target_path), "target_lba0": generator.target.lba0,
                "target_count": generator.target.count, "target_meta": generator.target.meta,
                "textures": generator.target.textures,
                "dictionary_path": str(dict_path), "dictionary_size": dict_path.stat().st_size,
                "dictionary_sha256": sha256(dict_path), "dictionary_meta": generator.dictionary.meta,
                "iso9660_lbas": list(iso9660.SECTORS), "frame_lock": False,
                "generation_s": round(elapsed, 1), "generation_bytes_per_s": round(produced / max(elapsed, 1e-6)),
                "verification": {"status": "passed", "sectors_checked": len(samples)}}
    finally:
        generator.close()
    path = plan_path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # The layout record burning reads (photo L, first LBA) sits where an ISO's would.
    spec = dict(plan, kind="dvd-synth", stream_plan=str(path))
    for destination, document in ((output.with_suffix(".image.json"), spec), (path, plan)):
        staged = destination.with_name(destination.name + ".tmp")
        staged.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(staged, destination)
    return path
