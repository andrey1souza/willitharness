import pytest

from willitharness.counts import Counts


def test_a_rate_is_the_successes_over_the_runs():
    rate = Counts(3, 4).rate()
    assert rate == pytest.approx(0.75), f"3 of 4 must give 0.75, got {rate}"


def test_negative_successes_are_refused():
    with pytest.raises(AssertionError) as raised:
        Counts(-1, 5)
    assert "successes must be between 0 and runs" in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_successes_above_the_runs_are_refused():
    with pytest.raises(AssertionError) as raised:
        Counts(6, 5)
    assert "successes must be between 0 and runs" in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_the_rate_of_no_runs_is_refused_with_a_message_not_a_division_error():
    with pytest.raises(AssertionError) as raised:
        Counts(0, 0).rate()
    assert "a rate needs at least one run" in str(raised.value), f"unexpected message {str(raised.value)!r}"
