"""The adapter that puts a request to the gateway and reads one paragraph back.

Deliberately simpler than the curriculum proposer next door. That one runs hundreds of calls
in a sweep and retries hard, because a rate limit partway through would cost the run. This is
one call, made because a reader pressed a button, and a reader will press it again. So a
failure is reported at once rather than retried behind a spinner.
"""

from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import structlog

from kda.features.explanations.errors import (
    EmptyExplanationError,
    ExplainerUnavailableError,
)
from kda.features.explanations.explanation import (
    SYSTEM_PROMPT,
    Explanation,
    ExplanationRequest,
    render_prompt,
)

logger = structlog.get_logger(__name__)

# A ceiling, not a target: the brief asks for two or three sentences and most models oblige in
# well under a hundred tokens.
#
# It is this high because a reasoning model spends its budget thinking before it answers. The
# gateway's default routing here reached one that used 811 reasoning tokens for a two-sentence
# reply, and at a cap of 220 the run was cut off mid-thought - which surfaced as the model's
# scratchpad appearing on screen in place of an explanation. Room to finish is what stops that.
MAX_TOKENS = 1200


class LanguageModelExplainer:
    """Writes one short explanation of figures this system already computed.

    The client is injected rather than constructed, so a test drives the whole adapter through
    a mock transport with no network and no key.
    """

    def __init__(
        self,
        client: httpx.Client,
        model: str,
        temperature: float = 0.2,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._client = client
        self._model = model
        self._temperature = temperature
        self._now = now or (lambda: datetime.now(UTC))

    def explain(self, request: ExplanationRequest) -> Explanation:
        if not self._model:
            raise ExplainerUnavailableError(
                "no model is configured. An explanation has to record which model wrote it, "
                "so the model is set explicitly rather than defaulted; see KDA_LLM_MODEL"
            )

        body: dict[str, object] = {
            "model": self._model,
            "temperature": self._temperature,
            "max_tokens": MAX_TOKENS,
            # Explicitly off, for the reason recorded in the curriculum proposer: OmniRoute
            # streams by default and a Server-Sent Events body is not the single JSON object
            # an OpenAI-compatible response is usually assumed to be.
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": render_prompt(request)},
            ],
        }

        try:
            response = self._client.post("/chat/completions", json=body)
        except httpx.HTTPError as error:
            raise ExplainerUnavailableError(
                f"the gateway could not be reached ({error})"
            ) from error

        if response.status_code >= 400:
            raise ExplainerUnavailableError(f"the gateway answered {response.status_code}")

        try:
            payload = response.json()
        except ValueError as error:
            raise ExplainerUnavailableError(
                "the gateway's answer was not JSON, which usually means it streamed the reply"
            ) from error

        text = _first_message(payload)
        if text is None or not text.strip():
            if _reasoned_without_answering(payload):
                raise ExplainerUnavailableError(
                    f"the model spent its whole {MAX_TOKENS}-token budget reasoning and never "
                    "reached an answer. Raise MAX_TOKENS, or route to a model that does not "
                    "reason before replying"
                )
            raise EmptyExplanationError

        served = payload.get("model") if isinstance(payload, dict) else None
        model = served if isinstance(served, str) and served else self._model

        logger.info(
            "explanation_written",
            topic=request.topic.value,
            model=model,
            characters=len(text.strip()),
        )
        return Explanation(
            text=text.strip(),
            model=model,
            generated_at=self._now(),
            topic=request.topic,
        )


def _first_message(payload: object) -> str | None:
    """The assistant's answer, or None. Shape is checked rather than assumed.

    Gateways differ, and a KeyError deep in a response body would surface as a 500 on a
    feature whose whole contract is that it degrades quietly.

    Only `content` is read. A reasoning model returns its working separately, in
    `reasoning_content`, and that is deliberately never shown: it is the model talking to
    itself about figures this system computed, and putting it beside a measured result would
    be worse than showing nothing.
    """
    message = _message(payload)
    if message is None:
        return None
    content = message.get("content")
    return content if isinstance(content, str) else None


def _reasoned_without_answering(payload: object) -> bool:
    """True when the model spent its whole budget thinking and never got to the answer.

    Worth separating from an ordinary empty reply, because the fix is different: this one
    means the token ceiling is too low for whichever model the gateway routed to, not that
    something is broken.
    """
    message = _message(payload)
    if message is None:
        return False
    content = message.get("content")
    reasoning = message.get("reasoning_content")
    return not (isinstance(content, str) and content.strip()) and bool(reasoning)


def _message(payload: object) -> dict[str, object] | None:
    if not isinstance(payload, dict):
        return None
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    first = choices[0]
    if not isinstance(first, dict):
        return None
    message = first.get("message")
    return message if isinstance(message, dict) else None
