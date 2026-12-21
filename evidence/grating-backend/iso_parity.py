"""Compare legacy web ISOs with the alpha.1201 CLI and its web grating integration."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from compare import http_backend

REPO = Path(__file__).resolve().parents[2]
ALPHA = "v1.0.0.0-alpha.1201"
ALPHA_WEB = "616d2e8"
CLOCK = '''from datetime import datetime, timezone
from types import SimpleNamespace
from discprobe import iso9660
class FrozenDate(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 2, 12, tzinfo=tz)
iso9660.datetime = SimpleNamespace(datetime=FrozenDate, timezone=timezone)
'''


def git(*args, **kwargs):
    return subprocess.run(["git", *args], cwd=REPO, check=True, stdout=subprocess.PIPE, **kwargs).stdout


@contextmanager
def archived(revision, scratch, *, extra=()):
    # A scratch index supplies only the package and assets needed by this proof.
    # The worktree and its index stay on the assigned branch.
    with TemporaryDirectory(prefix="alpha-source-", dir=scratch) as folder:
        index = Path(folder) / "index"
        source = Path(folder) / "source"
        source.mkdir()
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        git("read-tree", revision, env=env)
        paths = git("ls-files", "-z", "--", ":(glob)discprobe/*.py", "discprobe/data", "discprobe/grating_card",
                    "discprobe/colour_print", "discprobe/web/gui.json", "discprobe/web/home/index.html",
                    ":(glob)discprobe/web/home/design/*.json", "presets", *extra,
                    ":(icase,exclude,glob)**/*b[l]ind*", ":(icase,exclude,glob)**/*b[l]ind*/**", env=env)
        assert paths and b"b" + b"lind" not in paths.lower()
        git("checkout-index", "--stdin", "-z", f"--prefix={source.as_posix()}/", env=env, input=paths)
        yield source


def web_iso(captures, workspace):
    # A small synthetic geometry reaches the real card's writable area in about 16 MiB.
    u, bit, size = 180518.44062237992, 133.3, 8192
    from discprobe import imagedisc
    v = math.pi * ((54.6 / (bit * 1e-6))**2 - u*u) / (size * imagedisc.SECTOR_BITS)
    (workspace / "geometry.json").write_text(json.dumps(dict(fit=dict(u=u, v=v, bit_nm_assumed=bit,
                                                                      measured_span_mm=[24, 58]))), encoding="utf-8")
    args = json.loads((captures / "legacy.json").read_text(encoding="utf-8"))
    args.update(geo="geometry.json", output="iso/card.iso", pictures=[])
    with http_backend(workspace) as request:
        for i in range(len(args["angles"])):
            uploaded = request("/api/grating-picture", (captures / f"legacy-{i}.png").read_bytes(), "image/png")
            args["pictures"].append(uploaded["id"])
        job = request("/api/run", dict(action="gratingcard", media="dvd", args=args))["job"]
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            state = request(f"/api/jobs/{job}")
            if state["exit"] is not None:
                assert state["exit"] == 0, state
                assert request("/api/iso?path=iso/card.iso")["bytes"] > 20 * 2048
                break
            time.sleep(.25)
        else:
            raise TimeoutError(f"Grating job {job} did not finish")
    from discprobe.webui import GRATING_DIR, grating_argv

    # alpha.1201 has the writer but predates the upload endpoint. Feed it the
    # equivalent arguments and PNGs produced by the current legacy HTTP adapter.
    argv = grating_argv(args, workspace)
    recovered = [str(workspace / GRATING_DIR / f"{picture}.png") for picture in args["pictures"]]
    assert argv[:len(recovered)] == recovered
    (workspace / "legacy-argv.json").write_text(json.dumps(argv), encoding="utf-8")


def run(source, clock, workspace, args):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (source, clock))),
           "DISCPROBE_HOME": str(workspace), "DISC_PROBE_NO_DRIVES": "1", "DISCPROBE_PLAIN": "1"}
    proc = subprocess.run([sys.executable, "-X", "utf8", "-B", *args], env=env, cwd=workspace,
                          capture_output=True, encoding="utf-8", timeout=160)
    if proc.returncode:
        raise RuntimeError(proc.stdout + proc.stderr)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(captures):
    script = str(Path(__file__).resolve())
    with TemporaryDirectory(prefix="iso-parity-") as folder:
        scratch = Path(folder)
        clock, current, alpha, alpha_web = [scratch / name for name in ("clock", "current", "alpha", "alpha-web")]
        for directory in (clock, current, alpha, alpha_web):
            directory.mkdir()
        (clock / "sitecustomize.py").write_text(CLOCK, encoding="utf-8")
        run(REPO, clock, current, [script, "--web", str(captures), str(current)])
        argv = json.loads((current / "legacy-argv.json").read_text(encoding="utf-8"))
        argv[argv.index("--output") + 1] = str(alpha / "card.iso")
        # The tagged CLI takes all titles in one --titles argument.
        titles = [arg.split("=", 1)[1] for arg in argv if arg.startswith("--title=")]
        argv = [arg for arg in argv if not arg.startswith("--title=")] + ["--titles", *titles]
        with archived(ALPHA, scratch) as source:
            run(source, clock, alpha, ["-m", "discprobe", "gratingcard", *argv])
        with archived(ALPHA_WEB, scratch) as source:
            run(source, clock, alpha_web, [script, "--web", str(captures), str(alpha_web)])
        paths = dict(current=current / "iso/card.iso", alpha=alpha / "card.iso", alpha_web=alpha_web / "iso/card.iso")
        expected = paths["alpha"].read_bytes()
        assert expected[16 * 2048 + 813:16 * 2048 + 829] == b"2026120212000000"
        assert paths["current"].read_bytes() == expected == paths["alpha_web"].read_bytes()
        assert paths["current"].with_suffix(".labels.npy").read_bytes() == paths["alpha"].with_suffix(".labels.npy").read_bytes()
        return dict(geometry="synthetic 8192-sector DVD geometry", work=captures.name,
                    timestamp_utc="2026-12-02T12:00:00Z", bytes=len(expected),
                    alpha=git("rev-parse", f"{ALPHA}^{{commit}}").decode().strip(),
                    alpha_web=git("rev-parse", ALPHA_WEB).decode().strip(),
                    iso_sha256={name: digest(path) for name, path in paths.items()},
                    byte_equal=True, alpha_labels_equal=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.web:
        web_iso(args.captures, args.output)
    else:
        args.output.write_text(json.dumps(verify(args.captures.resolve()), indent=2) + "\n", encoding="utf-8")
