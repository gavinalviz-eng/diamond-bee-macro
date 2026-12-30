"""Run every test, a few at a time in separate processes. Prints the slowest."""
import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
LIMIT = 90


def ids(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from ids(t)
        else:
            yield t.id()


def one(name):
    start = time.time()
    try:
        p = subprocess.run([sys.executable, "-m", "unittest", name], cwd=HERE,
                           capture_output=True, text=True, timeout=LIMIT)
        return name, p.returncode == 0, time.time() - start, p.stderr
    except subprocess.TimeoutExpired:
        return name, False, LIMIT, "Took longer than %d seconds" % LIMIT


if __name__ == "__main__":
    names = list(ids(unittest.defaultTestLoader.discover(HERE)))
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        results = list(pool.map(one, names))
    for name, ok, _, text in results:
        if not ok:
            print("FAILED", name, "\n", text[-1800:])
    for name, _, took, _ in sorted(results, key=lambda r: -r[2])[:5]:
        print("%5.1fs %s" % (took, name))
    bad = sum(not r[1] for r in results)
    print("%d tests, %d failed" % (len(results), bad))
    sys.exit(bool(bad))
