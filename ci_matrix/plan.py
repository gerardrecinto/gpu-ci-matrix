"""Build the CI plan: per architecture, how many shards, which tests, and what timeout."""
import math

from . import shard

TIMEOUT_HEADROOM = 1.5  # shard timeout is the slowest planned shard plus half again


def parse_runners(spec):
    """'gfx942=4,gfx90a=2' -> {'gfx942': 4, 'gfx90a': 2}"""
    out = {}
    for part in spec.split(","):
        arch, _, n = part.partition("=")
        if not arch or not n.isdigit() or int(n) < 1:
            raise ValueError(f"bad runner spec {part!r}, expected arch=count")
        out[arch.strip()] = int(n)
    return out


def plan(tests, runners, target_seconds=600, quarantine=()):
    """tests: [{'name','seconds','archs':[...]}]. Returns a dict with the matrix and the numbers behind it."""
    quarantine = set(quarantine)
    unknown = sorted({a for t in tests for a in t["archs"]} - set(runners))
    gating = [t for t in tests if t["name"] not in quarantine]
    include, per_arch = [], {}
    for arch in sorted(runners):
        mine = [(t["name"], float(t["seconds"])) for t in gating if arch in t["archs"]]
        if not mine:
            continue
        total = sum(s for _, s in mine)
        k = max(1, min(runners[arch], math.ceil(total / target_seconds)))
        shards = shard.lpt(mine, k)
        base = shard.naive(mine, k)
        per_arch[arch] = {
            "tests": len(mine), "total_seconds": total, "shards": k,
            "makespan": shards[0]["seconds"], "naive_makespan": base[0]["seconds"],
            "ideal": total / k,
        }
        slowest = shards[0]["seconds"]
        timeout = max(5, math.ceil(slowest * TIMEOUT_HEADROOM / 60))
        for i, s in enumerate(shards):
            include.append({"arch": arch, "shard": i + 1, "of": k, "tests": s["tests"],
                            "seconds": s["seconds"], "timeout_minutes": timeout})
    return {
        "matrix": {"include": include},
        "arch": per_arch,
        "wall_seconds": max((a["makespan"] for a in per_arch.values()), default=0.0),
        "quarantined": sorted(t["name"] for t in tests if t["name"] in quarantine),
        "no_runner_for": unknown,
    }


def flaky(history, min_commits=2):
    """history: [{'test','commit','result'}]. A test is flaky when, on the same commit, it both passed and failed.
    Returns [(test, commits_with_flip)] for tests at or above min_commits."""
    seen = {}
    for h in history:
        seen.setdefault((h["test"], h["commit"]), set()).add(h["result"])
    flips = {}
    for (test, _), results in seen.items():
        if {"pass", "fail"} <= results:
            flips[test] = flips.get(test, 0) + 1
    return sorted(((t, n) for t, n in flips.items() if n >= min_commits), key=lambda x: (-x[1], x[0]))
