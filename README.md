# gpu-ci-matrix

**Live site: [https://gerardrecinto.github.io/gpu-ci-matrix/](https://gerardrecinto.github.io/gpu-ci-matrix/)**

Shard GPU tests across architecture runners and print the CI matrix. It balances shards by measured test time, sends each test only to architectures it supports, sets timeouts from the plan, and finds flaky tests from history.

Python 3 standard library only.

```
python3 -m ci_matrix plan examples/tests.json --runners gfx942=6,gfx90a=4,gfx1100=2 --target 600
python3 -m ci_matrix plan examples/tests.json --runners gfx942=6,gfx90a=4,gfx1100=2 --matrix-only   # JSON for a GitHub Actions matrix
python3 -m ci_matrix flaky examples/history.json
```

Example output on the 120 sample tests (synthetic durations):

```
arch       tests shards  planned    naive    ideal
gfx1100      110      2    87.1m   105.5m    87.1m
gfx90a       108      4    44.5m    61.1m    44.5m
gfx942       109      6    32.2m    59.3m    32.1m
wall time 87.1 min, 12 jobs, 0 quarantined
```

`planned` is the slowest shard after balancing, `naive` is splitting by position, `ideal` is total time divided by shard count. gfx1100 is limited by having two runners, and the tool says so by showing wall time instead of hiding it.

## Use it in GitHub Actions

```yaml
jobs:
  plan:
    runs-on: ubuntu-24.04
    outputs:
      matrix: ${{ steps.m.outputs.matrix }}
    steps:
      - uses: actions/checkout@v4
      - id: m
        run: echo "matrix=$(python3 -m ci_matrix plan tests.json --runners gfx942=6,gfx90a=4 --matrix-only)" >> "$GITHUB_OUTPUT"
  test:
    needs: plan
    strategy:
      matrix: ${{ fromJSON(needs.plan.outputs.matrix) }}
    runs-on: [self-hosted, "${{ matrix.arch }}"]
    timeout-minutes: ${{ matrix.timeout_minutes }}
    steps:
      - run: run-tests ${{ join(matrix.tests, ' ') }}
```

## Decisions

- **Longest test first, onto the lightest shard.** Simple, deterministic, and within 4/3 of the best possible split (tested against brute force on small inputs). An exact solver is NP-hard and gains little when test times are noisy.
- **Shard count is the smaller of what the target needs and the runners you have.** More shards than runners just queue.
- **Timeout is the slowest planned shard times 1.5.** Catches a hung test without failing on normal variance. It needs fresh timing data, or the plan drifts.
- **Flaky means both pass and fail on the same commit, on at least two commits.** A test that starts failing and stays failing is a regression, not flaky, and should keep blocking.
- **Quarantine is a list you own.** Quarantined tests leave the blocking matrix. Without an owner and a deadline, a quarantine list only grows.

## Verified

`python3 -m pytest tests` (17 tests): coverage of every test placed once, the 4/3 bound against brute force, architecture eligibility, runner caps, quarantine, timeouts, flaky rules, CLI output and errors. CI runs them.

Not verified: the plan has not run on real GPU runners, and the sample durations are synthetic. Architecture names (gfx90a, gfx942, gfx1100) are public LLVM GPU targets used as labels.

Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues are labelled.

MIT licensed.
