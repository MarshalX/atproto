"""Firehose events that one core verifies per second.

    poetry run python -m tests.benchmarks.bench_verify_commit

The baseline is the check of the signature alone, which nobody who verifies commits can avoid.
"""

import typing as t

from atproto_repo import CreateRecord, RepoWriter, verify_commit

from tests.benchmarks.interleaved import Work, build_parser, compare
from tests.test_atproto_repo.repo_builder import COLLECTION, DID, PRIVATE_KEY, SIGNING_KEY, commit_event, post

_EVENTS: t.Final = 50


def _create_events(records: int, writes: int) -> t.List[t.Any]:
    """Create commits to a repository of the given size, each with the given number of new records."""
    writer = RepoWriter(DID, PRIVATE_KEY)
    for start in range(0, records, 200):
        keys = range(start, min(start + 200, records))
        writer.apply([CreateRecord(COLLECTION, f'3j{key:08}', post(f'Post {key}')) for key in keys])

    events: t.List[t.Any] = []
    for index in range(_EVENTS):
        keys = [f'3k{index * writes + offset:08}' for offset in range(writes)]
        events.append(commit_event(writer.apply([CreateRecord(COLLECTION, key, post(key)) for key in keys])))

    return events


def _verify_all(events: t.Sequence[t.Any]) -> Work:
    def work(count: int) -> None:
        for index in range(count):
            verify_commit(events[index % len(events)], SIGNING_KEY)

    return work


def _verify_signatures(events: t.Sequence[t.Any]) -> Work:
    commits = [verify_commit(event, SIGNING_KEY).commit for event in events]

    def work(count: int) -> None:
        for index in range(count):
            commits[index % len(commits)].verify(SIGNING_KEY)

    return work


def main() -> None:
    options = build_parser(__doc__, rounds=15, operations=500).parse_args()

    single = _create_events(5_000, 1)
    works = {
        'signature only': _verify_signatures(single),
        'repository of 100 records': _verify_all(_create_events(100, 1)),
        'repository of 5,000 records': _verify_all(single),
        '5,000 records, 10 writes at once': _verify_all(_create_events(5_000, 10)),
    }
    compare(works, rounds=options.rounds, operations=options.operations, unit='events')


if __name__ == '__main__':
    main()
