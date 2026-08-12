"""What happens when the gateway routes to a model that reasons before it answers.

Found live rather than anticipated. Every `auto/*` alias on the configured gateway reached one
such model, which spent 811 tokens thinking about a two-sentence reply; at the original ceiling
of 220 the run was cut off mid-thought and the model's scratchpad appeared on screen where the
explanation should have been.
"""

import httpx
import pytest

from kda.features.explanations.errors import (
    EmptyExplanationError,
    ExplainerUnavailableError,
)
from kda.features.explanations.explainer import MAX_TOKENS, LanguageModelExplainer
from kda.features.explanations.explanation import (
    SYSTEM_PROMPT,
    ExplanationRequest,
    Topic,
)


def responding(message: dict[str, object]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json={"choices": [{"message": message}]})

    return httpx.Client(base_url="http://g/v1", transport=httpx.MockTransport(handler))


def explainer(client: httpx.Client) -> LanguageModelExplainer:
    return LanguageModelExplainer(client=client, model="auto/cheap")


REQUEST = ExplanationRequest(topic=Topic.GAP, facts={"estimate": "53%"})


def test_the_working_is_never_shown_only_the_answer() -> None:
    """`reasoning_content` is the model talking to itself. It must not reach a teacher."""
    client = responding(
        {
            "role": "assistant",
            "reasoning_content": "Okay, let's see. The user wants me to work out...",
            "content": "Teach adding fractions first.",
        }
    )

    assert explainer(client).explain(REQUEST).text == "Teach adding fractions first."


def test_running_out_of_room_mid_thought_is_reported_as_such() -> None:
    """Distinct from an empty reply, because the fix is a bigger ceiling, not a bug hunt."""
    client = responding(
        {"role": "assistant", "reasoning_content": "Okay, let's see...", "content": ""}
    )

    with pytest.raises(ExplainerUnavailableError, match="never reached an answer"):
        explainer(client).explain(REQUEST)

    with pytest.raises(ExplainerUnavailableError, match="Raise MAX_TOKENS"):
        explainer(client).explain(REQUEST)


def test_an_empty_reply_with_no_working_is_still_an_empty_reply() -> None:
    client = responding({"role": "assistant", "content": "  "})

    with pytest.raises(EmptyExplanationError):
        explainer(client).explain(REQUEST)


def test_the_ceiling_leaves_room_for_a_model_that_reasons_first() -> None:
    """811 reasoning tokens was measured on the configured gateway, not guessed at."""
    assert MAX_TOKENS >= 1000


def test_the_prompt_tells_a_reasoning_model_not_to_show_its_working() -> None:
    assert "Do not show your reasoning" in SYSTEM_PROMPT


def test_the_prompt_warns_against_misreading_a_label() -> None:
    """A model read "counts as learned above: 95%" as "95% of concepts are learned"."""
    assert "A threshold is not a proportion" in SYSTEM_PROMPT


def test_the_prompt_forbids_claiming_the_system_beat_the_published_result() -> None:
    """
    Given AUC 0.6644 and a published band of around 0.64, a model wrote that the system
    "outperforms standard BKT". It is standard BKT; landing in the band is a reproduction and
    the intended outcome. That sentence beside a thesis figure would not survive a viva.
    """
    assert "Never claim this system beats" in SYSTEM_PROMPT
    assert "the baseline was reproduced" in SYSTEM_PROMPT


def test_the_prompt_forbids_markdown() -> None:
    """The answer is rendered as plain text, so asterisks arrive as asterisks."""
    assert "No markdown" in SYSTEM_PROMPT
