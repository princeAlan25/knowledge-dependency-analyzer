"""Marks, and the ambiguity in turning one into a mastery estimate.

The expansion is arithmetic and easy to check. The point of these tests is the thing that is
not obvious: a mark does not determine a posterior, and the code must not pretend otherwise.
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kda.domain import KnowledgeComponentId
from kda.features.learners.errors import InvalidMarkError
from kda.features.learners.marks import Mark, MarkBounds, expand, extremes


def kc(name: str = "adding_fractions") -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def bounds(score: int, out_of: int, low: float, high: float, assumed: float) -> MarkBounds:
    return MarkBounds(
        component="adding_fractions",
        score=score,
        out_of=out_of,
        lowest=low,
        highest=high,
        assumed=assumed,
    )


class TestValidation:
    def test_a_score_above_the_total_is_impossible(self) -> None:
        with pytest.raises(InvalidMarkError, match="impossible"):
            Mark(component=kc(), score=11, out_of=10)

    def test_a_negative_score_is_refused(self) -> None:
        with pytest.raises(InvalidMarkError):
            Mark(component=kc(), score=-1, out_of=10)

    def test_a_total_of_zero_is_refused(self) -> None:
        with pytest.raises(InvalidMarkError, match="between 1 and 100"):
            Mark(component=kc(), score=0, out_of=0)

    def test_an_absurd_total_is_refused(self) -> None:
        """A teacher entering 500 means something other than 500 questions on one concept."""
        with pytest.raises(InvalidMarkError, match="between 1 and 100"):
            Mark(component=kc(), score=1, out_of=500)


class TestExpansion:
    def test_produces_exactly_the_recorded_number_of_answers(self) -> None:
        assert len(expand(Mark(component=kc(), score=7, out_of=10))) == 10

    def test_produces_exactly_the_recorded_number_correct(self) -> None:
        assert sum(expand(Mark(component=kc(), score=7, out_of=10))) == 7

    def test_full_marks_are_all_correct(self) -> None:
        assert expand(Mark(component=kc(), score=5, out_of=5)) == (True,) * 5

    def test_no_marks_are_all_incorrect(self) -> None:
        assert expand(Mark(component=kc(), score=0, out_of=5)) == (False,) * 5

    def test_spreads_the_right_answers_rather_than_bunching_them(self) -> None:
        """Bunching at either end is the most optimistic or most pessimistic reading.

        BKT weighs later answers more heavily, so all-right-last would silently commit the
        system to the best case and all-right-first to the worst.
        """
        sequence = expand(Mark(component=kc(), score=5, out_of=10))

        assert sequence != (True,) * 5 + (False,) * 5
        assert sequence != (False,) * 5 + (True,) * 5
        # Evenly spread means no run of three the same in a half-and-half mark.
        assert not any(
            sequence[index] == sequence[index + 1] == sequence[index + 2]
            for index in range(len(sequence) - 2)
        )

    @given(
        score=st.integers(min_value=0, max_value=20),
        extra=st.integers(min_value=0, max_value=20),
    )
    def test_the_expansion_always_matches_the_mark(self, score: int, extra: int) -> None:
        mark = Mark(component=kc(), score=score, out_of=score + extra + 1)
        sequence = expand(mark)

        assert len(sequence) == mark.out_of
        assert sum(sequence) == mark.score


class TestBounds:
    def test_the_extremes_are_the_two_bunched_orderings(self) -> None:
        lowest, highest = extremes(Mark(component=kc(), score=3, out_of=5))

        assert lowest == (True, True, True, False, False)
        assert highest == (False, False, True, True, True)

    def test_a_middling_mark_is_flagged_as_too_ambiguous_to_act_on(self) -> None:
        """Five out of ten spans 0.18 to 0.98 on this system's mean parameters.

        That is the difference between a learner who has clearly not got it and one who
        clearly has, from the same mark, decided only by an order nobody recorded.
        """
        assert bounds(5, 10, low=0.175, high=0.983, assumed=0.562).too_ambiguous is True

    def test_a_high_mark_is_not_flagged_because_order_stops_mattering(self) -> None:
        """Seven of ten reaches the ceiling whichever way the answers fell."""
        assert bounds(7, 10, low=0.935, high=0.998, assumed=0.780).too_ambiguous is False

    def test_spread_is_the_distance_between_the_two_readings(self) -> None:
        assert bounds(5, 10, low=0.2, high=0.9, assumed=0.5).spread == pytest.approx(0.7)


def test_a_mark_reports_its_fraction() -> None:
    assert Mark(component=kc(), score=7, out_of=10).fraction == pytest.approx(0.7)
