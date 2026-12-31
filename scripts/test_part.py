#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Run one part of the tests, so that CI can use several machines: test_part.py 2/4

`beamtalk test` takes one folder and can't split it (BT-7604). So this moves the test classes of the
other parts out of `test` while it runs, and puts them back.

test_part.py --check 4   see that the parts have each test class once, and run nothing
"""

import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile

# Seconds on a machine of CI, for the few that take long. They only change the balance.
SLOW = {
    "task_reload_test": 116,
    "dashboard_reload_test": 54,
    "pull_reload_test": 50,
    "import_cache_test": 34,
    "run_reload_test": 31,
    "task_refold_test": 29,
    "result_refold_test": 24,
    "check_reload_test": 24,
}
# Those that run alone take this long on average. Of the others many run at the same time.
ALONE, OTHER = 5, 1.5
# It reads the files of all the others, so it runs while they are there.
READS_ALL = "test/node_test_case_test.bt"


def seconds(path):
    is_alone = re.search(r"^  class serial -> Boolean => true", path.read_text(), re.M)
    return SLOW.get(path.stem, ALONE if is_alone else OTHER)


def split(files, parts):
    """The longest first, each to the part that has the least so far."""
    lists, sums = [[] for _ in range(parts)], [0.0] * parts
    for cost, path in sorted(((seconds(f), str(f)) for f in files), key=lambda e: (-e[0], e[1])):
        least = sums.index(min(sums))
        lists[least].append(path)
        sums[least] += cost
    return lists, sums


def classes():
    return [f for f in sorted(pathlib.Path("test").rglob("*_test.bt")) if str(f) != READS_ALL]


def check(parts):
    files = [str(f) for f in classes()]
    lists, sums = split(classes(), parts)
    if not files or sorted(sum(lists, [])) != files:
        sys.exit("the parts don't have each test class once")
    for number, (names, cost) in enumerate(zip(lists, sums), 1):
        print(f"part {number}: {len(names)} classes, about {cost:.0f} s")


def run(part, parts):
    files = classes()
    mine = set(split(files, parts)[0][part - 1])
    print(f"part {part} of {parts}: {len(mine)} of {len(files)} test classes", flush=True)
    first = subprocess.run(["beamtalk", "test", READS_ALL]).returncode if part == 1 else 0
    aside = pathlib.Path(tempfile.mkdtemp(prefix="willow-tests-"))
    moved = [f for f in [*files, pathlib.Path(READS_ALL)] if str(f) not in mine]
    # So that they are put back after Ctrl-C and a stop by CI too.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        for f in moved:
            (aside / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(f, aside / f)
        return subprocess.run(["beamtalk", "test"]).returncode or first
    finally:
        put_back(moved, aside)


def put_back(moved, aside):
    """Each on its own, so that one that can't be moved doesn't keep the others away."""
    failed = []
    for f in moved:
        try:
            if (aside / f).exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(aside / f, f)
        except OSError as problem:
            failed.append(f"  {f}: {problem}")
    if failed:
        sys.exit("\n".join([f"these test classes are still in {aside}, please move them back:", *failed]))
    shutil.rmtree(aside)


def main(args):
    if len(args) == 2 and args[0] == "--check" and args[1].isdigit() and int(args[1]) > 0:
        return check(int(args[1]))
    match = re.fullmatch(r"(\d+)/(\d+)", args[0]) if len(args) == 1 else None
    if not match or not 1 <= int(match[1]) <= int(match[2]):
        sys.exit("usage: test_part.py 2/4, or --check 4")
    sys.exit(run(int(match[1]), int(match[2])))


if __name__ == "__main__":
    main(sys.argv[1:])
