"""List the tests a change can affect, so a code change runs those instead of the whole suite.

With a map (built once by --build-map, which runs the whole suite while recording which discprobe files
each test file actually executes, CLI subprocesses included), a Python test is related when it executed a
changed discprobe file. Without a map, or for a test the map has not seen, it is related when it imports a
changed module, directly or through other discprobe modules (not through the command-line or web entry
points, which import everything). Either way a test that names a changed file is related. A node test (tests/*.mjs, *.cjs) is related when it names a changed
file. tests/test_troubleshoot.py joins when troubleshoot.json cites a changed file, since its citations
point at line numbers.

    python -X utf8 -B tools/related_tests.py                # working tree against HEAD
    python -X utf8 -B tools/related_tests.py --base dev/1.0.0
    python -X utf8 -B tools/related_tests.py --run          # run the related pytest files and node tests
    python -X utf8 -B tools/related_tests.py --build-map    # once, and again after larger changes (~10 min)

The whole suite still runs in the release rehearsal (tools/release.py).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = re.compile("b" + "lind", re.I)    # never read paths with this word in them
# Entry points that import nearly everything. A change elsewhere does not reach a test through them alone:
# such a test joins when it names the changed file, imports the changed module itself, or the hub changed.
MAP_DIR = ROOT / "tools" / "related_map"
MAP_FILE = MAP_DIR / "map.json"     # not committed; records the commit it was built at
HUBS = {"discprobe", "discprobe.__main__", "discprobe.webui", "discprobe.selftest", "discprobe.ui_selftest"}


def changed_files(base: str | None) -> list[str]:
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=True).stdout.split("\n")
    untracked = git("ls-files", "--others", "--exclude-standard", "--", "discprobe", "tests", "tools")
    names = git("diff", "--name-only", base or "HEAD") + untracked
    return sorted({n.strip() for n in names if n.strip() and not SKIP.search(n)})


def module_name(path: Path) -> str | None:
    rel = path.relative_to(ROOT)
    if rel.parts[0] != "discprobe" or path.suffix != ".py":
        return None
    parts = list(rel.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def imports_of(path: Path, package: str | None) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level and package:
                base = package.split(".")
                base = base[:len(base) - node.level + 1] if node.level > 1 else base
                stem = ".".join(base + ([node.module] if node.module else []))
            else:
                stem = node.module or ""
            found.add(stem)
            found.update(f"{stem}.{a.name}" for a in node.names)
    return {name for name in found if name == "discprobe" or name.startswith("discprobe.")}


def python_files(folder: Path):
    return [p for p in folder.rglob("*.py") if not SKIP.search(str(p)) and "__pycache__" not in p.parts]


def load_map():
    try:
        return json.loads(MAP_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def build_map():
    import shutil
    import tempfile
    out = Path(tempfile.mkdtemp(prefix="dp-related-"))
    env = dict(os.environ, DP_RELATED_MAP_DIR=str(out), DP_RELATED_PKG=str(ROOT / "discprobe"),
               PYTHONPATH=os.pathsep.join([str(MAP_DIR), str(ROOT), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep))
    code = subprocess.call([sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-q", "-p", "xdist", "-n", "3",
                            "-p", "no:cacheprovider", "-p", "related_map_plugin", "--ignore-glob=*b[l]ind*",
                            "tests", "tests/scipy_oracle_checks.py"], cwd=ROOT, env=env)
    files = {}
    for part in out.glob("*.json"):
        for line in part.read_text(encoding="utf-8").splitlines():
            for test, ran in json.loads(line).items():
                files.setdefault(test, set()).update(
                    Path(f).resolve().relative_to(ROOT).as_posix() for f in ran)
    shutil.rmtree(out, ignore_errors=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace").stdout.strip()
    data = {"commit": commit, "pytest_exit": code, "tests": {t: sorted(v) for t, v in sorted(files.items())}}
    MAP_FILE.write_text(json.dumps(data, indent=0), encoding="utf-8")
    print(f"map: {len(files)} test files at {commit} (pytest exit {code}) -> {MAP_FILE}")
    return code


def related(changed: list[str]) -> tuple[list[str], list[str]]:
    recorded = (load_map() or {}).get("tests", {})
    modules = {}
    for path in python_files(ROOT / "discprobe"):
        name = module_name(path)
        package = name if path.name == "__init__.py" else name.rsplit(".", 1)[0]
        modules[name] = imports_of(path, package)
    hit = {module_name(ROOT / c) for c in changed if c.endswith(".py")} - {None}
    while True:   # everything that imports a hit module is hit too
        more = {name for name, deps in modules.items() if name not in hit and name not in HUBS and deps & hit}
        if not more:
            break
        hit |= more
    names = {Path(c).name for c in changed}
    tests = ROOT / "tests"
    py, node = set(), set()
    for path in sorted(tests.iterdir()):
        if SKIP.search(path.name) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        mentions = any(name in text for name in names)
        if path.suffix == ".py" and (path.name.startswith("test_") or path.name == "scipy_oracle_checks.py"):
            ran = recorded.get(path.name)
            imported = imports_of(path, None)
            direct = {module_name(ROOT / c) for c in changed if c.endswith(".py")} - {None}
            # Import-time code is not recorded per test, so a direct import of a changed module also counts.
            reaches = (bool(set(ran) & set(changed)) or bool(imported & direct) if ran is not None
                       else bool(imported & hit))
            if mentions or reaches or path.relative_to(ROOT).as_posix() in changed:
                py.add(path.relative_to(ROOT).as_posix())
        elif path.suffix in (".mjs", ".cjs") and path.name.startswith("test_"):
            if mentions or path.relative_to(ROOT).as_posix() in changed:
                node.add(path.relative_to(ROOT).as_posix())
    troubleshoot = ROOT / "discprobe" / "data" / "troubleshoot.json"
    if troubleshoot.is_file():
        cited = json.dumps(json.loads(troubleshoot.read_text(encoding="utf-8")), ensure_ascii=False)
        if any(c in cited for c in changed):
            py.add("tests/test_troubleshoot.py")
    return sorted(py), sorted(node)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", help="git revision to compare with (default HEAD, plus untracked files)")
    parser.add_argument("--run", action="store_true", help="run them: pytest -n 3, then each node test")
    parser.add_argument("--build-map", action="store_true", help="run the whole suite once and record what each test file executes")
    args = parser.parse_args()
    if args.build_map:
        return build_map()
    data = load_map()
    print(f"map: built at {data['commit']}, {len(data['tests'])} test files" if data else
          "map: none yet, using the import graph (run --build-map once for a tighter list)")
    changed = changed_files(args.base)
    py, node = related(changed)
    print(f"{len(changed)} changed files; {len(py)} pytest files; {len(node)} node tests")
    for name in py + node:
        print("  " + name)
    if not args.run:
        return 0
    code = 0
    if py:
        code = subprocess.call([sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-q", "-p", "xdist", "-n", "3",
                                "-p", "no:cacheprovider", "--ignore-glob=*b[l]ind*", *py], cwd=ROOT)
    for name in node:
        result = subprocess.call(["node", name], cwd=ROOT, stdout=subprocess.DEVNULL)
        print(f"{'ok  ' if result == 0 else 'FAIL'} {name}")
        code = code or result
    return code


if __name__ == "__main__":
    sys.exit(main())
