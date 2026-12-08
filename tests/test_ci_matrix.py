import itertools
import json

import pytest

from ci_matrix import cli, plan, shard


def mk(secs):
    return [(f"t{i}", float(s)) for i, s in enumerate(secs)]


def test_every_test_lands_in_exactly_one_shard():
    ts = mk([5, 9, 1, 7, 7, 3, 8])
    shards = shard.lpt(ts, 3)
    placed = sorted(n for s in shards for n in s["tests"])
    assert placed == sorted(n for n, _ in ts)
    assert sum(s["seconds"] for s in shards) == sum(s for _, s in ts)


def test_lpt_is_deterministic_with_ties():
    ts = mk([4, 4, 4, 4, 4, 4])
    assert shard.lpt(ts, 3) == shard.lpt(list(reversed(ts)), 3)


def optimum(secs, k):
    best = sum(secs)
    for assign in itertools.product(range(k), repeat=len(secs)):
        loads = [0] * k
        for s, a in zip(secs, assign):
            loads[a] += s
        best = min(best, max(loads))
    return best


@pytest.mark.parametrize("secs,k", [([7, 5, 4, 3, 3, 2], 3), ([9, 8, 7, 6, 5, 5, 4], 3), ([10, 10, 6, 6, 6, 6], 2), ([1, 1, 1, 8], 2)])
def test_lpt_stays_within_the_known_bound_of_optimal(secs, k):
    got = shard.lpt(mk(secs), k)[0]["seconds"]
    assert got <= (4 / 3 - 1 / (3 * k)) * optimum(secs, k) + 1e-9


def test_lpt_beats_or_ties_positional_split_on_skewed_input():
    ts = mk([100, 1, 1, 1, 100, 1, 1, 1, 100, 1, 1, 1])
    assert shard.lpt(ts, 3)[0]["seconds"] <= shard.naive(ts, 3)[0]["seconds"]


T = [
    {"name": "a", "seconds": 300, "archs": ["gfx942", "gfx90a"]},
    {"name": "b", "seconds": 300, "archs": ["gfx942"]},
    {"name": "c", "seconds": 600, "archs": ["gfx90a"]},
    {"name": "d", "seconds": 60, "archs": ["gfx942", "gfx90a"]},
]


def test_tests_only_run_on_architectures_they_support():
    inc = plan.plan(T, {"gfx942": 2, "gfx90a": 2}, 400)["matrix"]["include"]
    for job in inc:
        for name in job["tests"]:
            assert job["arch"] in next(t for t in T if t["name"] == name)["archs"]
    assert {(j["arch"], n) for j in inc for n in j["tests"]} == {("gfx942", "a"), ("gfx942", "b"), ("gfx942", "d"), ("gfx90a", "a"), ("gfx90a", "c"), ("gfx90a", "d")}


def test_shard_count_follows_target_and_is_capped_by_runners():
    p = plan.plan(T, {"gfx942": 1, "gfx90a": 8}, 200)
    assert p["arch"]["gfx942"]["shards"] == 1  # only one runner
    assert p["arch"]["gfx90a"]["shards"] == 5   # ceil(960 / 200)


def test_quarantined_tests_are_excluded_and_listed():
    p = plan.plan(T, {"gfx942": 1, "gfx90a": 1}, 1000, quarantine=["c"])
    assert p["quarantined"] == ["c"]
    assert all("c" not in j["tests"] for j in p["matrix"]["include"])


def test_timeout_has_headroom_over_slowest_shard():
    p = plan.plan(T, {"gfx942": 1, "gfx90a": 1}, 10000)
    job = next(j for j in p["matrix"]["include"] if j["arch"] == "gfx90a")
    assert job["timeout_minutes"] * 60 >= job["seconds"] * 1.5


def test_missing_runner_architecture_is_reported_not_dropped_silently():
    assert plan.plan(T, {"gfx942": 1}, 600)["no_runner_for"] == ["gfx90a"]


def test_flaky_needs_both_results_on_the_same_commit_twice():
    h = [{"test": "x", "commit": c, "result": r} for c in ("1", "2") for r in ("pass", "fail")]
    h += [{"test": "y", "commit": "1", "result": "pass"}, {"test": "y", "commit": "2", "result": "fail"}]  # real regression, not flaky
    h += [{"test": "z", "commit": "1", "result": "pass"}, {"test": "z", "commit": "1", "result": "fail"}]  # one flip only
    assert plan.flaky(h) == [("x", 2)]


def test_parse_runners():
    assert plan.parse_runners("gfx942=4,gfx90a=2") == {"gfx942": 4, "gfx90a": 2}
    for bad in ("gfx942", "gfx942=0", "=3", "gfx942=x"):
        with pytest.raises(ValueError):
            plan.parse_runners(bad)


def test_cli_matrix_only_is_valid_actions_matrix(capsys):
    assert cli.main(["plan", "examples/tests.json", "--runners", "gfx942=6,gfx90a=4,gfx1100=2", "--matrix-only"]) == 0
    m = json.loads(capsys.readouterr().out)
    assert set(m) == {"include"} and all({"arch", "shard", "tests", "timeout_minutes"} <= set(j) for j in m["include"])
    assert len(m["include"]) == 12


def test_cli_bad_runner_spec_is_a_clear_error(capsys):
    assert cli.main(["plan", "examples/tests.json", "--runners", "oops"]) == 2
    assert "expected arch=count" in capsys.readouterr().err


def test_example_flaky_history_finds_three():
    assert len(plan.flaky(json.load(open("examples/history.json")))) == 3
