import typing as t

from atproto_indexer import _schedule
from atproto_indexer._schedule import Delivery, Schedule


def deliver(position: int, did: t.Optional[str] = 'a', size: int = 0) -> Delivery[None]:
    return Delivery(position, did, None, size)


def test_one_account_has_one_ready_delivery_at_a_time() -> None:
    schedule: Schedule[None] = Schedule(10)
    first, second, other = deliver(1), deliver(2), deliver(3, 'b')
    for delivery in (first, second, other):
        schedule.add(delivery)

    assert schedule.take() is first
    assert schedule.take() is other
    assert not schedule.has_ready

    schedule.finish(first)
    assert schedule.take() is second


def test_cursor_stops_before_the_first_unfinished_delivery() -> None:
    schedule: Schedule[None] = Schedule(10)
    deliveries = [deliver(number, str(number)) for number in (1, 2, 3)]
    for delivery in deliveries:
        schedule.add(delivery)
        schedule.take()

    schedule.finish(deliveries[1])
    assert schedule.cursor == 0

    schedule.finish(deliveries[0])
    assert schedule.cursor == 2

    schedule.finish(deliveries[2])
    assert schedule.cursor == 3


def test_deliveries_with_nothing_to_handle_move_the_cursor() -> None:
    schedule: Schedule[None] = Schedule(10)
    schedule.add(deliver(1, None))
    assert schedule.cursor == 1

    pending = deliver(2)
    schedule.add(pending)
    schedule.add(deliver(3, None))
    assert schedule.cursor == 1

    schedule.finish(schedule.take())
    assert schedule.cursor == 3


def test_cursor_follows_the_order_of_arrival() -> None:
    schedule: Schedule[None] = Schedule(10)
    for position in (5, 900, 6):
        schedule.add(deliver(position))
        schedule.finish(schedule.take())

    assert schedule.cursor == 6


def test_first_delivery_comes_again_until_it_is_finished() -> None:
    schedule: Schedule[None] = Schedule(10)
    assert schedule.cursor is None

    schedule.add(deliver(5))
    assert schedule.cursor == 4


def test_loaded_cursor_stays_until_a_delivery_is_finished() -> None:
    schedule: Schedule[None] = Schedule(10)
    schedule.begin(9)
    schedule.add(deliver(5))
    assert schedule.cursor == 9

    schedule.finish(schedule.take())
    assert schedule.cursor == 5


def test_room_is_limited_by_number_and_size() -> None:
    schedule: Schedule[None] = Schedule(2)
    schedule.add(deliver(1))
    assert schedule.has_room
    schedule.add(deliver(2))
    assert not schedule.has_room

    schedule.finish(schedule.take())
    assert schedule.has_room

    schedule = Schedule(1000)
    schedule.add(deliver(1, size=_schedule._MAX_SIZE))
    assert not schedule.has_room


def test_finished_deliveries_behind_a_slow_one_are_limited() -> None:
    schedule: Schedule[None] = Schedule(1000)
    schedule.add(deliver(0, 'slow'))
    for position in range(1, _schedule._MAX_UNCONFIRMED):
        schedule.add(deliver(position, None))

    assert not schedule.has_room
