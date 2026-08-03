"""The model adapter, driven through a mock transport.

No network and no key. What is under test is what the adapter does with an answer, not the
gateway: that a well-formed reply becomes a proposal carrying its provenance, that a reply it
cannot read produces nothing rather than a guess, and that rate limits are retried rather than
losing a sweep.
"""

import json

import httpx
import pytest

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.llm import (
    PROMPT_VERSION,
    LanguageModelError,
    LanguageModelProposer,
    build_client,
    parse_answer,
)
from kda.features.curriculum_authoring.proposals import Relation


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def reply(content: str, status: int = 200, served_model: str | None = None) -> httpx.Response:
    if status != 200:
        return httpx.Response(status, text=content)
    body: dict[str, object] = {"choices": [{"message": {"role": "assistant", "content": content}}]}
    if served_model is not None:
        body["model"] = served_model
    return httpx.Response(200, json=body)


def proposer_for(
    responses: list[httpx.Response], max_attempts: int = 5
) -> tuple[LanguageModelProposer, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    remaining = list(responses)

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return remaining.pop(0) if remaining else reply('{"relation":"unrelated","confidence":0.5}')

    client = httpx.Client(
        transport=httpx.MockTransport(handle), base_url="https://gateway.test/api/v1"
    )
    return (
        LanguageModelProposer(
            client=client,
            model="some/model:free",
            sub_domain="linear_equations",
            display_names={"y_intercept": "y intercept"},
            temperature=0.0,
            max_attempts=max_attempts,
            sleep=lambda attempt: None,
        ),
        seen,
    )


class TestParsing:
    def test_a_clean_answer_is_read(self) -> None:
        answer = parse_answer('{"relation": "prerequisite", "confidence": 0.82}')

        assert answer is not None
        assert answer.relation is Relation.PREREQUISITE
        assert answer.confidence.value == pytest.approx(0.82)

    def test_a_fenced_answer_is_read(self) -> None:
        """Models wrap JSON in code fences constantly; that is not a wrong answer."""
        answer = parse_answer('```json\n{"relation": "unrelated", "confidence": 0.4}\n```')

        assert answer is not None
        assert answer.relation is Relation.UNRELATED

    def test_prose_around_the_object_is_tolerated(self) -> None:
        answer = parse_answer(
            'Sure! {"relation": "prerequisite", "confidence": 0.9} Hope that helps'
        )

        assert answer is not None
        assert answer.confidence.value == pytest.approx(0.9)

    def test_a_relation_outside_the_schema_is_refused(self) -> None:
        """Inventing a reading would put a fabricated answer into the evidence."""
        assert parse_answer('{"relation": "maybe", "confidence": 0.5}') is None

    def test_a_confidence_outside_zero_and_one_is_refused(self) -> None:
        assert parse_answer('{"relation": "prerequisite", "confidence": 1.4}') is None

    def test_a_missing_confidence_is_refused(self) -> None:
        assert parse_answer('{"relation": "prerequisite"}') is None

    def test_a_boolean_confidence_is_refused(self) -> None:
        """`True` is an int in Python, and would otherwise slip through as 1.0."""
        assert parse_answer('{"relation": "prerequisite", "confidence": true}') is None

    def test_no_json_at_all_is_refused(self) -> None:
        assert parse_answer("I am not sure about that one.") is None


class TestProposing:
    def test_an_answer_becomes_a_proposal_carrying_its_provenance(self) -> None:
        proposer, _ = proposer_for([reply('{"relation":"prerequisite","confidence":0.77}')])

        proposals = list(proposer.propose([(kc("y_intercept"), kc("graph"))]))

        assert len(proposals) == 1
        assert proposals[0].relation is Relation.PREREQUISITE
        assert proposals[0].confidence.value == pytest.approx(0.77)
        assert proposals[0].provenance.model == "some/model:free"
        assert proposals[0].provenance.prompt_version == PROMPT_VERSION

    def test_the_raw_answer_is_kept(self) -> None:
        """A lecturer judging the proposal is shown what the model actually said."""
        proposer, _ = proposer_for([reply('{"relation":"prerequisite","confidence":0.6}')])

        proposal = next(iter(proposer.propose([(kc("a"), kc("b"))])))

        assert "0.6" in proposal.provenance.raw_response

    def test_the_model_is_shown_the_syllabus_wording(self) -> None:
        proposer, seen = proposer_for([reply('{"relation":"unrelated","confidence":0.5}')])

        list(proposer.propose([(kc("y_intercept"), kc("graph_of_a_thing"))]))

        body = json.loads(seen[0].content)
        prompt = body["messages"][1]["content"]
        assert "y intercept" in prompt
        assert "graph of a thing" in prompt

    def test_an_unreadable_answer_produces_nothing_rather_than_a_guess(self) -> None:
        proposer, _ = proposer_for([reply("no idea, sorry")])

        proposals = list(proposer.propose([(kc("a"), kc("b"))]))

        assert proposals == []
        assert proposer.unparseable == 1

    def test_an_unreadable_answer_leaves_the_pair_for_a_later_run(self) -> None:
        """Coverage then tells the truth about how much was actually asked."""
        proposer, _ = proposer_for(
            [reply("nope"), reply('{"relation":"unrelated","confidence":0.5}')]
        )

        proposals = list(proposer.propose([(kc("a"), kc("b")), (kc("b"), kc("a"))]))

        assert len(proposals) == 1
        assert proposals[0].pair == (kc("b"), kc("a"))

    def test_the_model_that_answered_is_recorded_not_the_alias_that_was_asked(self) -> None:
        """OmniRoute's `auto` aliases route per call across providers.

        Recording the alias would leave the thesis unable to name what produced its result,
        and two pairs in one sweep can genuinely be answered by different models.
        """
        proposer, _ = proposer_for(
            [
                reply('{"relation":"prerequisite","confidence":0.7}', served_model="vendor/small"),
                reply('{"relation":"unrelated","confidence":0.6}', served_model="vendor/large"),
            ]
        )

        proposals = list(proposer.propose([(kc("a"), kc("b")), (kc("b"), kc("a"))]))

        assert [p.provenance.model for p in proposals] == ["vendor/small", "vendor/large"]

    def test_the_requested_model_stands_in_when_the_gateway_does_not_say(self) -> None:
        proposer, _ = proposer_for([reply('{"relation":"prerequisite","confidence":0.7}')])

        proposal = next(iter(proposer.propose([(kc("a"), kc("b"))])))

        assert proposal.provenance.model == "some/model:free"

    def test_each_ordered_pair_is_asked_separately(self) -> None:
        """Both directions, which is what makes a contradiction detectable."""
        proposer, seen = proposer_for([])

        list(proposer.propose([(kc("a"), kc("b")), (kc("b"), kc("a"))]))

        assert len(seen) == 2


class TestFailures:
    def test_a_rate_limit_is_retried(self) -> None:
        proposer, seen = proposer_for(
            [reply("slow down", status=429), reply('{"relation":"prerequisite","confidence":0.5}')]
        )

        proposals = list(proposer.propose([(kc("a"), kc("b"))]))

        assert len(proposals) == 1
        assert len(seen) == 2

    def test_a_server_error_is_retried(self) -> None:
        proposer, seen = proposer_for(
            [reply("boom", status=503), reply('{"relation":"unrelated","confidence":0.5}')]
        )

        list(proposer.propose([(kc("a"), kc("b"))]))

        assert len(seen) == 2

    def test_persistent_rate_limiting_stops_and_says_the_work_is_kept(self) -> None:
        proposer, _ = proposer_for([reply("slow down", status=429)] * 3, max_attempts=3)

        with pytest.raises(LanguageModelError, match="re-running resumes"):
            list(proposer.propose([(kc("a"), kc("b"))]))

    def test_a_rejected_request_is_not_retried(self) -> None:
        """401 will not fix itself, and retrying it wastes a rate limit."""
        proposer, seen = proposer_for([reply("bad key", status=401)])

        with pytest.raises(LanguageModelError, match="401"):
            list(proposer.propose([(kc("a"), kc("b"))]))
        assert len(seen) == 1

    def test_a_response_of_an_unexpected_shape_is_unreadable_not_a_crash(self) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(200, json={"unexpected": True})

        client = httpx.Client(
            transport=httpx.MockTransport(handle), base_url="https://gateway.test"
        )
        proposer = LanguageModelProposer(
            client=client, model="m", sub_domain="s", sleep=lambda attempt: None
        )

        assert list(proposer.propose([(kc("a"), kc("b"))])) == []

    def test_streaming_is_asked_off_explicitly(self) -> None:
        """OmniRoute streams by default, and a Server-Sent Events body is not one JSON object."""
        proposer, seen = proposer_for([reply('{"relation":"unrelated","confidence":0.5}')])

        list(proposer.propose([(kc("a"), kc("b"))]))

        assert json.loads(seen[0].content)["stream"] is False

    def test_a_streamed_body_is_unreadable_rather_than_a_crash(self) -> None:
        """Defence in depth: a gateway that streams anyway must not kill a sweep of hundreds."""
        chunks = (
            'data: {"choices":[{"delta":{"content":"{"}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"}"}}]}\n\ndata: [DONE]\n\n'
        )

        def handle(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(200, text=chunks, headers={"content-type": "text/event-stream"})

        client = httpx.Client(
            transport=httpx.MockTransport(handle), base_url="https://gateway.test"
        )
        proposer = LanguageModelProposer(
            client=client, model="m", sub_domain="s", sleep=lambda attempt: None
        )

        assert list(proposer.propose([(kc("a"), kc("b"))])) == []
        assert proposer.unparseable == 1

    def test_an_html_error_page_is_unreadable_rather_than_a_crash(self) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(200, text="<html>Bad Gateway</html>")

        client = httpx.Client(
            transport=httpx.MockTransport(handle), base_url="https://gateway.test"
        )
        proposer = LanguageModelProposer(
            client=client, model="m", sub_domain="s", sleep=lambda attempt: None
        )

        assert list(proposer.propose([(kc("a"), kc("b"))])) == []

    def test_a_run_without_a_model_is_refused(self) -> None:
        client = httpx.Client(base_url="https://gateway.test")

        with pytest.raises(LanguageModelError, match="no model was named"):
            LanguageModelProposer(client=client, model="", sub_domain="s")

    def test_no_key_is_allowed_because_omniroute_needs_none(self) -> None:
        """OmniRoute runs locally with no credentials by default.

        Refusing an empty key would block the configuration this project actually uses.
        """
        client = build_client(base_url="http://localhost:20128/v1", api_key="", timeout_seconds=5.0)

        assert "Authorization" not in client.headers
        client.close()

    def test_the_key_travels_in_a_header_and_not_in_the_body(self) -> None:
        client = build_client(
            base_url="https://gateway.test/api/v1/", api_key="secret-value", timeout_seconds=5.0
        )

        assert client.headers["Authorization"] == "Bearer secret-value"
        client.close()

    def test_a_base_url_with_a_path_keeps_that_path(self) -> None:
        """OpenRouter's endpoint is /api/v1; losing the prefix would 404 every call.

        Asserted on the URL the request actually reaches rather than on the client's stored
        base_url, which httpx normalises.
        """
        seen: list[httpx.Request] = []

        def handle(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return reply('{"relation":"unrelated","confidence":0.5}')

        client = build_client(
            base_url="https://gateway.test/api/v1/",
            api_key="k",
            timeout_seconds=5.0,
            transport=httpx.MockTransport(handle),
        )
        proposer = LanguageModelProposer(
            client=client, model="m", sub_domain="s", sleep=lambda attempt: None
        )

        list(proposer.propose([(kc("a"), kc("b"))]))

        assert str(seen[0].url) == "https://gateway.test/api/v1/chat/completions"
        client.close()


def test_the_api_key_never_appears_in_a_settings_repr() -> None:
    """A key that reaches a log line or an artifact is a key that has to be rotated."""
    from pydantic import SecretStr

    from kda.platform.config import Settings

    settings = Settings(llm_api_key=SecretStr("super-secret-value"))

    assert "super-secret-value" not in repr(settings)
    assert "super-secret-value" not in str(settings.llm_api_key)
    assert settings.llm_api_key.get_secret_value() == "super-secret-value"
