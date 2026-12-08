import argparse
import json
import sys

from . import plan as planmod


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cmd_plan(args):
    try:
        runners = planmod.parse_runners(args.runners)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    quarantine = _load(args.quarantine) if args.quarantine else []
    result = planmod.plan(_load(args.tests), runners, args.target, quarantine)
    if args.matrix_only:
        print(json.dumps(result["matrix"]))
        return 0
    print(f"{'arch':<10}{'tests':>6}{'shards':>7}{'planned':>9}{'naive':>9}{'ideal':>9}")
    for arch, a in result["arch"].items():
        print(f"{arch:<10}{a['tests']:>6}{a['shards']:>7}{a['makespan']/60:>8.1f}m{a['naive_makespan']/60:>8.1f}m{a['ideal']/60:>8.1f}m")
    print(f"wall time {result['wall_seconds']/60:.1f} min, {len(result['matrix']['include'])} jobs, {len(result['quarantined'])} quarantined")
    if result["no_runner_for"]:
        print("warning: no runners for " + ", ".join(result["no_runner_for"]), file=sys.stderr)
    return 0


def cmd_flaky(args):
    rows = planmod.flaky(_load(args.history), args.min_commits)
    for test, n in rows:
        print(f"{n:>3} commits  {test}")
    if args.json:
        print(json.dumps([t for t, _ in rows]))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="gpumatrix", description="Shard GPU tests across architecture runners")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("tests")
    s.add_argument("--runners", required=True, help="e.g. gfx942=4,gfx90a=2")
    s.add_argument("--target", type=int, default=600, help="target seconds per shard")
    s.add_argument("--quarantine", help="JSON list of test names to run non-blocking")
    s.add_argument("--matrix-only", action="store_true", help="print only the GitHub Actions matrix JSON")
    s.set_defaults(fn=cmd_plan)
    s = sub.add_parser("flaky")
    s.add_argument("history")
    s.add_argument("--min-commits", type=int, default=2)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_flaky)
    args = p.parse_args(argv)
    return args.fn(args)
