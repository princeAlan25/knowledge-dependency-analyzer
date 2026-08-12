"""The adapter, and the guarantees the whole feature rests on.

Two of these matter more than the rest: that every figure reaches the model as settled fact,
and that an unreachable gateway is an ordinary outcome rather than a fault. The first is what
keeps a language model out of the measurement; the second is what keeps a defence running when
nobody started OmniRoute.
"""

import json
from datetime import UTC, datetime

import httpx
import pytest

from kda.features.explanations.errors import (
    EmptyExplanationError,
    ExplainerUnavailableError,
)
from kda.features.explanations.explainer import LanguageModelExplainer
from kda.features.explanations.explanation import (
    SYSTEM_PROMPT,
    ExplanationRequest,
    Topic,
    render_prompt,
)

WHEN = datetime(2026, 8, 8, tzinfo=UTC)


def answering(text: str, *, model: str = "auto/cheap", status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(
            status,
            json={"model": model, "choices": [{"message": {"content": text}}]},
        )

    return httpx.Client(base_url="http://gateway/v1", transport=httpx.MockTransport(handler))


def capturing(sent: list[dict[str, object]]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "A sentence."}}]})

    return httpx.Client(base_url="http://gateway/v1", transport=httpx.MockTransport(handler))


def explainer(client: httpx.Client, model: str = "auto/cheap") -> LanguageModelExplainer:
    return LanguageModelExplainer(client=client, model=model, now=lambda: WHEN)


def request(**facts: str) -> ExplanationRequest:
    return ExplanationRequest(topic=Topic.TRACE_STEP, facts=facts or {"posterior": "0.53"})


class TestWhatReachesTheModel:
    def test_every_figure_is_sent_as_already_computed(self) -> None:
        """The guarantee the feature exists to keep: the model is told, never asked."""
        sent: list[dict[str, object]] = []
        explainer(capturing(sent)).explain(request(posterior="0.53", concept="adding_fractions"))

        messages = sent[0]["messages"]
        assert isinstance(messages, list)
        user = messages[1]["content"]

        assert "already computed" in user
        assert "posterior: 0.53" in user
        assert "concept: adding_fractions" in user

    def test_the_system_prompt_forbids_inventing_or_changing_a_number(self) -> None:
        assert "Never recompute" in SYSTEM_PROMPT
        assert "Never state a number that you were not given" in SYSTEM_PROMPT

    def test_the_system_prompt_forbids_speculating_about_the_learner(self) -> None:
        """A model given a low posterior must not reach for a reason the data cannot support."""
        assert "Do not speculate about the learner" in SYSTEM_PROMPT

    def test_streaming_is_turned_off_explicitly(self) -> None:
        """OmniRoute streams by default, and a Server-Sent Events body is not JSON."""
        sent: list[dict[str, object]] = []
        explainer(capturing(sent)).explain(request())

        assert sent[0]["stream"] is False

    def test_each_topic_asks_its_own_question(self) -> None:
        first = render_prompt(ExplanationRequest(topic=Topic.GAP, facts={}))
        second = render_prompt(ExplanationRequest(topic=Topic.MARK_BOUNDS, facts={}))

        assert first != second

    def test_facts_are_sorted_so_one_request_is_one_prompt(self) -> None:
        """Two identical sets of figures must not produce two different prompts."""
        one = render_prompt(ExplanationRequest(topic=Topic.GAP, facts={"b": "2", "a": "1"}))
        two = render_prompt(ExplanationRequest(topic=Topic.GAP, facts={"a": "1", "b": "2"}))

        assert one == two


class TestWhatComesBack:
    def test_returns_the_answer_and_names_the_model_that_wrote_it(self) -> None:
        result = explainer(answering("  Teach fractions first.  ")).explain(request())

        assert result.text == "Teach fractions first."
        assert result.model == "auto/cheap"
        assert result.generated_at == WHEN

    def test_records_the_model_the_gateway_actually_served(self) -> None:
        """`auto/cheap` is a routing alias; what answered is what has to be recorded."""
        result = explainer(answering("Fine.", model="mistral-small"), "auto/cheap").explain(
            request()
        )

        assert result.model == "mistral-small"

    def test_falls_back_to_the_requested_model_when_none_is_reported(self) -> None:
        def handler(request_: httpx.Request) -> httpx.Response:
            del request_
            return httpx.Response(200, json={"choices": [{"message": {"content": "Fine."}}]})

        client = httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))

        assert explainer(client, "auto/cheap").explain(request()).model == "auto/cheap"


class TestWhenItCannotAnswer:
    def test_an_unreachable_gateway_is_reported_as_unavailable(self) -> None:
        def handler(request_: httpx.Request) -> httpx.Response:
            del request_
            raise httpx.ConnectError("connection refused")

        client = httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))

        with pytest.raises(ExplainerUnavailableError, match="could not be reached"):
            explainer(client).explain(request())

    def test_the_message_says_the_measured_figures_are_unaffected(self) -> None:
        """What a reader sees when this fails. It must not imply the screen is wrong."""

        def handler(request_: httpx.Request) -> httpx.Response:
            del request_
            raise httpx.ConnectError("down")

        client = httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))

        with pytest.raises(ExplainerUnavailableError, match="computed by this system"):
            explainer(client).explain(request())

    def test_a_gateway_error_status_is_unavailable_not_a_crash(self) -> None:
        with pytest.raises(ExplainerUnavailableError, match="answered 500"):
            explainer(answering("x", status=500)).explain(request())

    def test_a_streamed_reply_is_reported_rather_than_raising_a_parse_error(self) -> None:
        def handler(request_: httpx.Request) -> httpx.Response:
            del request_
            return httpx.Response(200, text='data: {"delta": "h"}\n\n')

        client = httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))

        with pytest.raises(ExplainerUnavailableError, match="streamed"):
            explainer(client).explain(request())

    def test_an_empty_answer_shows_nothing_rather_than_an_empty_paragraph(self) -> None:
        with pytest.raises(EmptyExplanationError):
            explainer(answering("   ")).explain(request())

    def test_a_response_of_an_unexpected_shape_does_not_raise_a_key_error(self) -> None:
        """Gateways differ, and this feature's contract is that it degrades quietly."""

        def handler(request_: httpx.Request) -> httpx.Response:
            del request_
            return httpx.Response(200, json={"unexpected": True})

        client = httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))

        with pytest.raises(EmptyExplanationError):
            explainer(client).explain(request())

    def test_no_configured_model_is_unavailable_rather_than_a_default(self) -> None:
        """An explanation has to name what wrote it, so there is nothing to fall back to."""
        with pytest.raises(ExplainerUnavailableError, match="no model is configured"):
            explainer(answering("x"), model="").explain(request())
