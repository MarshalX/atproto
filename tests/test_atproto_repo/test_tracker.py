import asyncio
import typing as t
from dataclasses import replace

import httpx
import pytest
from atproto_client import models
from atproto_core._effects import Sleep
from atproto_repo import CommitDiff, CreateRecord, DeleteRecord, RepoWriter, UpdateRecord
from atproto_repo.sync import (
    AccountEvent,
    IdentityEvent,
    MemorySyncState,
    RecordEvent,
    SQLiteSyncState,
    _fetch,
    _identity,
)
from atproto_repo.sync import _hosts as hosts
from atproto_repo.sync._queues import Unverified
from cryptography.hazmat.primitives.asymmetric import ec

from .repo_builder import (
    COLLECTION,
    DID,
    OTHER_SIGNING_KEY,
    PRIVATE_KEY,
    SIGNING_KEY,
    commit_event,
    post,
    sync_event,
)
from .tracker_harness import PDS, AsyncDriver, Driver, HandlerError, Scenario, SyncDriver, did_document

_TIME = '2026-12-05T00:00:00.000Z'


class Repo:
    """A repository on its host."""

    def __init__(self) -> None:
        self.writer = RepoWriter(DID, PRIVATE_KEY)

    def create(self, rkey: str, text: str = '') -> CommitDiff:
        return self.writer.apply([CreateRecord(COLLECTION, rkey, post(text or rkey))])

    def update(self, rkey: str, text: str) -> CommitDiff:
        return self.writer.apply([UpdateRecord(COLLECTION, rkey, post(text))])

    def delete(self, rkey: str) -> CommitDiff:
        return self.writer.apply([DeleteRecord(COLLECTION, rkey)])

    def respond(self) -> httpx.Response:
        return httpx.Response(200, content=self.writer.export())


def identity(did: str = DID) -> 'models.ComAtprotoSyncSubscribeRepos.Identity':
    return models.ComAtprotoSyncSubscribeRepos.Identity(did=did, seq=1, time=_TIME, handle='alice.test')


def account(active: bool, status: t.Optional[str] = None) -> 'models.ComAtprotoSyncSubscribeRepos.Account':
    return models.ComAtprotoSyncSubscribeRepos.Account(did=DID, seq=1, time=_TIME, active=active, status=status)


def summary(changes: t.Sequence[t.Any]) -> t.List[t.Tuple[str, str, bool]]:
    assert all(isinstance(change, RecordEvent) for change in changes)
    return [(change.action, change.rkey, change.live) for change in changes]


@pytest.fixture(params=['sync', 'async'])
def scenario(request: pytest.FixtureRequest) -> t.Iterator[Scenario]:
    scenario = Scenario(SyncDriver if request.param == 'sync' else AsyncDriver)
    yield scenario
    scenario.close()


@pytest.fixture
def repo(scenario: Scenario) -> Repo:
    repo = Repo()
    scenario.world.respond = repo.respond
    return repo


def test_commit_that_continues_the_state_is_applied(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    (created,) = driver.track(commit_event(repo.create('b', 'hello')))
    (updated,) = driver.track(commit_event(repo.update('b', 'bye')))
    (deleted,) = driver.track(commit_event(repo.delete('b')))

    assert isinstance(created, RecordEvent)
    assert created.uri == f'at://{DID}/{COLLECTION}/b'
    assert created.record == post('hello')
    assert created.live
    assert created.inductive
    assert summary([updated, deleted]) == [('update', 'b', True), ('delete', 'b', True)]

    commit = repo.writer.commit
    assert commit is not None
    state = scenario.get_state()
    assert (state.rev, state.data, state.synchronized) == (commit.rev, str(commit.data), True)
    assert scenario.state.get_records(DID).keys() == {f'{COLLECTION}/a'}
    assert driver.stats.applied == 4
    assert driver.stats.unverified == 0


def test_replay_is_dropped(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    events = [commit_event(repo.create('a')), commit_event(repo.create('b'))]
    for event in events:
        driver.track(event)

    assert [driver.track(event) for event in events] == [[], []]
    assert driver.stats.replayed == 2
    assert scenario.get_state().synchronized


def test_commit_after_a_gap_leads_to_a_fetch(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    driver.track(commit_event(repo.create('b')))

    repo.delete('a')
    repo.update('b', 'new')
    after_gap = commit_event(repo.create('c'))

    assert driver.track(after_gap) == []
    assert driver.get_due() == [DID]
    assert driver.stats.desynchronized == 1

    changes = driver.synchronize()

    assert summary(changes) == [('delete', 'a', False), ('update', 'b', False), ('create', 'c', False)]
    assert driver.get_due() == []
    assert scenario.get_state().synchronized
    assert summary(driver.track(commit_event(repo.create('d')))) == [('create', 'd', True)]


@pytest.mark.parametrize('field', ['since', 'prev_data'])
def test_both_links_to_the_previous_state_are_checked(field: str, scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    state = scenario.get_state()
    stale = replace(state, rev='3kaaaaaaaaa23') if field == 'since' else replace(state, data='bafyother')
    scenario.state.save(stale, {})

    assert driver.track(commit_event(repo.create('b'))) == []
    assert driver.get_due() == [DID]


def test_unknown_repository_is_followed_from_the_event_on(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    repo.create('a')

    assert summary(driver.track(commit_event(repo.create('b')))) == [('create', 'b', True)]
    assert scenario.get_state().synchronized
    assert scenario.world.requests == []


def test_unknown_repository_is_backfilled_first(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')

    assert driver.track(commit_event(repo.create('b'))) == []
    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'a', False), ('create', 'b', False)]
    assert str(scenario.world.requests[0].url) == f'{PDS}/xrpc/com.atproto.sync.getRepo?did={DID.replace(":", "%3A")}'


def test_new_repository_needs_no_backfill(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')

    assert summary(driver.track(commit_event(repo.create('a')))) == [('create', 'a', True)]
    assert driver.get_due() == []


def test_commit_without_since_on_an_older_tree_is_backfilled(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')

    assert driver.track(commit_event(repo.create('b'), since=None)) == []
    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'a', False), ('create', 'b', False)]


def test_sync_event_with_the_same_tree_advances_the_revision(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    unchanged = repo.writer.apply([])

    assert driver.track(sync_event(unchanged)) == []
    assert scenario.get_state().rev == unchanged.commit.rev
    assert scenario.get_state().synchronized


def test_sync_event_with_another_tree_leads_to_a_fetch(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    assert driver.track(sync_event(repo.create('b'))) == []
    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'b', False)]


def test_identity_event_drops_the_cached_document(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    driver.track(commit_event(repo.create('b')))
    assert len(scenario.world.lookups) == 1

    assert driver.track(identity()) == [IdentityEvent(DID, 'alice.test')]
    driver.track(commit_event(repo.create('c')))
    assert len(scenario.world.lookups) == 2


def test_inactive_account_is_not_followed_until_it_returns(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    known = commit_event(repo.create('a'))
    driver.track(known)

    assert driver.track(account(False, 'deactivated')) == [AccountEvent(DID, active=False, status='deactivated')]
    assert driver.track(known) == []
    assert driver.synchronize() == []
    assert driver.get_due() == []
    assert scenario.world.requests == []

    assert driver.track(account(True)) == [AccountEvent(DID, active=True)]
    repo.create('b')
    assert driver.track(commit_event(repo.create('c'))) == []
    assert summary(driver.synchronize()) == [('create', 'b', False), ('create', 'c', False)]


@pytest.fixture
def doubt(scenario: Scenario, repo: Repo) -> Driver:
    """The event of the return of an account is missed, and it goes on."""
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    driver.track(account(False, 'deactivated'))
    assert driver.track(commit_event(repo.create('b'))) == []
    assert driver.get_due() == [DID]
    assert driver.count_waiting() == {'status': 1}
    return driver


def test_account_whose_return_was_missed_is_followed_again(scenario: Scenario, repo: Repo, doubt: Driver) -> None:
    returned, *records = doubt.synchronize()

    assert returned == AccountEvent(DID, active=True)
    assert summary(records) == [('create', 'b', False)]
    assert summary(doubt.track(commit_event(repo.create('c')))) == [('create', 'c', True)]


def test_host_decides_whether_an_account_is_back(scenario: Scenario, repo: Repo, doubt: Driver) -> None:
    respond = scenario.world.respond
    scenario.world.respond = lambda: httpx.Response(400, json={'error': 'RepoDeactivated'})
    assert doubt.synchronize() == [AccountEvent(DID, active=False, status='deactivated')]
    assert doubt.count_waiting() == {}

    doubt.track(commit_event(repo.create('c')))
    scenario.world.respond = lambda: httpx.Response(400, json={'error': 'InvalidRequest'})
    assert doubt.synchronize() == []
    assert doubt.count_waiting() == {'status': 1}

    scenario.world.respond = respond
    assert doubt.synchronize()[0] == AccountEvent(DID, active=True)


def test_account_that_its_host_does_not_have_is_deleted(scenario: Scenario, doubt: Driver) -> None:
    scenario.world.respond = lambda: httpx.Response(404, json={'error': 'RepoNotFound'})

    assert doubt.synchronize() == [AccountEvent(DID, active=False, status='deleted')]
    assert scenario.state.get_records(DID) == {}
    assert doubt.count_waiting() == {}


def test_return_that_comes_late_is_told_once(doubt: Driver) -> None:
    assert doubt.track(account(True)) == [AccountEvent(DID, active=True)]
    assert doubt.count_waiting() == {'gap': 1}
    assert summary(doubt.synchronize()) == [('create', 'b', False)]


def test_only_a_verified_commit_raises_doubts_about_the_status(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    driver.track(account(False, 'deactivated'))
    event = commit_event(repo.create('b'))

    driver.track(event.model_copy(update={'blocks': b''}))
    scenario.world.documents[DID] = did_document(DID, OTHER_SIGNING_KEY)
    driver.track(identity())
    driver.track(event)
    scenario.world.is_directory_down = True
    driver.track(identity())
    driver.track(event)

    assert scenario.get_state().inactive == 'deactivated'
    assert driver.count_waiting() == {}


def test_repository_can_be_added_before_its_first_event(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')
    driver.add(DID)

    assert driver.tracker.on_unknown == 'backfill'
    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'a', False)]

    driver.add(DID)
    assert driver.get_due() == []


def test_busy_host_is_known_without_another_lookup(
    scenario: Scenario, repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_identity, '_REFRESH_INTERVAL', 0)
    pauses: t.List[float] = []

    def pause(seconds: float) -> Sleep:
        pauses.append(seconds)
        return Sleep(0)

    monkeypatch.setattr(_fetch, 'Sleep', pause)
    repo.create('a')
    driver = scenario.start(max_per_host=1)
    hosts = driver.tracker._flows._fetcher._hosts
    assert not hosts.enter(PDS)

    for _ in range(3):
        assert driver.synchronize() == []

    assert pauses == [_fetch._BUSY_PAUSE] * 3
    assert len(scenario.world.lookups) == 1
    assert scenario.world.requests == []

    hosts.leave(PDS)
    assert summary(driver.synchronize()) == [('create', 'a', False)]


def test_account_that_moved_is_fetched_from_its_new_host(
    scenario: Scenario, repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_identity, '_REFRESH_INTERVAL', 0)
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    repo.create('b')
    driver.track(commit_event(repo.create('c')))
    scenario.world.documents[DID] = did_document(DID, pds='https://new.example.com')

    assert driver.synchronize() == []
    assert scenario.world.requests == []
    assert summary(driver.synchronize()) == [('create', 'b', False), ('create', 'c', False)]
    assert scenario.world.requests[0].url.host == 'new.example.com'


def test_waiting_events_have_limits() -> None:
    def event(size: int) -> t.Any:
        return models.ComAtprotoSyncSubscribeRepos.Sync.model_construct(blocks=b'x' * size)

    waiting = Unverified(max_size=10, max_total_size=15)
    assert waiting.add('a', event(10))
    assert not waiting.add('b', event(11))
    assert waiting.add('b', event(5))
    assert not waiting.add('c', event(1))
    assert waiting.dids == ['a', 'b']

    assert not waiting.add('a', event(1))
    assert waiting.dids == ['b']
    assert waiting.add('c', event(10))


def test_deleted_account_starts_over_when_it_returns(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    driver.track(account(False, 'deleted'))
    assert scenario.state.get_records(DID) == {}
    assert driver.get_due() == []

    driver.track(account(True))
    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'a', False)]


@pytest.mark.parametrize('status', ['throttled', 'desynchronized'])
def test_trouble_of_the_relay_does_not_stop_an_account(status: str, scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    assert driver.track(account(False, status)) == []
    assert summary(driver.track(commit_event(repo.create('b')))) == [('create', 'b', True)]


def test_info_message_has_no_changes(scenario: Scenario) -> None:
    assert scenario.start().track(models.ComAtprotoSyncSubscribeRepos.Info(name='OutdatedCursor')) == []


def test_state_does_not_advance_when_the_handler_fails(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    event = commit_event(repo.create('b'))

    with pytest.raises(HandlerError):
        driver.track(event, fail=True)

    assert summary(driver.track(event)) == [('create', 'b', True)]
    assert driver.stats.applied == 2


def test_failed_handler_of_a_fetched_repository_gets_the_changes_again(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')

    with pytest.raises(HandlerError):
        driver.synchronize(fail=True)

    assert driver.get_due() == [DID]
    assert summary(driver.synchronize()) == [('create', 'a', False)]


def test_restart_during_a_fetch_fetches_again(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')
    with pytest.raises(HandlerError):
        driver.synchronize(fail=True)

    restarted = scenario.start(on_unknown='backfill')

    assert restarted.get_due() == [DID]
    assert summary(restarted.synchronize()) == [('create', 'a', False)]


def test_events_that_arrive_during_the_fetch_follow_it(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    first = commit_event(repo.create('a'))
    exported = repo.respond()
    scenario.world.respond = lambda: exported
    scenario.world.arrivals = [[first, commit_event(repo.create('b')), commit_event(repo.update('a', 'new'))]]

    changes = driver.synchronize()

    assert summary(changes) == [('create', 'a', False), ('create', 'b', True), ('update', 'a', True)]
    assert driver.stats.queued == 3
    commit = repo.writer.commit
    assert commit is not None
    assert scenario.get_state().rev == commit.rev
    assert driver.get_due() == []


def test_gap_among_the_waiting_events_is_retried_later(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')
    exported = repo.respond()
    scenario.world.respond = lambda: exported
    repo.create('b')
    scenario.world.arrivals = [[commit_event(repo.create('c'))]]

    assert summary(driver.synchronize()) == [('create', 'a', False)]

    state = scenario.get_state()
    assert not state.synchronized
    assert state.attempts == 1
    assert driver.get_due() == []


def test_fetch_starts_over_when_too_many_events_arrive(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill', max_queue_size=1)
    repo.create('a')
    scenario.world.arrivals = [[commit_event(repo.create('b'))]]

    assert summary(driver.synchronize()) == [('create', 'a', False), ('create', 'b', False)]
    assert len(scenario.world.requests) == 2


def test_fetch_gives_up_when_events_never_stop(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill', max_queue_size=1)
    scenario.world.arrivals = [[commit_event(repo.create(rkey))] for rkey in 'abcd']

    assert driver.synchronize() == []
    assert len(scenario.world.requests) == 3
    assert scenario.get_state().attempts == 1


def test_account_that_leaves_during_the_fetch_is_left_alone(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    repo.create('a')
    scenario.world.arrivals = [[account(False, 'takendown')]]

    assert driver.synchronize() == []
    assert scenario.get_state().inactive == 'takendown'


def test_rotated_key_is_looked_up_once(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    scenario.world.documents[DID] = did_document(DID, OTHER_SIGNING_KEY)
    first, second = commit_event(repo.create('a')), commit_event(repo.create('b'))

    assert driver.track(first) == []
    assert driver.track(second) == []
    assert len(scenario.world.lookups) == 2
    assert driver.stats.rejected == 2
    assert scenario.state.get(DID) is None

    scenario.world.documents[DID] = did_document(DID, SIGNING_KEY)
    driver.track(identity())
    assert summary(driver.track(second)) == [('create', 'b', True)]


def test_new_key_is_used_after_a_rotation(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    scenario.world.next_documents = [did_document(DID, OTHER_SIGNING_KEY)]

    assert summary(driver.track(commit_event(repo.create('a')))) == [('create', 'a', True)]


def test_event_with_a_wrong_signature_does_not_desynchronize(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))
    forged = RepoWriter(DID, _other_key())
    forged.apply([CreateRecord(COLLECTION, 'z', post('forged'))])

    assert driver.track(commit_event(forged.apply([CreateRecord(COLLECTION, 'y', post('forged'))]))) == []
    assert scenario.get_state().synchronized
    assert summary(driver.track(commit_event(repo.create('b')))) == [('create', 'b', True)]


def _other_key() -> t.Any:
    from cryptography.hazmat.primitives.asymmetric import ec

    return ec.derive_private_key(99, ec.SECP256K1())


def test_invalid_event_of_a_known_repository_leads_to_a_fetch(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    assert driver.track(commit_event(repo.create('b'), ops=[])) == []
    assert driver.stats.rejected == 1
    assert summary(driver.synchronize()) == [('create', 'b', False)]


def test_strict_policy_fetches_what_it_can_not_check(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('a')))

    assert driver.track(commit_event(repo.create('b'), prev_data=None)) == []
    assert driver.stats.unverified == 0
    assert driver.get_due() == [DID]


def test_lenient_policy_counts_what_it_can_not_check(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(policy='lenient')
    driver.track(commit_event(repo.create('a')))

    (change,) = driver.track(commit_event(repo.create('b'), prev_data=None))

    assert isinstance(change, RecordEvent)
    assert not change.inductive
    assert driver.stats.unverified == 1
    assert driver.stats.applied == 2


def test_lenient_policy_still_finds_gaps(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(policy='lenient')
    driver.track(commit_event(repo.create('a')))
    repo.create('b')

    assert driver.track(commit_event(repo.create('c'), prev_data=None)) == []
    assert driver.get_due() == [DID]


@pytest.mark.parametrize('status', [429, 500, 503])
def test_failing_host_is_left_alone_for_a_while(
    status: int, scenario: Scenario, repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = scenario.start()
    other = 'did:plc:aaaaaaaaaaaaaaaaaaaaaaaa'
    scenario.world.documents[other] = did_document(other)
    scenario.world.respond = lambda: httpx.Response(status, headers={'retry-after': '600'})

    assert driver.synchronize() == []
    assert driver.synchronize(other) == []
    assert len(scenario.world.requests) == 1
    assert scenario.get_state().attempts == 1
    waiting = scenario.get_state(other)
    assert waiting.attempts == 0
    assert waiting.retry_at > hosts.time.time() + 500

    now = hosts.time.time()
    monkeypatch.setattr(hosts.time, 'time', lambda: now + 700)
    repo.create('a')
    scenario.world.respond = repo.respond
    assert summary(driver.synchronize()) == [('create', 'a', False)]


def test_unreachable_host_is_a_failure_of_the_host(scenario: Scenario) -> None:
    driver = scenario.start()

    def fail() -> httpx.Response:
        raise httpx.ConnectError('refused')

    scenario.world.respond = fail

    assert driver.synchronize() == []
    assert driver.synchronize() == []
    assert len(scenario.world.requests) == 1
    assert driver.stats.failed == 1


def test_repository_over_the_limit_does_not_block_its_host(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(max_repo_size=100)
    repo.create('a')

    assert driver.synchronize() == []
    assert 'larger than 100 bytes' in (scenario.get_state().error or '')
    assert driver.synchronize() == []
    assert len(scenario.world.requests) == 2


@pytest.mark.parametrize(
    ('error', 'status'),
    [('RepoTakendown', 'takendown'), ('RepoSuspended', 'suspended'), ('RepoDeactivated', 'deactivated')],
)
def test_host_tells_that_the_account_is_inactive(error: str, status: str, scenario: Scenario) -> None:
    driver = scenario.start()
    scenario.world.respond = lambda: httpx.Response(400, json={'error': error})

    assert driver.synchronize() == [AccountEvent(DID, active=False, status=status)]
    assert driver.get_due() == []

    driver.track(account(True))
    assert driver.get_due() == [DID]


@pytest.mark.parametrize('content', [b'', b'not a car', b'{"error": 1}'], ids=['empty', 'garbage', 'json'])
def test_malformed_repository_is_a_failure(content: bytes, scenario: Scenario) -> None:
    driver = scenario.start()
    scenario.world.respond = lambda: httpx.Response(200, content=content)

    assert driver.synchronize() == []
    assert scenario.get_state().attempts == 1


def test_repository_of_another_signer_is_a_failure(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    repo.create('a')
    scenario.world.documents[DID] = did_document(DID, OTHER_SIGNING_KEY)

    assert driver.synchronize() == []
    assert not scenario.get_state().synchronized


def test_older_repository_than_the_known_one_is_a_failure(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    repo.create('a')
    exported = repo.respond()
    driver.track(commit_event(repo.create('b')))
    scenario.world.respond = lambda: exported

    assert driver.synchronize() == []
    assert 'older than' in (scenario.get_state().error or '')


@pytest.mark.parametrize('pds', ['https://127.0.0.1', 'http://pds.example.com', 'https://pds.internal', 'nonsense'])
def test_private_host_is_not_requested(pds: str, scenario: Scenario) -> None:
    driver = scenario.start()
    scenario.world.documents[DID] = did_document(DID, pds=pds)

    assert driver.synchronize() == []
    assert scenario.world.requests == []
    assert scenario.get_state().attempts == 1


def test_unresolvable_identity_does_not_stop_the_stream(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(on_unknown='backfill')
    scenario.world.documents.clear()

    assert driver.track(commit_event(repo.create('a'))) == []
    assert driver.stats.rejected == 1
    assert driver.get_due() == [DID]
    assert driver.synchronize() == []


def test_state_survives_a_restart(scenario: Scenario, repo: Repo, tmp_path: t.Any) -> None:
    scenario.state = SQLiteSyncState(tmp_path / 'sync.db')
    scenario.start().track(commit_event(repo.create('a')))
    repo.create('b')
    after_gap = commit_event(repo.create('c'))

    restarted = scenario.start()
    assert restarted.track(after_gap) == []
    assert summary(restarted.synchronize()) == [('create', 'b', False), ('create', 'c', False)]


def test_memory_is_the_default_state() -> None:
    from atproto_repo.sync import AsyncRepoTracker, RepoTracker

    for tracker in (RepoTracker(), AsyncRepoTracker()):
        assert isinstance(tracker._flows._store, MemorySyncState)


def test_malformed_redirect_is_a_failure_of_the_host(scenario: Scenario) -> None:
    driver = scenario.start()
    scenario.world.respond = lambda: httpx.Response(302, headers={'location': 'https://xn--/'})

    assert driver.synchronize() == []
    assert scenario.get_state().attempts == 1
    assert driver.synchronize() == []
    assert len(scenario.world.requests) == 1


@pytest.fixture
def outage(scenario: Scenario, repo: Repo, monkeypatch: pytest.MonkeyPatch) -> t.Iterator[t.Callable[[], None]]:
    """Follow a repository whose key is not cached while the directory is down. Call to end it and pass the time."""
    scenario.start().track(commit_event(repo.create('a')))
    scenario.world.is_directory_down = True

    def end() -> None:
        now = hosts.time.time()
        scenario.world.is_directory_down = False
        monkeypatch.setattr(hosts.time, 'time', lambda: now + 3600)

    yield end


def test_events_wait_for_the_directory_and_need_no_fetch(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    assert driver.track(commit_event(repo.create('b'))) == []
    assert driver.track(commit_event(repo.update('b', 'new'))) == []
    assert driver.track(commit_event(repo.delete('a'))) == []
    assert len(scenario.world.lookups) == 2
    assert not scenario.get_state().synchronized
    assert driver.get_due() == []

    outage()

    assert driver.get_due() == [DID]
    changes = driver.synchronize()
    assert summary(changes) == [('create', 'b', True), ('update', 'b', True), ('delete', 'a', True)]
    assert scenario.world.requests == []
    assert driver.get_due() == []
    assert driver.stats.desynchronized == 0
    assert summary(driver.track(commit_event(repo.create('c')))) == [('create', 'c', True)]


def test_first_events_of_a_repository_wait_for_the_directory(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    scenario.world.is_directory_down = True
    assert driver.track(commit_event(repo.create('a'))) == []
    assert driver.track(commit_event(repo.create('b'))) == []
    assert driver.stats.queued == 2

    scenario.world.is_directory_down = False
    assert summary(driver.synchronize()) == [('create', 'a', True), ('create', 'b', True)]
    assert scenario.world.requests == []
    assert summary(driver.track(commit_event(repo.create('c')))) == [('create', 'c', True)]


def test_forged_first_event_during_an_outage_leads_to_no_fetch(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start()
    scenario.world.is_directory_down = True
    forged = commit_event(RepoWriter(DID, ec.derive_private_key(7, ec.SECP256K1())).apply([]))
    assert driver.track(forged) == []

    scenario.world.is_directory_down = False
    assert driver.synchronize() == []
    assert driver.stats.rejected == 1
    assert driver.get_due() == []
    assert summary(driver.track(commit_event(repo.create('a')))) == [('create', 'a', True)]
    assert scenario.world.requests == []


@pytest.mark.parametrize('is_full', [True, False], ids=['no room', 'no such account'])
def test_first_event_that_can_not_wait_is_rejected(scenario: Scenario, repo: Repo, is_full: bool) -> None:
    driver = scenario.start(max_queue_size=1 if is_full else 1_000_000)
    scenario.world.is_directory_down = is_full
    scenario.world.documents.clear()

    assert driver.track(commit_event(repo.create('a'))) == []
    assert driver.stats.rejected == 1
    assert scenario.state.get(DID) is None


def test_directory_that_stays_down_is_asked_less_and_less(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('b')))

    assert driver.synchronize() == []
    assert scenario.get_state().attempts == 2
    assert scenario.world.requests == []

    outage()
    assert summary(driver.synchronize()) == [('create', 'b', True)]


def test_gap_during_an_outage_of_the_directory_leads_to_a_fetch(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('b')))
    repo.create('c')
    driver.track(commit_event(repo.create('d')))
    outage()

    assert summary(driver.synchronize()) == [(('create'), rkey, False) for rkey in 'bcd']
    assert len(scenario.world.requests) == 1


def test_too_many_events_during_an_outage_lead_to_a_fetch(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start(max_queue_size=1)
    driver.track(commit_event(repo.create('b')))
    outage()

    assert summary(driver.synchronize()) == [('create', 'b', False)]
    assert len(scenario.world.requests) == 1


def test_failed_handler_after_an_outage_gets_the_changes_again(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('b')))
    outage()

    with pytest.raises(HandlerError):
        driver.synchronize(fail=True)

    assert summary(driver.synchronize()) == [('create', 'b', True)]
    assert scenario.world.requests == []


def test_forged_event_during_an_outage_is_passed_over(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    forged = RepoWriter(DID, _other_key())
    driver.track(commit_event(forged.apply([CreateRecord(COLLECTION, 'z', post('forged'))])))
    driver.track(commit_event(repo.create('b')))
    outage()

    assert summary(driver.synchronize()) == [('create', 'b', True)]
    assert driver.stats.rejected == 1
    assert scenario.world.requests == []


def test_restart_during_an_outage_leads_to_a_fetch(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    scenario.start().track(commit_event(repo.create('b')))
    outage()

    assert summary(scenario.start().synchronize()) == [('create', 'b', False)]


def test_waiting_for_a_key_is_apart_from_downloads(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None]
) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('b')))
    assert driver.count_waiting() == {'key': 1}
    assert driver.get_due('key') == []

    outage()
    assert driver.get_due('key') == [DID]
    assert driver.get_due('download') == []
    assert summary(driver.synchronize(download=False)) == [('create', 'b', True)]
    assert driver.count_waiting() == {}
    assert driver.synchronize(download=False) == []
    assert scenario.get_state().synchronized
    assert scenario.world.requests == []


@pytest.mark.parametrize('is_full', [False, True], ids=['room', 'no room'])
def test_event_without_a_key_during_a_lookup_waits_too(
    scenario: Scenario, repo: Repo, outage: t.Callable[[], None], is_full: bool
) -> None:
    first, second = commit_event(repo.create('b')), commit_event(repo.create('c'))
    driver = scenario.start(max_queue_size=len(first.blocks) if is_full else 1_000_000)
    driver.track(first)
    scenario.world.lookup_arrivals = [[second]]
    assert driver.synchronize(download=False) == []
    assert driver.count_waiting() == ({'gap': 1} if is_full else {'key': 1})

    outage()
    assert summary(driver.synchronize()) == [('create', rkey, not is_full) for rkey in 'bc']
    assert len(scenario.world.requests) == is_full


def test_key_shows_that_a_download_is_needed(scenario: Scenario, repo: Repo, outage: t.Callable[[], None]) -> None:
    driver = scenario.start()
    driver.track(commit_event(repo.create('b')))
    repo.create('c')
    driver.track(commit_event(repo.create('d')))
    outage()

    assert driver.synchronize(download=False) == []
    assert scenario.world.requests == []
    assert driver.count_waiting() == {'gap': 1}
    assert driver.get_due('key') == []
    assert driver.get_due('download') == [DID]
    assert summary(driver.synchronize()) == [('create', rkey, False) for rkey in 'bcd']


def test_event_without_a_key_during_a_download_leads_to_another_one(
    scenario: Scenario, repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = scenario.start()
    repo.create('a')
    exported = repo.respond()
    identity = models.ComAtprotoSyncSubscribeRepos.Identity(did=DID, seq=1, time='2026-12-05T00:00:00.000Z')
    scenario.world.arrivals = [[identity, commit_event(repo.create('b'))]]

    def respond() -> httpx.Response:
        is_first = len(scenario.world.requests) == 1
        scenario.world.is_directory_down = False
        return exported if is_first else repo.respond()

    look_up = scenario.world.look_up

    def look_up_once(did: str) -> t.Any:
        document = look_up(did)
        scenario.world.is_directory_down = True
        return document

    monkeypatch.setattr(scenario.world, 'look_up', look_up_once)
    scenario.world.respond = respond

    assert summary(driver.synchronize()) == [('create', 'a', False), ('create', 'b', False)]
    assert len(scenario.world.requests) == 2
    assert driver.stats.rejected == 1
    assert driver.count_waiting() == {}


def test_reasons_of_failures_are_counted(scenario: Scenario, repo: Repo) -> None:
    driver = scenario.start(max_repo_size=1000)
    dids = [f'did:plc:{name * 24}' for name in 'abcd']
    for number, did in enumerate(dids):
        scenario.world.documents[did] = did_document(did, pds=f'https://pds{number}.example.com')

    del scenario.world.documents[dids[0]]
    driver.synchronize(dids[0])
    scenario.world.respond = lambda: httpx.Response(503)
    driver.synchronize(dids[1])
    scenario.world.respond = lambda: httpx.Response(200, content=b'0' * 2000)
    driver.synchronize(dids[2])
    scenario.world.respond = lambda: httpx.Response(200, content=b'garbage')
    driver.synchronize(dids[3])

    assert driver.count_waiting() == {'key': 1, 'host': 1, 'too_large': 1, 'invalid': 1}


class _Interruption:
    """Cancels one of the calls of storage, directory and host."""

    def __init__(self, scenario: Scenario, number: int) -> None:
        self.remaining = number
        for target, name in (
            (scenario.state, 'get'),
            (scenario.state, 'save'),
            (scenario.state, 'get_records'),
            (scenario.world, 'look_up'),
            (scenario.world, 'answer'),
        ):
            setattr(target, name, self._wrap(getattr(target, name)))

    def _wrap(self, function: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
        def call(*args: t.Any) -> t.Any:
            self.remaining -= 1
            if self.remaining == 0:
                raise asyncio.CancelledError

            return function(*args)

        return call


_ACTIONS: t.Dict[str, t.Callable[[Driver, Repo], object]] = {
    'track': lambda driver, repo: driver.track(commit_event(repo.create('new'))),
    'delete': lambda driver, _: driver.track(account(False, 'deleted')),
    'add': lambda driver, _: driver.add('did:plc:new'),
    'key': lambda driver, _: driver.synchronize(download=False),
    'download': lambda driver, _: driver.synchronize(),
}


@pytest.mark.parametrize('has_gap', [False, True], ids=['complete', 'gap'])
@pytest.mark.parametrize('action', _ACTIONS)
@pytest.mark.parametrize('driver_type', [SyncDriver, AsyncDriver])
def test_an_interruption_leaves_no_lock(driver_type: t.Type[Driver], action: str, has_gap: bool) -> None:
    number, is_interrupted = 0, True
    while is_interrupted:
        number += 1
        scenario, repo = Scenario(driver_type), Repo()
        scenario.world.respond = repo.respond
        scenario.world.is_directory_down = True
        driver = scenario.start()
        driver.track(commit_event(repo.create('a')))
        if has_gap:
            repo.create('b')
            driver.track(commit_event(repo.create('c')))

        scenario.world.is_directory_down = False
        interruption = _Interruption(scenario, number)
        try:
            _ACTIONS[action](driver, repo)
        except asyncio.CancelledError:
            assert not driver.tracker._flows._locks
            assert not driver.tracker._flows._queues

        is_interrupted = interruption.remaining <= 0
        scenario.close()

    assert number > 1
