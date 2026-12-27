"""Explicit, isolated write path. Never imported by a measuring transport.

Speed arguments are multiples of 1x; IMAPI reports sectors/second.
No failed write is retried. Platform adapters are injectable for hardware-free tests.
"""
from __future__ import annotations

from .drive_lock import child_env, locked_drive

from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from . import burn_gate, disc_identity, discid, discstamp, i18n, image_output, mmc, ui
from .scsi import DATA_NONE


class BurnError(ValueError):
    def __init__(self, message, *, gate=None):
        super().__init__(message)
        self.gate = gate


def reject(gate, *, cli_hint=False):
    if gate:
        message = f"{gate['zh']} / {gate['en']}"
        if cli_hint:
            message += " 确认仍要刻录请加 --allow-other-batch。 / Use --allow-other-batch to confirm and proceed."
        if gate['code'] == 'recorded_rw':
            message += " 用 --erase 确认擦除。 / Use --erase to confirm erasing."
        raise BurnError(message, gate=gate)


def streamed(image):
    """True for an image generated while it is written (a synth stream plan), not read from an ISO."""
    return getattr(image, "streamed", False) is True


def stream_plan(image):
    """The generated image for `image` when only its stream plan exists, else None."""
    from .synth.stream import plan_for
    try:
        return plan_for(image)
    except ValueError as exc:
        raise BurnError(str(exc)) from exc


def start_stream(source, selected, requested, speeds, cancel, record):
    """Fill the burn buffer and return the write speed it can keep fed. Nothing is written yet."""
    from .synth.stream import speed_limit
    feed = source.start_feed()
    print(f"Filling the burn buffer ({feed.prebuffer >> 20} of {feed.capacity >> 20} MiB) before writing ...", flush=True)
    try:
        rate = feed.wait_ready(cancel)
    except InterruptedError:
        source.close_feed()
        raise BurnError("Cancelled while filling the burn buffer; nothing was written.") from None
    except BaseException as exc:
        source.close_feed()
        raise BurnError(f"Generating the image failed before writing; nothing was written: {exc}") from exc
    # The whole-disc pass that made the plan is the other measurement; use the slower one (the plan may have been
    # made on a faster machine, and the first chunks can run faster than the disc's average).
    rate = min(rate, float(source.plan.get("generation_bytes_per_s") or rate))
    limit = speed_limit(rate)
    print(f"Generation runs at {rate / 1e6:.1f} MB/s, enough for {limit:.1f}x with margin.", flush=True)
    record("stream_start", generation_bytes_per_s=round(rate), speed_limit_x=round(limit, 2),
           queue_bytes=feed.capacity, prebuffer_bytes=feed.prebuffer, selected_speed_x=selected)
    if selected <= limit:
        return selected
    slower = [s for s in sorted({float(v) for v in speeds}) if s <= limit]
    if requested is None and slower:
        print(f"Writing at {slower[-1]:g}x instead of {selected:g}x so generation keeps ahead of the drive.", flush=True)
        return slower[-1]
    source.close_feed()
    raise BurnError(f"Generation ({rate / 1e6:.1f} MB/s) cannot keep {selected:g}x fed; nothing was written. "
                    + (f"Burn at {slower[-1]:g}x or slower, " if slower else "")
                    + "or make the ISO with synth-image (without --stream) and burn that.")


def finish_stream(source, record):
    """Stop a streamed image's generation and log what reached the recorder; None for an ISO."""
    if not streamed(source) or source.feed is None:
        return None
    source.close_feed()
    report = source.feed.report()
    record("stream_result", plan_sha256=source.plan["stream_sha256"], **report)
    if report["empty_waits"]:
        print(f"Note: the recorder caught up with generation {report['empty_waits']} time(s); "
              "the drive's own buffer covered the gap unless the write failed.", flush=True)
    return report


def choose_speed(requested, supported, media="dvd"):
    speeds = sorted({float(s) for s in supported if math.isfinite(float(s)) and float(s) > 0})
    if not speeds:
        raise BurnError("The inserted disc reports no supported write speeds.")
    if requested is None:
        # Prefer 8x for DVD; a tie goes to the lower speed. CD retains its old default.
        return min(speeds, key=lambda s: abs(s - 8)) if media == "dvd" else speeds[0]
    if not math.isfinite(requested) or requested <= 0:
        raise BurnError("Write speed must be a positive multiple of 1x.")
    nearest = min(speeds, key=lambda s: abs(s - requested))
    if abs(nearest - requested) > max(.03, requested * .01):
        raise BurnError(f"Unsupported write speed {requested}x; supported: {speeds}")
    return nearest


def imapi_cd_command(drive, iso, speed=8, *, root=None):
    """The tested way to burn a CD on Windows (README step 1; KNOWLEDGE, 2026-11-04): this repo's IMAPI2 script at 8x,
    which writes Mode 2 Form 1, the layout our CD images are made for. Windows' own "Burn disc image" picks 40x, and
    that failed on a GH70N with cheap CD-R. The core does not run it itself yet (WindowsDVD refuses CD): it is shown
    to the person, with absolute paths so it works from any folder."""
    from .resources import tool
    script = tool("burn_imapi.ps1")
    image = Path(iso).resolve()
    mid = burn_gate.expected_batch(image, root=root)
    batch = ["-ExpectedMid", mid] if mid and re.fullmatch(r"ATIP [0-9]{2}:[0-9]{2}:[0-9]{2}", mid, re.I) else []
    return ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Drive", drive,
            "-Iso", str(image), "-Speed", f"{speed:g}", "-ExpectedMedia", "cd", *batch, "-Burn", "-Reload"]


def cd_sector_type(supported):
    """For a future Windows RawCD adapter: prefer raw P-W, never silently use data mode."""
    for kind in (3, 2):
        if kind in supported:
            return kind
    raise BurnError("CD DAO requires raw P-W (3) or cooked R-W (2).")


def validate_media(info, media, sectors, *, append=False, expect_start=None):
    if append:
        if info.get('blank') is not False or info.get('closed') is not False:
            raise BurnError('Append requires a recorded open DVD, not a blank or closed disc.')
        if expect_start is None or info.get('next_writable') != expect_start:
            raise BurnError(f"NWA mismatch: drive {info.get('next_writable')}, expected {expect_start}.")
    else:
        reject(burn_gate.medium_problem(info, media))
    if info.get("media") != media:
        raise BurnError(f"Wrong disc kind: expected {media}.")
    reject(burn_gate.capacity_problem(sectors, info.get('free_sectors', 0)))


def parse_progress(line):
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if not isinstance(event, dict) or event.get("type") != "progress":
        return None
    try:
        values = [float(event[k]) for k in ("fraction", "elapsed_s", "eta_s")]
    except (KeyError, ValueError, TypeError):
        return None
    if not all(math.isfinite(v) and v >= 0 for v in values) or values[0] > 1:
        return None
    return dict(zip(("fraction", "elapsed_s", "eta_s"), values), stage=event.get("stage", "writing"))


class WriteEta:
    """Remaining burn time from the write rate once data is moving, over the last minute.

    The recorder's own figure counts the set-up before the first sector (power calibration, lead-in), and the
    drive often writes faster further out, so early on it read 95 minutes for a burn that ended within 19.
    None until a little has been written: 2 % of the disc and 20 seconds after the first sector.
    """
    WINDOW_S = 60.
    MIN_FRACTION = .02
    MIN_SECONDS = 20.

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.start = None
        self.samples = []

    def __call__(self, fraction):
        now = self.clock()
        if fraction >= 1:
            return 0.
        if fraction <= 0:
            return None
        if self.samples and fraction < self.samples[-1][1]:
            self.start, self.samples = None, []          # went back: a new pass, start again
        if self.start is None:
            self.start = (now, fraction)
        self.samples.append((now, fraction))
        while len(self.samples) > 2 and self.samples[1][0] <= now - self.WINDOW_S:
            self.samples.pop(0)
        t0, f0 = self.start
        if fraction >= .999 or fraction - f0 < self.MIN_FRACTION or now - t0 < self.MIN_SECONDS:
            return None                                      # closing the disc, or too little written yet
        ta, fa = self.samples[0]
        if now <= ta or fraction <= fa:
            return None                                      # stalled over the whole window
        return (1 - fraction) * (now - ta) / (fraction - fa)


def tool(name):
    path = shutil.which(name)
    if not path:
        raise BurnError(f"Required tool is missing: {name}. Install it before burning.")
    return path


class WindowsDVD:
    def __init__(self, drive, media, *, popen=subprocess.Popen, run=subprocess.run):
        if media != "dvd":
            raise BurnError("Windows CD DAO burning is not yet implemented; use cdrdao on Linux. "
                            "For the supported external Windows data-CD path, use tools/burn_imapi.ps1 "
                            "with a DP --cd-sector mode2form1 ISO; it writes Mode 2 Form 1, not DAO. "
                            "Never send a Mode 1 image through that path. For DAO use DiscImageStudio or Linux cdrdao.\n"
                            "Windows 集成刻录尚不支持 CD DAO，已在写入前拒绝。外部数据 CD 可使用 tools/burn_imapi.ps1，"
                            "且 DP 镜像必须用 --cd-sector mode2form1 生成；该路径写 Mode 2 Form 1，不是 DAO。"
                            "不要把 Mode 1 镜像交给它。DAO 请用 DiscImageStudio 或 Linux cdrdao。")
        if not re.fullmatch(r"[A-Za-z]:", drive):
            raise BurnError("Windows drive must be a letter followed by a colon.")
        self.drive, self.popen, self.run = drive, popen, run
        # Bypass for this process only: Windows blocks scripts by default, and a downloaded,
        # unpacked script carries a "from the internet" mark that RemoteSigned refuses.
        self.base = [tool("powershell.exe"), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                     str(Path(__file__).resolve().parent.parent / "tools" / "burn_imapi.ps1"),
                     "-Machine", "-Drive", drive, "-ExpectedMedia", "dvd"]

    def burn_provenance(self):
        return dict(burner=self.drive, path="IMAPI", mode=DVD_BURN_MODE)

    def inspect(self):
        result = self.run(self.base, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, env=child_env(self.drive))
        if result.returncode:
            raise BurnError("Could not inspect inserted disc.\nDetails: " + result.stdout + result.stderr)
        try:
            report = json.loads(result.stdout.strip())
            if 'current_profile' in report:
                report.update(mmc.rewritable(report['current_profile'], report.get('erasable')))
                from .eraser import inspect
                try:
                    disc = inspect(self.drive)
                    report.update({k:v for k,v in disc.items() if k.startswith('rewritable') or k=='capacity_sectors'})
                except OSError:
                    pass  # MMC erasable evidence stays null if the read is unavailable.
            return report
        except ValueError as exc:
            raise BurnError("IMAPI returned an invalid media report.") from exc

    def write(self, image, speed, cancel, progress, *, keep_open=False, append=False, expect_start=None,
              before_write=None, overwrite=False):
        with tempfile.TemporaryDirectory(prefix="discprobe-burn-") as folder:
            marker = Path(folder) / "cancel"
            session = (['-KeepOpen'] if keep_open else []) + (['-Append', '-ExpectStart', str(expect_start)] if append else [])
            # A formatted DVD+RW stays non-blank after an erase; it is rewritten in place.
            session += ['-Overwrite'] if overwrite else []
            patch_args = []
            source = image
            if isinstance(image, discid.PatchImage):
                source = image.path
                patch_file = Path(folder) / "identity.bin"
                patch_file.write_bytes(image.patch_bundle())
                patch_args = ["-IdentityPatch", str(patch_file), "-IdentityOffset", str(image.patch_offset)]
            stream_args = []
            if streamed(image):
                source = image.path
                stream_args = ["-StreamBytes", str(image.size)]
            if before_write is not None:
                before_write()
            process = self.popen(self.base + patch_args + stream_args + ["-Burn", "-Iso", str(source),
                                            "-Speed", str(speed), "-CancelFile", str(marker)] + session,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                 creationflags=0x08000000, env=child_env(self.drive),
                                 **({"stdin": subprocess.PIPE} if stream_args else {}))
            feed_errors = []
            feeder = None
            if stream_args:
                def feed():
                    try:
                        image.feed.write_to(process.stdin.buffer, cancel)
                    except (OSError, ValueError) as exc:
                        feed_errors.append(exc)
                    finally:
                        try:
                            process.stdin.close()   # end of stream; after a cancel the recorder fails at once
                        except OSError:
                            pass
                feeder = threading.Thread(target=feed, daemon=True)
                feeder.start()
            stop = threading.Event()
            def watch():
                while not stop.wait(.1):
                    if cancel.is_set():
                        marker.touch()
                        return
            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            actual = None
            diagnostics = []
            try:
                for line in process.stdout:
                    event = parse_progress(line)
                    if event:                                # hundreds of lines; the log keeps them as burn_trace
                        progress(**event)
                    else:
                        diagnostics.append(line.rstrip())
                        try:
                            item = json.loads(line)
                            if item.get("type") == "speed":
                                actual = item["actual_x"]
                                progress(stage="speed", actual_speed_x=actual)
                        except (ValueError, AttributeError, KeyError):
                            pass
                code = process.wait()
            finally:
                stop.set()
                watcher.join()
                if feeder:
                    if feeder.is_alive():
                        image.feed.close()
                    feeder.join()
            if cancel.is_set():
                raise BurnError("Burn cancelled. The cancelled disc is unusable; do not retry it.")
            if feed_errors and code:
                diagnostics.append(f"Image stream: {feed_errors[0]}")
            if code:
                detail = "\n".join(diagnostics)
                hint = (" CD DAO devices may need raw P-W subchannels (type 3)."
                        if "C0AA0301" in detail.upper() else "")
                raise BurnError("IMAPI burn failed; no retry was attempted." + hint + "\nDetails: " + detail)
            # A missing speed report does not turn a completed write into a failed one.
            return actual


class LinuxBurner:
    def __init__(self, drive, media, *, run=subprocess.run, popen=subprocess.Popen):
        if not drive.startswith("/dev/") or any(c in drive for c in "\n\r\x00"):
            raise BurnError("Linux drive must be a /dev/ device path.")
        self.drive, self.media, self.run, self.popen = drive, media, run, popen
        self.writer = tool("cdrdao" if media == "cd" else "growisofs")
        self.inspector = tool("wodim" if media == "cd" else "dvd+rw-mediainfo")

    def burn_provenance(self):
        from .cd import sector_layout
        return dict(burner=self.drive, path="cdrdao" if self.media == "cd" else "growisofs",
                    mode=sector_layout() + "; physical interleave unknown" if self.media == "cd" else DVD_BURN_MODE)

    def inspect(self):
        argv = ([self.inspector, "dev=" + self.drive, "-atip"] if self.media == "cd"
                else [self.inspector, self.drive])
        result = self.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, env={**os.environ, "LC_ALL": "C"})
        text = result.stdout + result.stderr
        if result.returncode:
            raise BurnError("Media inspection failed.\nDetails: " + text)
        if self.media == "dvd":
            kind = re.search(r"Mounted Media:.*DVD", text)
            blank = bool(re.search(r"Disc status:\s*blank\b", text, re.I))
            capacity = re.search(r"Free Blocks:\s*(\d+)", text)
            speeds = re.findall(r"Write Speed #\d+:\s*([\d.]+)x", text)
        else:
            # ATIP identifies recordable media and capacity; disk-info supplies blank state.
            disk = self.run([self.writer, "disk-info", "--device", self.drive],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                            env={**os.environ, "LC_ALL": "C"})
            caps = self.run([self.inspector, "dev=" + self.drive, "-prcap"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                            env={**os.environ, "LC_ALL": "C"})
            if disk.returncode or caps.returncode:
                raise BurnError("Could not confirm CD blank state and write speeds.\nDetails: " +
                                disk.stdout + disk.stderr + caps.stdout + caps.stderr)
            kind = re.search(r"(?:Current:\s*CD-RW?\b|ATIP info from disk)", text)
            blank = bool(re.search(r"CD-R(?:W)? empty\s*:\s*yes\b", disk.stdout + disk.stderr, re.I))
            capacity = re.search(r"ATIP start of lead out:\s*(\d+)", text)
            speeds = re.findall(r"Write speed #.*?\bCD\s+([\d.]+)x", caps.stdout + caps.stderr, re.I)
        # Leave space for CD DAO closing, as the legacy burn notes require.
        free = max(0, int(capacity[1]) - (burn_gate.LINUX_CD_CLOSING_ROOM if self.media == "cd" else 0)) if capacity else 0
        report = dict(media=self.media if kind else "unknown", blank=blank,
                    **mmc.rewritable(
                        0x0A if re.search(r'CD-RW\b', text) else
                        0x14 if re.search(r'DVD-RW\b', text) else
                        0x1A if re.search(r'DVD\+RW\b', text) else None),
                    free_sectors=free,
                    speeds_x=sorted(set(map(float, speeds))))
        # ATIP/media-tool text identifies the current profile; no supported-profile inference.
        return report

    def write(self, image, speed, cancel, progress, *, before_write=None):
        patched = isinstance(image, discid.PatchImage)
        # cdrdao requires a seekable on-disk data file. Use a private spool of
        # the patched stream; never rewrite the user's ISO or its sidecars.
        if patched and self.media == 'cd':
            if not isinstance(image, discid.PatchedImage):
                raise BurnError(str(discstamp.refusal(discstamp.DVD_ONLY)))
            with tempfile.TemporaryDirectory(prefix="discprobe-stream-") as folder:
                spool = Path(folder) / "disc.iso"
                with image.open("rb") as source, spool.open("xb") as target:
                    while data := source.read(1024 * 1024):
                        if cancel.is_set():
                            raise BurnError("Cancelled while preparing the stream; nothing was written.")
                        target.write(data)
                return self.write(spool, speed, cancel, progress, before_write=before_write)
        if self.media == "cd":
            from . import cd
            if '"' in str(image) or "\n" in str(image) or "\r" in str(image):
                raise BurnError("Image path cannot be represented safely in a cdrdao TOC.")
            toc = cd.write_cdrdao_toc(str(image))
            if not float(speed).is_integer():
                raise BurnError("cdrdao requires an integer CD speed multiplier.")
            argv = [self.writer, "write", "--device", self.drive, "--speed", str(int(speed)), toc]
        else:
            piped = patched or streamed(image)
            argv = [self.writer, "-dvd-compat", "-speed=" + str(speed), "-Z",
                    self.drive + "=" + ("/dev/fd/0" if piped else str(image))]
            if piped:
                argv.insert(1, "-use-the-force-luke=tracksize:" + str(image.stat().st_size // 2048))
        if before_write is not None:
            before_write()
        process = self.popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             **({"stdin": subprocess.PIPE} if patched or streamed(image) else {}),
                             env={**os.environ, "LC_ALL": "C"}, start_new_session=True)
        feed_errors = []
        feeder = None
        if streamed(image):
            def feed():
                try:
                    image.feed.write_to(process.stdin.buffer, cancel)
                except (OSError, ValueError) as exc:
                    feed_errors.append(exc)
                finally:
                    try:
                        process.stdin.close()
                    except OSError as exc:
                        feed_errors.append(exc)
            feeder = threading.Thread(target=feed, daemon=True)
            feeder.start()
        elif patched:
            def feed():
                try:
                    with image.open("rb") as source:
                        while data := source.read(1024 * 1024):
                            if cancel.is_set():
                                break
                            process.stdin.buffer.write(data)
                except (OSError, ValueError) as exc:
                    feed_errors.append(exc)
                finally:
                    try:
                        process.stdin.close()
                    except OSError as exc:
                        feed_errors.append(exc)
            feeder = threading.Thread(target=feed, daemon=True)
            feeder.start()
        stop = threading.Event()
        def watch():
            while not stop.wait(.1):
                if cancel.is_set():
                    process.send_signal(signal.SIGINT)
                    return
        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        started, actual, diagnostics = time.monotonic(), None, []
        try:
            for line in process.stdout:
                diagnostics.append(line.rstrip())
                match = re.search(r"([\d.]+)%.*?([\d.]+)x", line)
                cd_match = re.search(r"Wrote\s+(\d+)\s+of\s+(\d+)\s+MB", line)
                if match:
                    fraction = min(1., float(match[1]) / 100)
                    elapsed = time.monotonic() - started
                    actual = float(match[2])
                    progress(stage="speed", actual_speed_x=actual)
                    progress(fraction=fraction, elapsed_s=elapsed,
                             eta_s=elapsed * (1 - fraction) / fraction if fraction else 0, stage="writing")
                elif cd_match and int(cd_match[2]):
                    fraction = min(.999, int(cd_match[1]) / int(cd_match[2]))
                    elapsed = time.monotonic() - started
                    progress(fraction=fraction, elapsed_s=elapsed,
                             eta_s=elapsed * (1 - fraction) / fraction if fraction else 0, stage="writing")
                ui.say(line.rstrip())
            code = process.wait()
        finally:
            stop.set()
            watcher.join()
            if feeder:
                feeder.join()
        if cancel.is_set():
            raise BurnError("Burn cancelled. The cancelled disc is unusable; do not retry it.")
        if code:
            raise BurnError("Burn failed; no retry was attempted.\nDetails: " + "\n".join(diagnostics))
        if feed_errors:
            raise BurnError("Burn stream failed; no retry was attempted: " + str(feed_errors[0]))
        progress(fraction=1, elapsed_s=time.monotonic() - started, eta_s=0, stage="completed")
        return actual  # None means the utility did not report measured throughput.


def adapter(drive, media):
    if sys.platform == "win32":
        return WindowsDVD(drive, media)
    if sys.platform.startswith("linux"):
        return LinuxBurner(drive, media)
    raise BurnError("Burning on macOS/this platform is not yet implemented.")


@locked_drive("info")
def inspect_drive(drive, media):
    return adapter(drive, media).inspect()


def sample_lbas(sectors, samples=96):
    """Up to 96 distinct, evenly spaced 16-sector blocks, including both ends.

    The final block may contain fewer than 16 sectors.
    """
    blocks = max(1, (sectors + 15) // 16)
    count = min(samples, blocks)
    return [16 * (i * (blocks - 1) // max(1, count - 1)) for i in range(count)]


TRAY_SETTLE_S = 10      # a drive that pulls its tray in by itself needs no one
TRAY_WAIT_S = 600       # for the person to come back and push it in
LOADING_WAIT_S = 120
_wait_clock, _wait_sleep = time.monotonic, time.sleep
TRAY_WORDS = {
    "open": "The tray is open. Push the tray back in with the disc in it; the check goes on by itself.",
    "empty": "The drive finds no disc. Seat the disc and close the tray; the check goes on by itself.",
}


@locked_drive("verify")
def wait_for_disc(drive, cancel, *, device_factory=None, clock=None, sleep=None, record=None):
    """Wait, read-only, until the drive has its disc again after a write. None: go on and read.

    growisofs and IMAPI open the tray when they finish, and a laptop or slim drive cannot pull it back in: every
    read then fails although the disc is fine (Mistyk, 2026-12-26). 'open' or 'empty': no disc came back in time,
    or the wait was stopped. Any other answer is left to the reads themselves."""
    clock, sleep = clock or _wait_clock, sleep or _wait_sleep
    if device_factory is None:
        from .device import Device
        device_factory = Device
    started = clock()
    asked = loading = None
    def ended(how):
        if asked and record is not None:
            record("tray_wait", ended=how, waited_s=round(clock() - started, 1))
    try:
        with device_factory(drive) as dev:
            while True:
                answer = dev.execute(mmc.test_unit_ready(), 0, DATA_NONE)
                state = mmc.tray_state(answer.sense, answer.ok)
                now = clock()
                if state in ("ready", "unknown"):
                    if asked:
                        ui.event("tray", state=state)
                    ended(state)
                    return None
                if state in TRAY_WORDS:
                    loading = None
                    if state != asked and now - started >= TRAY_SETTLE_S:
                        asked = state
                        ui.event("tray", state=state)
                        print(i18n.tr(TRAY_WORDS[state]), flush=True)
                    if cancel.is_set() or now - started >= TRAY_WAIT_S:
                        ended("cancelled" if cancel.is_set() else "timeout")
                        return state
                else:                                        # loading, or the drive announcing a new disc
                    if asked and asked != "loading":
                        asked = "loading"
                        ui.event("tray", state="loading")
                    loading = now if loading is None else loading
                    if cancel.is_set() or now - loading >= LOADING_WAIT_S:
                        ended(state)
                        return None
                sleep(.5)
    except (OSError, ValueError):            # the read-back opens the drive itself and says what is wrong
        return None


def not_read_back(lbas, state, cancelled=False):
    """The read-back of a disc that never came back into the drive: nothing was tested, nothing failed."""
    return dict(status="cancelled" if cancelled else "unavailable", sampled_blocks=len(lbas), ok=0, differing=0,
                unreadable=0, failures=[], radius_model="nominal", untested=len(lbas), not_ready=state,
                error=mmc.TRAY_OPEN if state == "open" else mmc.NO_DISC)


def verification_lbas(source, sectors):
    lbas = sample_lbas(sectors)
    return sorted(set(lbas) | source.verification_lbas()) if isinstance(source, discid.PatchImage) else lbas


@locked_drive("verify")
def verify_image(drive, image, media, cancel, *, device_factory=None, start_lba=0):
    """Compare user bytes via allowlisted READ(10), without application retries."""
    from . import mmc
    from .geometry import NOMINAL
    if device_factory is None:
        from .device import Device
        device_factory = Device
    sectors = image.stat().st_size // 2048
    lbas = verification_lbas(image, sectors)
    summary = dict(status="completed", sampled_blocks=len(lbas), ok=0, differing=0,
                   unreadable=0, failures=[], radius_model="nominal", untested=0)
    def failure(lba, kind, error):
        summary[kind] += 1
        summary["failures"].append(dict(lba=lba, radius_mm=NOMINAL[media].radius(lba),
                                        kind=kind, error=error))
    try:
        with device_factory(drive) as dev, image.open("rb") as source:
            for index, lba in enumerate(lbas):
                if cancel.is_set():
                    summary.update(status="cancelled", untested=len(lbas) - index)
                    break
                count = min(16, sectors - lba)
                source.seek(lba * 2048)
                expected = source.read(count * 2048)
                try:
                    response = dev.execute(mmc.read10(start_lba + lba, count), data_len=count * 2048, timeout_s=10)
                    state = "ready" if response.ok else mmc.tray_state(response.sense, False)
                    if state in TRAY_WORDS:                  # the disc is out, not unreadable
                        summary.update(status="unavailable", error=mmc.not_ready(response.sense), not_ready=state,
                                       untested=len(lbas) - index)
                        break
                    if not response.ok:
                        raise OSError(f"status {response.status}; sense {response.sense}")
                    if len(response.data) != len(expected):
                        raise OSError(f"short read: {len(response.data)} of {len(expected)} bytes")
                except OSError as exc:
                    failure(start_lba + lba, "unreadable", str(exc))
                else:
                    if response.data == expected:
                        summary["ok"] += 1
                    else:
                        failure(start_lba + lba, "differing", "bytes differ from the ISO")
                ui.event("verify_progress", fraction=(index + 1) / len(lbas), lba=start_lba + lba)
    except OSError as exc:
        summary.update(status="unavailable", error=str(exc),
                       untested=len(lbas) - summary["ok"] - summary["differing"] - summary["unreadable"])
    return summary


def _write_preflight(drive, image, *, media, speed, recorder, cancel, keep_open,
                     append, expect_start, disc_id, disc_id_code, erase, expected_identity,
                     expected_mid, allow_other_batch, stamp_placement):
    """Plan the write and any erase using read-only evidence."""
    if media not in ("dvd", "cd"):
        raise BurnError("Only DVD and CD burning are supported.")
    if (keep_open or append or expect_start is not None) and media != 'dvd':
        raise BurnError('Session options currently support DVD only.')
    if keep_open and append:
        raise BurnError('--append closes the disc; do not combine with --keep-open.')
    if append != (expect_start is not None) or (expect_start is not None and expect_start <= 0):
        raise BurnError('--append requires a positive --expect-start, and vice versa.')
    if erase and append:
        raise BurnError('--erase cannot be combined with --append.')
    generated = stream_plan(image)
    if generated is not None:
        if media != 'dvd' or keep_open or append or erase or stamp_placement is not None or discid.requested(disc_id, disc_id_code):
            raise BurnError('串流计划只能整张刻到空白 DVD，一次封盘，不带盘内身份记录。 / A stream plan burns a blank DVD '
                            'in one closed session, without erasing or disc identity copies; make the ISO for those.')
        problems = generated.problems()
        if problems:
            raise BurnError('串流计划不能用 / The stream plan cannot be burned: ' + '; '.join(problems)
                            + '. Run synth-image --stream again.')
        size = generated.size
    else:
        try:
            stat = image_output.finished_stat(image)
            image_output.require_checked(image, stat)
            with image.open('rb') as stream:
                stream.read(1)
        except (OSError, ValueError) as exc:
            raise BurnError(str(exc)) from exc
        size = stat.st_size
    try:
        spec = json.loads(image.with_suffix('.image.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        spec = {}
    if not isinstance(spec, dict):
        raise BurnError('镜像布局记录无效。 / Invalid image layout record.')
    if spec.get('state') == 'pending' and not keep_open:
        raise BurnError('Label pending: burn --keep-open, then geo and label.')
    if spec and spec.get('first_lba', 0) != (expect_start or 0):
        raise BurnError('Image first_lba does not match --expect-start.')
    stamp = None
    if stamp_placement is not None:
        stamp = discstamp.build(image, stamp_placement, media=media)
    enabled = discid.requested(disc_id, disc_id_code)
    identity = None
    if append and enabled:
        raise BurnError('Identity copies stay in the first session; omit --disc-id when appending the label.')
    if enabled:
        try:
            identity = discid.preflight(image)['record']
            if not identity:
                raise ValueError("Burn identity requires an ISO generated with --disc-id")
        except ValueError as exc:
            raise BurnError(str(exc)) from exc
    elif not append and size >= 25 * 2048 and generated is None:
        try:
            identity = discid.read_image(image)
        except ValueError:
            pass  # no opt-in: send even an unrecognised old ISO exactly as supplied
    if expected_identity is None and (recorder is None or isinstance(recorder, (WindowsDVD, LinuxBurner))):
        expected_identity = disc_identity.expected_for_write(drive, erasing=erase)
    if expected_identity is not None:
        disc_identity.require_identity(expected_identity, erasing=erase)
        reject(burn_gate.medium_problem(expected_identity, media, erase=erase, append=append))
    recorder = recorder or adapter(drive, media)
    if (keep_open or append) and isinstance(recorder, LinuxBurner):
        raise BurnError('Session options currently require the Windows DVD IMAPI path.')
    info = recorder.inspect()
    erase_recorder = None
    if info.get('blank') is not True and not append and erase:
        from . import eraser
        erase_recorder = recorder if hasattr(recorder, 'erase') else eraser.adapter(drive)
        target = erase_recorder.inspect()
        if target.get('media') != media or info.get('media') != media:
            reject(burn_gate.medium_problem(target, media, erase=True) or burn_gate.medium_problem(info, media, erase=True))
            raise BurnError(f'Wrong disc kind: expected {media}.')
        if not target.get('rewritable'):
            raise BurnError('This disc is not rewritable; erasing is refused.')
        capacity = target.get('capacity_sectors') or info.get('capacity_sectors')
        if isinstance(recorder, LinuxBurner) and media == 'cd' and capacity:
            capacity -= burn_gate.LINUX_CD_CLOSING_ROOM  # same closing reserve as LinuxBurner.inspect
        reject(burn_gate.capacity_problem(size // 2048, capacity))
    else:
        validate_media(info, media, size // 2048, append=append, expect_start=expect_start)
    if not allow_other_batch:
        actual_mid = (expected_identity or {}).get('mid') or info.get('mid')
        reject(burn_gate.batch_problem(actual_mid, expected_mid or burn_gate.expected_batch(image)), cli_hint=True)
    selected = choose_speed(speed, info["speeds_x"], media)
    if isinstance(recorder, LinuxBurner) and media == 'cd':
        if any(char in str(image) for char in '"\n\r'):
            raise BurnError('镜像路径不能写入 cdrdao TOC。 / Image path cannot be represented safely in a cdrdao TOC.')
        if not float(selected).is_integer():
            raise BurnError('cdrdao 要求整数 CD 刻录倍速。 / cdrdao requires an integer CD speed multiplier.')
    if cancel.is_set():
        raise BurnError("Cancelled before writing; nothing was written.")
    source = generated or image
    if enabled:
        try:
            if isinstance(recorder, (WindowsDVD, LinuxBurner)):
                from .device import Device
                from .info import quick
                try:
                    with Device(drive) as dev:
                        fields = discid.media_fields(quick(dev))
                    info.update({k: v for k, v in fields.items() if v is not None})
                except OSError:
                    pass  # unsupported/unreadable MID stays null, never guessed
            source = discid.patch_burn(image, info, speed=speed, selected=selected, media=media, code=disc_id_code)
            identity = source.record
        except ValueError as exc:
            raise BurnError(str(exc)) from exc
        discid.notice()

    log_path, record = _burn_log(drive, image, media)
    if erase_recorder is not None:
        record('burn_preflight', sectors=size // 2048, selected_speed_x=selected)
    else:
        with log_path.open('a', encoding='utf-8'):
            pass
    # Compare against the authorization after the log check, with both locks held.
    if expected_identity is not None:
        disc_identity.check_identity(drive, expected_identity)
    if cancel.is_set():
        raise BurnError("Cancelled before writing; nothing was written.")
    evidence = spec.get('photo_l')
    if isinstance(evidence, dict) and evidence.get('origin') == 'starter-preset':
        from .starter import check_picture_burn
        check_picture_burn(evidence, drive, expected_identity, recorder, media=media, append=append, keep_open=keep_open)
    stamp_meta = None
    if stamp is not None:
        source = stamp.image(image, source)
        stamp_meta = stamp.metadata()
        output = discstamp.preview(image, stamp_placement)
        discstamp.announce(stamp, output, stamp_meta)
    return (size, recorder, erase_recorder, info, selected, source, identity, log_path, record,
            expected_identity, spec.get('starter_check'), stamp_meta)


@locked_drive("burn")
def burn(drive, iso, *, media="dvd", speed=None, yes_write=False, recorder=None, cancel=None,
         no_verify=False, verifier=None, keep_open=False, append=False, expect_start=None,
         disc_id=False, disc_id_code=None, state_checker=None, erase=False, expected_identity=None,
         expected_mid=None, allow_other_batch=False, disc_number=None, stamp_number=False,
         stamp_clock=discstamp.CLOCK, stamp_radius_mm=discstamp.RADIUS_MM, stamp_height_mm=discstamp.HEIGHT_MM):
    if yes_write is not True:
        raise BurnError("Writing requires explicit --yes-write confirmation.")
    from .photo_burns import disc_number_arg
    try:
        stamp_placement = None
        if stamp_number:
            if media != 'dvd':
                raise discstamp.refusal(discstamp.DVD_ONLY)
            if disc_number is None:
                raise discstamp.refusal(discstamp.NEED_NUMBER)
            stamp_placement = discstamp.Placement(disc_number, stamp_clock, stamp_radius_mm, stamp_height_mm)
        else:
            disc_number = disc_number_arg(disc_number)
        with image_output.exclusive(iso) as image:
            return _burn_locked(drive, image, media=media, speed=speed, recorder=recorder,
                cancel=cancel or threading.Event(), no_verify=no_verify, verifier=verifier, keep_open=keep_open,
                append=append, expect_start=expect_start, disc_id=disc_id, disc_id_code=disc_id_code,
                state_checker=state_checker, erase=erase, expected_identity=expected_identity,
                expected_mid=expected_mid, allow_other_batch=allow_other_batch, disc_number=disc_number,
                stamp_placement=stamp_placement)
    except ValueError as exc:
        if isinstance(exc, (BurnError, disc_identity.DiscChanged)):
            raise
        raise BurnError(str(exc)) from exc


def _verification_lines(verification):
    print(f"Read-back sample: {verification['ok']} blocks ok / {verification['differing']} differing / "
          f"{verification['unreadable']} unreadable; {verification['untested']} untested "
          f"({verification['status']}). This is a sample, not a full-disc check.", flush=True)
    if verification.get("error"):
        print(f"Read-back could not finish: {verification['error']}", flush=True)
    for failure in verification["failures"]:
        print(f"  LBA {failure['lba']} (~{failure['radius_mm']:.2f} mm, nominal): "
              f"{failure['kind']}: {failure['error']}", flush=True)


def reread(drive, iso, media="dvd", *, cancel=None, verifier=None):
    """Read the same sample again from a disc whose write went through but whose read-back did not check out.

    Read-only. When every block reads back now, the burn is recorded as completed, with the provenance the
    write saved, so the measurement and the photo step can use it. Otherwise the burn stays failed."""
    try:
        with image_output.exclusive(iso) as image:
            if not image.is_file() and stream_plan(image) is None:
                from . import i18n
                from .iso_recipes import MISSING_BODY
                raise BurnError(i18n.tr(MISSING_BODY))
            return _reread_locked(drive, image, media, cancel=cancel, verifier=verifier)
    except ValueError as exc:
        if isinstance(exc, BurnError):
            raise
        raise BurnError(str(exc)) from exc


def _reread_locked(drive, image, media, *, cancel, verifier):
    log = Path(str(image) + ".burn.jsonl")
    rows = []
    try:
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    except OSError:
        pass
    results = [i for i, row in enumerate(rows) if row.get("type") == "burn_result"]
    last = rows[results[-1]] if results else None
    if (last is None or last.get("result") != "failed" or last.get("rereadable") is not True
            or not isinstance(last.get("pending_provenance"), dict)):
        raise BurnError("Nothing to read again: the last burn of this image either finished its check already, "
                        "or its write did not go through (then burn another disc).")
    since = results[-2] + 1 if len(results) > 1 else 0
    identity = last.get('identity')
    if not isinstance(identity, dict):
        identity = next((row['identity'] for row in reversed(rows[since:results[-1]])
                         if row.get('type') == 'disc_identity' and isinstance(row.get('identity'), dict)), None)
    source = discid.PatchedImage(image, identity) if identity else (stream_plan(image) or image)
    if 'stamp' in last:
        saved = last['stamp']
        try:
            placement = discstamp.Placement(saved['number'], saved['clock'], saved['radius_mm'], saved['height_mm'])
            stamp = discstamp.build(image, placement, media=media)
            if stamp.metadata()['sha256'] != saved['sha256']:
                raise discstamp.refusal('The disc-number patch differs from the one saved at burn time.')
            source = stamp.image(image, source)
        except (OSError, ValueError) as exc:
            raise BurnError(str(exc)) from exc
    print("Reading the same sample from this disc again; drive retries may take time...", flush=True)
    ui.event("verify_progress", fraction=0, lba=None)
    start = dict(start_lba=last.get("first_lba") or 0) if last.get("append") else {}
    cancel = cancel or threading.Event()
    _, record = _burn_log(drive, image, media)
    try:
        away = None if verifier else wait_for_disc(drive, cancel, record=record)
        verification = (not_read_back(verification_lbas(source, source.stat().st_size // 2048), away, cancel.is_set())
                        if away else (verifier or verify_image)(drive, source, media, cancel, **start))
    except OSError as exc:
        raise BurnError(f"Could not read the disc: {exc}") from exc
    _verification_lines(verification)
    kept = {key: last[key] for key in ("requested_speed_x", "selected_speed_x", "actual_speed_x", "elapsed_s",
                                       "keep_open", "append", "first_lba", "disc_state", "stamp") if key in last}
    if identity:
        kept['identity'] = identity
    if (verification["status"] == "completed" and not verification["differing"]
            and not verification["unreadable"] and not verification.get("untested")):
        record("burn_result", provenance=last["pending_provenance"], result="completed", reread_of=last.get("time"),
               verification=verification, verified=True, log_path=str(log), **kept)
        print("Read again: every sampled block reads back now, so this burn checks out.", flush=True)
        return verification
    reason = ("Read-back failed again: "
              f"{verification.get('differing', 0)} differing / {verification.get('unreadable', 0)} unreadable / "
              f"{verification.get('untested', 0)} untested blocks ({verification['status']}). "
              + (verification["error"] if verification.get("not_ready") else
                 "Burn another disc, at a different speed if you can."))
    record("burn_result", result="failed", reason=reason, reread_of=last.get("time"), verification=verification,
           verified=False, rereadable=True, pending_provenance=last["pending_provenance"], log_path=str(log), **kept)
    raise BurnError(reason, gate=burn_gate.write_problem(reason, read_back=True))


def run_reread(args):
    cancel = threading.Event()
    previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
    try:
        reread(args.drive, args.iso, args.media, cancel=cancel)
    except BurnError as exc:
        gate = getattr(exc, "gate", None)
        ui.event("error", message=str(exc), **({"burn_gate": gate} if gate else {}))
        raise SystemExit(str(exc)) from None
    finally:
        signal.signal(signal.SIGINT, previous)


DVD_BURN_MODE = "2048-byte data sectors; physical interleave unknown"


def _recorder_provenance(recorder):
    from .photo_burns import BURN_FIELDS, known_field
    try:
        details = recorder.burn_provenance()
    except Exception:
        details = None  # An optional recorder report must not interrupt a write.
    return {key: known_field(details.get(key) if isinstance(details, dict) else None) or "unknown"
            for key in BURN_FIELDS}


def _burn_log(drive, image, media):
    log_path = Path(str(image) + ".burn.jsonl")
    # Capture the generated geometry's evidence once. Re-burning this ISO never
    # consults a newer photo.json or changes its sector map.
    photo_l, check_spec = None, None
    for suffix in (".image.json", ".rings.json"):
        try:
            raw = image.with_suffix(suffix).read_bytes()
            spec = json.loads(raw)
            photo_l = spec.get("photo_l")
            if suffix == ".image.json" and spec.get("check_disc") is True:
                check_spec = hashlib.sha256(raw).hexdigest()
        except (OSError, ValueError, AttributeError):
            continue
        if photo_l is not None:
            break
    # Open the durable log before any write. Append to preserve earlier burns of this image.
    def record(kind, *, provenance=None, **fields):
        stamp = time.time()
        if check_spec is not None and provenance is not None:
            provenance = dict(provenance, check_spec_sha256=check_spec)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(type=kind, time=stamp, drive=drive, media=media,
                                         image=str(image), **({"photo_l": photo_l} if photo_l is not None else {}),
                                         **fields, **(provenance or {})), ensure_ascii=False, allow_nan=False) + "\n")
        if check_spec is not None and provenance is not None:
            from .photo_burns import record_id
            fields.update(disc_id=provenance["disc_id"], burn_record=record_id(log_path, stamp))
        ui.event(kind, time=stamp, **dict(fields, log_path=str(log_path),
                                       **({"photo_l": photo_l} if photo_l is not None else {})))
    return log_path, record


def _burn_locked(drive, image, *, media, speed, recorder, cancel, no_verify, verifier, keep_open,
                 append, expect_start, disc_id, disc_id_code, state_checker, erase, expected_identity,
                 expected_mid, allow_other_batch, disc_number, stamp_placement):
    (size, recorder, erase_recorder, info, selected, source, identity, log_path, record,
     expected_identity, starter_target, stamp_meta) = _write_preflight(
        drive, image, media=media, speed=speed, recorder=recorder, cancel=cancel,
        keep_open=keep_open, append=append, expect_start=expect_start, disc_id=disc_id,
        disc_id_code=disc_id_code, erase=erase, expected_identity=expected_identity,
        expected_mid=expected_mid, allow_other_batch=allow_other_batch, stamp_placement=stamp_placement)
    starter_burn = None
    if starter_target is not None:
        from . import starter
        starter_burn = starter.burn_binding(starter_target, drive, expected_identity, recorder, media=media,
                                           append=append, keep_open=keep_open, no_verify=no_verify)
    overwrite = False
    if erase_recorder is not None:
        from . import eraser
        erased = eraser.erase(drive, cancel=cancel, recorder=erase_recorder, expected_identity=expected_identity)
        # This is a postcondition of erasing, not a prerequisite for starting it.
        info = recorder.inspect()
        overwrite = bool(erased.get('overwrite_ready') and info.get('rewritable') and info.get('blank') is not True)
        if erased.get('overwrite_ready') and info.get('rewritable'):
            info['blank'] = True
            info['free_sectors'] = erased['disc'].get('capacity_sectors') or info.get('free_sectors', 0)
        validate_media(info, media, size // 2048)
    if streamed(source):
        selected = start_stream(source, selected, speed, info.get("speeds_x") or [], cancel, record)
    record("burn_speed", requested_speed_x=speed, selected_speed_x=selected, actual_speed_x=None)
    if identity:
        record("disc_identity", id=identity["body"]["id"], identity=identity)
    stamp_record = {'stamp': stamp_meta} if stamp_meta else {}
    if stamp_meta:
        record('disc_stamp', **stamp_record)
    print(f"Requested write speed: {selected:g}x ({'default' if speed is None else f'--speed {speed:g}x'}). "
          f"Burn log: {log_path}", flush=True)
    print("The tray closes for writing. Burning cannot be undone.", flush=True)
    # A starter check disc already has its number: the saved burn record carries the same one.
    provenance = dict(_recorder_provenance(recorder), disc_id=disc_number or (starter_burn or {}).get('disc_id')
                      or datetime.now().strftime("C%m%d-%H%M"))
    started = time.monotonic()
    reported = None
    eta = WriteEta()
    logged = [-1]
    trace = []                                               # [seconds, sectors written], when that number moves
    def log_trace():
        """One log line with the whole write: a pause of the drive shows as a gap between two points."""
        if not trace:
            return
        now = time.monotonic() - started
        still = round(now - trace[-1][0], 1)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(type="burn_trace", time=time.time(), drive=drive, media=media,
                                         sectors=size // 2048, ended_s=round(now, 1), last_move_s_before_end=still,
                                         points=trace)) + "\n")
    def progress(**fields):
        nonlocal reported
        if fields.get("stage") == "speed":
            actual = fields["actual_speed_x"]
            if actual != reported:
                reported = actual
                record("burn_speed", requested_speed_x=speed, selected_speed_x=selected, actual_speed_x=actual)
                print(f"Drive/utility reports write speed: {actual:g}x.", flush=True)
        else:
            if "fraction" in fields:
                # one estimate on every platform; the recorder's own figure stays in the log for comparison
                fields = dict(fields, tool_eta_s=fields.get("eta_s"), eta_s=eta(fields["fraction"]))
            ui.event("progress", **fields)
            if "fraction" in fields:
                done = round(fields["fraction"] * (size // 2048))
                if fields.get("stage") != "completed" and (not trace or done != trace[-1][1]):
                    trace.append([round(time.monotonic() - started, 1), done])
                step = int(fields["fraction"] * 10 + 1e-9) if fields["fraction"] > 0 else -1
                if step > logged[0]:                         # the first sector and every tenth after, for reports
                    logged[0] = step
                    record("burn_progress", fraction=round(fields["fraction"], 4),
                           since_start_s=round(time.monotonic() - started, 1),
                           **{k: None if fields.get(k) is None else round(fields[k], 1)
                              for k in ("elapsed_s", "tool_eta_s", "eta_s")})


    def before_write():
        if expected_identity is not None:
            disc_identity.check_identity(drive, expected_identity, after_erase=erase_recorder is not None)
        if cancel.is_set():
            raise BurnError("Cancelled before writing; nothing was written.")

    try:
        options = dict(keep_open=keep_open, append=append, expect_start=expect_start) if keep_open or append else {}
        if overwrite and isinstance(recorder, WindowsDVD):
            options["overwrite"] = True
        if isinstance(recorder, (WindowsDVD, LinuxBurner)):
            options["before_write"] = before_write
        else:
            before_write()
        actual = recorder.write(source, selected, cancel, progress, **options)
    except (BurnError, OSError) as exc:
        log_trace()
        finish_stream(source, record)
        elapsed = time.monotonic() - started
        message = str(exc)
        if info.get('rewritable'):
            message = ('This recording did not finish. Erase this rewritable disc before burning again.\n' +
                       message.replace('The cancelled disc is unusable; do not retry it.', ''))
        record("burn_result", result="cancelled" if cancel.is_set() else "failed", reason=message,
               requested_speed_x=speed, selected_speed_x=selected, actual_speed_x=reported,
               elapsed_s=elapsed, verified=False, **stamp_record)
        raise BurnError(f"{message}\nElapsed: {elapsed:.1f}s.", gate=burn_gate.write_problem(message)) from exc
    except BaseException:
        finish_stream(source, record)
        raise
    log_trace()
    stream_report = finish_stream(source, record)
    elapsed = time.monotonic() - started
    record("burn_speed", requested_speed_x=speed, selected_speed_x=selected, actual_speed_x=actual)
    print(f"Write completed in {elapsed:.1f}s; drive/utility reports: "
          f"{str(actual) + 'x' if actual else 'speed not reported'}.", flush=True)
    verification = dict(status="skipped")
    from .recorded import burn_state
    away = None if no_verify or verifier else wait_for_disc(drive, cancel, record=record)
    try:
        if away:
            raise OSError(mmc.TRAY_OPEN if away == "open" else mmc.NO_DISC)
        state = (state_checker or burn_state)(drive, size // 2048, keep_open=keep_open,
                                             start_lba=expect_start or 0)
    except (OSError, ValueError) as exc:
        state = dict(status='unknown', reason=None, unconfirmed=[f'disc state could not be read: {exc}'])
    if state.get('unconfirmed'):
        print('Warning: after the write, ' + '; '.join(state['unconfirmed']) + '. The read-back below is the check that remains.',
              flush=True)
    if not no_verify:
        if stamp_meta:
            print(i18n.tr('Reading back the ISO sample and extra blocks in the disc-number area; drive retries may take time...'),
                  flush=True)
        else:
            print("Reading back up to 96 evenly spaced 16-sector blocks plus the identity block; drive retries may take time..."
                  if isinstance(source, discid.PatchedImage) else
                  "Reading back up to 96 evenly spaced 16-sector blocks; drive retries may take time...", flush=True)
        ui.event("verify_progress", fraction=0, lba=None)
        try:
            verification = (not_read_back(verification_lbas(source, size // 2048), away, cancel.is_set())
                if away else (verifier or verify_image)(drive, source, media, cancel,
                **(dict(start_lba=expect_start) if append else {})))
        except OSError as exc:
            expected_lbas = verification_lbas(source, size // 2048)
            verification = dict(status="unavailable", sampled_blocks=len(expected_lbas),
                                ok=0, differing=0, unreadable=0, failures=[],
                                untested=len(expected_lbas), error=str(exc))
        print(f"Read-back sample: {verification['ok']} blocks ok / {verification['differing']} differing / "
              f"{verification['unreadable']} unreadable; {verification['untested']} untested "
              f"({verification['status']}). This is a sample, not a full-disc check.", flush=True)
        if verification.get("error"):
            print(f"Read-back could not finish: {verification['error']}", flush=True)
        for failure in verification["failures"]:
            print(f"  LBA {failure['lba']} (~{failure['radius_mm']:.2f} mm, nominal): "
                  f"{failure['kind']}: {failure['error']}", flush=True)
        if verification["status"] != "completed" or verification["differing"] or verification["unreadable"]:
            print("Read-back failed or could not finish; this burn did not check out. "
                  "First retry reading this same disc after closing other drive software, or use another available drive. "
                  "Only replace it if the saved write/read logs establish incomplete or unreadable recorded data; "
                  "inspect those logs before another burn.", flush=True)
    else:
        print("Read-back verification skipped (--no-verify).", flush=True)
    result = dict(result="completed", actual_speed_x=actual, requested_speed_x=speed,
                  selected_speed_x=selected, elapsed_s=elapsed, verification=verification,
                  keep_open=keep_open, append=append, first_lba=expect_start or 0,
                  disc_state=state, verified=verification["status"] == "completed" and not
                  (verification["differing"] or verification["unreadable"]), log_path=str(log_path), **stamp_record)
    if identity:
        result["identity"] = identity
    reasons = []
    if stream_report is not None and stream_report.get('sha256') != source.plan['stream_sha256']:
        reasons.append('The bytes sent to the drive differ from the stream plan (SHA-256 '
                       f"{stream_report.get('sha256')} against {source.plan['stream_sha256']}).")
    if state['status'] == 'failed':
        reasons.append(state['reason'])
    if not no_verify and (not result['verified'] or verification.get('untested')):
        reasons.append('Read-back failed or could not finish: '
                       f"{verification.get('differing', 0)} differing / {verification.get('unreadable', 0)} unreadable / "
                       f"{verification.get('untested', 0)} untested blocks ({verification['status']}). "
                       'Re-read this same disc and inspect the saved logs before another burn.')
    if reasons:
        result.update(result='failed', reason=' '.join(reasons), disc_state=state)
        if state['status'] != 'failed' and not no_verify:
            # The write went through and the disc state is fine; only the sample did not read back. `reread`
            # can confirm this same disc later and then record the burn as completed, with this provenance.
            result.update(rereadable=True, pending_provenance=provenance)
    elif no_verify:
        print("Burn finished: data written; read-back skipped, so neither the data nor the look of the disc "
              "has been checked.", flush=True)
    else:
        print("Burn finished: data written, read-back sample OK. This checks the data, not what the disc looks like.",
              flush=True)
    if starter_burn is not None and not reasons:
        starter.save_burn(starter_target['path'], starter_burn)
        result['starter_burn'] = starter_burn
        print(f"检查盘编号 / Check disc number: {starter_burn['disc_id']}", flush=True)
    record("burn_result", provenance=provenance if not reasons else None, **result)
    if reasons:
        raise BurnError(result['reason'], gate=burn_gate.write_problem(result['reason'], read_back=state['status'] != 'failed'))
    return result


def run(args):
    from .works_link import check_work, burn_completed
    from .works import Store
    work = check_work(args)
    if args.media == "cd":
        from . import cd
        cd.set_sector_layout(args.cd_sector)
    cancel = threading.Event()
    previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
    stop = threading.Event()
    marker = os.environ.get("DISCPROBE_BURN_CANCEL")
    def watch():
        while not stop.wait(.1):
            if marker and Path(marker).exists():
                cancel.set()
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    log_file = Path(str(Path(args.iso).resolve()) + '.burn.jsonl')
    log_offset = log_file.stat().st_size if log_file.is_file() else 0
    try:
        erase = getattr(args, 'erase', False)
        stamp_number = getattr(args, 'stamp_number', False)
        expected = disc_identity.expected_for_write(args.drive, erasing=erase) if args.yes_write and not stamp_number else None
        work_root = Store().root.parent if work else None
        expected_mid = burn_gate.expected_batch(Path(args.iso).resolve(), work=work, work_root=work_root,
                                                explicit=os.environ.get(burn_gate.EXPECTED_MID_ENV),
                                                fallback=getattr(args, 'expected_mid', None)) if args.yes_write else None
        result = burn(args.drive, args.iso, media=args.media, speed=args.speed, yes_write=args.yes_write,
             cancel=cancel, no_verify=args.no_verify, keep_open=args.keep_open,
             append=args.append, expect_start=args.expect_start, erase=erase,
             expected_identity=expected, expected_mid=expected_mid,
             allow_other_batch=getattr(args, 'allow_other_batch', False),
             disc_number=getattr(args, 'disc_number', None), **discid.options(args),
             **({key: getattr(args, key) for key in ('stamp_number', 'stamp_clock', 'stamp_radius_mm', 'stamp_height_mm')}
                if stamp_number else {}))
        burn_completed(args, result)
    except (BurnError, disc_identity.DiscChanged) as exc:
        gate = getattr(exc, 'gate', None)
        message = str(exc)
        if getattr(exc, 'not_ready', None):
            gate = burn_gate.medium_problem({'not_ready': exc.not_ready}, args.media)
            message = f"{gate['zh']} / {gate['en']}"
        # A failed attempt may still have written data. File that attempt's report too, without
        # borrowing a previous burn from this image's append-only log.
        # Without a burn log the attempt was refused before anything was written or recorded.
        if log_file.is_file():
            try:
                with log_file.open('rb') as stream:
                    stream.seek(log_offset)
                    rows = [json.loads(line) for line in stream.read().splitlines() if line]
                last = next((r for r in reversed(rows) if r.get('type') == 'burn_result'), None)
                if last:
                    burn_completed(args, last)
            except (OSError, ValueError) as error:
                print(f'Could not save failed burn record: {error}', file=sys.stderr)
        from .diagnostics import save_failure
        folder = Path(str(args.iso) + '.diagnostics')
        try:
            folder.mkdir(parents=True, exist_ok=True)
            source = Path(str(args.iso) + '.burn.jsonl')
            if source.is_file() and not source.is_symlink() and source.stat().st_size <= 8 * 1024 * 1024:
                (folder / 'burn.log').write_text(source.read_text(encoding='utf-8'), encoding='utf-8')
            save_failure(folder, message, args)
        except OSError as error:
            print(f'Could not save burn diagnostics: {error}', file=sys.stderr)
        ui.event("error", message=message, **({'burn_gate': gate} if gate else {}))
        raise SystemExit(message) from None
    finally:
        stop.set()
        watcher.join()
        signal.signal(signal.SIGINT, previous)


def web_child(argv, **kwargs):
    """Preserve job ownership, but request platform cancellation instead of killing Write."""
    from .webui import Child
    class BurnChild(Child):
        def __init__(self, *args, **options):
            self.burn_ready = False
            super().__init__(*args, **options)
            self.burn_ready = True
        def cancel(self):
            if not self.burn_ready:
                return super().cancel()  # Base constructor may need to stop a suspended child.
            if self.process.poll() is None:
                Path(kwargs["env"]["DISCPROBE_BURN_CANCEL"]).touch()
        def close(self):
            # Called only after wait; normal close may release the Windows job handle.
            if self.process.poll() is not None:
                super().close()
    env = kwargs["env"]
    env["DISCPROBE_BURN_CANCEL"] = str(Path(env["DISCPROBE_EVENTS"]).with_name("burn.cancel"))
    return BurnChild(argv, **kwargs)
