"""Runs variants of the same work in turns, so that a change of the machine's load hits all of them alike."""

import argparse
import gc
import os
import random
import statistics
import sys
import time
import typing as t

Work = t.Callable[[int], None]

_WARM_UP_ROUNDS: t.Final = 2
_MAX_NOISE: t.Final = 0.03


def build_parser(description: t.Optional[str], *, rounds: int, operations: int) -> argparse.ArgumentParser:
    """Create a parser with the options that every benchmark has."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--rounds', type=int, default=rounds, help='measurements of each variant')
    parser.add_argument('--operations', type=int, default=operations, help='operations in one measurement')
    return parser


def compare(variants: t.Mapping[str, Work], *, rounds: int, operations: int, unit: str) -> None:
    """Measure the CPU time of the variants and print it next to that of the first one.

    The first variant is measured twice under two names. The difference between the two is noise.

    Args:
        variants: Functions that do the given number of operations. The first one is the baseline.
        rounds: Measurements of each variant.
        operations: Operations in one measurement.
        unit: Name of one operation, in plural.
    """
    baseline = next(iter(variants))
    works = {**variants, f'{baseline} (control)': variants[baseline]}
    times = _measure(works, rounds, operations)

    sys.stdout.write('\n'.join([*_describe(times, baseline, operations, unit), '']))


def _describe(times: t.Dict[str, t.List[float]], baseline: str, operations: int, unit: str) -> t.Iterator[str]:
    yield f'Python {sys.version.split()[0]}, load average {os.getloadavg()[0]:.1f} on {os.cpu_count()} cores'
    yield f'Median CPU time of {operations} {unit}, and its ratio to {baseline!r} of the same round'

    ratios = {
        name: statistics.median(value / other for value, other in zip(values, times[baseline]))
        for name, values in times.items()
    }
    for name, values in times.items():
        median = statistics.median(values)
        speed, cost = operations / median, median / operations * 1e6
        yield f'  {name:<36} {speed:>12,.0f} {unit}/s {cost:>10.1f} us {ratios[name]:>7.2f}x'

    noise = abs(ratios[f'{baseline} (control)'] - 1)
    if noise > _MAX_NOISE:
        yield f'The control differs by {noise:.0%}: the machine is too busy for these numbers.'


def _measure(works: t.Mapping[str, Work], rounds: int, operations: int) -> t.Dict[str, t.List[float]]:
    rng = random.Random(1)  # noqa: S311
    times: t.Dict[str, t.List[float]] = {name: [] for name in works}

    for index in range(_WARM_UP_ROUNDS + rounds):
        for name in rng.sample(list(works), len(works)):
            gc.collect()
            started = time.process_time()
            works[name](operations)
            elapsed = time.process_time() - started
            if index >= _WARM_UP_ROUNDS:
                times[name].append(elapsed)

    return times
