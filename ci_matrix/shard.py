"""Longest-processing-time-first sharding: sort tests by duration, give each to the lightest shard.
Known bound: makespan is at most 4/3 - 1/(3k) times the best possible for k shards."""


def lpt(tests, k):
    """tests: list of (name, seconds). Returns k shards as {'tests': [names], 'seconds': float}, heaviest first."""
    shards = [{"tests": [], "seconds": 0.0} for _ in range(max(1, k))]
    for name, secs in sorted(tests, key=lambda t: (-t[1], t[0])):
        lightest = min(range(len(shards)), key=lambda i: (shards[i]["seconds"], i))
        shards[lightest]["tests"].append(name)
        shards[lightest]["seconds"] += secs
    return sorted(shards, key=lambda s: -s["seconds"])


def naive(tests, k):
    """Split by position, the way a first matrix usually does it."""
    shards = [{"tests": [], "seconds": 0.0} for _ in range(max(1, k))]
    for i, (name, secs) in enumerate(tests):
        shards[i % len(shards)]["tests"].append(name)
        shards[i % len(shards)]["seconds"] += secs
    return sorted(shards, key=lambda s: -s["seconds"])
