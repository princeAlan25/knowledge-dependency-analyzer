"""Asking a language model whether one concept must be mastered before another.

The adapter that plugs into `EdgeProposer`. It speaks the OpenAI-compatible chat completions
API, so the provider is configuration rather than code: OpenRouter by default, any compatible
gateway by changing the base URL.

It writes nothing and decides nothing. Each answer is turned into an `EdgeProposal` carrying
the model id, the prompt version, the temperature and the raw text that produced it, and the
caller appends that to the recorded file. Everything downstream then runs from the record.
That is not belt-and-braces: sampling is not reproducible even at temperature zero, free-tier
models are withdrawn and revised without notice, and a candidate DAG that could only be
rebuilt by asking again would not satisfy section 3 of the charter.

Two failures are handled rather than ignored, because a sweep is hundreds of calls and one
bad response should not cost the run:

  - **Rate limits and transient server errors** are retried with exponential backoff. Free
    tiers rate-limit hard, which is the normal case rather than the exception here.
  - **An unparseable answer** is logged with the pair and the text, and no proposal is
    produced. Nothing is invented: the pair simply stays unanswered, `missing` reports it, and
    a later run retries it. Coverage then tells the truth about how much of the sub-domain was
    actually asked.
"""

import json
import random
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.errors import CurriculumAuthoringError
from kda.features.curriculum_authoring.proposals import (
    EdgeProposal,
    ProposalProvenance,
    Relation,
)

logger = structlog.get_logger(__name__)

PROMPT_VERSION = "pairwise-v1"

SYSTEM_PROMPT = (
    "You are helping build a prerequisite graph for a secondary school mathematics "
    "curriculum. You judge one ordered pair of concepts at a time.\n\n"
    "A is a prerequisite of B when a learner must have mastered A before they can "
    "sensibly be taught B. Being related, or appearing in the same unit, or being "
    "taught earlier by convention, is not enough.\n\n"
    "Answer with a single JSON object and nothing else:\n"
    '{"relation": "prerequisite" | "unrelated", "confidence": <number between 0 and 1>}\n\n'
    'Use "prerequisite" only for the direction you are asked about. If B must come before '
    'A instead, that is "unrelated" for this question; you will be asked the other '
    "direction separately.\n"
    "Confidence is how sure you are of the answer you gave, not how strong the relation is."
)

USER_TEMPLATE = (
    "Curriculum sub-domain: {sub_domain}\n\n"
    "Must a learner master\n"
    "  A: {prerequisite}\n"
    "before being taught\n"
    "  B: {dependent}?"
)

RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504})


class LanguageModelError(CurriculumAuthoringError):
    """The gateway could not be reached, or refused the request outright."""


@dataclass(frozen=True, slots=True)
class ModelAnswer:
    relation: Relation
    confidence: Probability
    raw: str
    # The model the gateway reports as having answered, which is not always the one asked
    # for. OmniRoute's `auto` aliases route across providers per call, so a sweep requesting
    # `auto/cheap` can be answered by several different models. Recording the alias would
    # leave the thesis unable to name what produced its result.
    served_model: str = ""


class LanguageModelProposer:
    """One call per ordered pair, over an OpenAI-compatible chat completions endpoint.

    The `httpx.Client` is injected rather than constructed, so a test can drive the whole
    adapter through a mock transport without a network or a key.
    """

    def __init__(
        self,
        client: httpx.Client,
        model: str,
        sub_domain: str,
        display_names: dict[str, str] | None = None,
        temperature: float = 0.0,
        max_attempts: int = 5,
        sleep: Callable[[int], None] | None = None,
    ) -> None:
        if not model:
            raise LanguageModelError(
                "no model was named. A result has to record which model produced it, so the "
                "model is set explicitly rather than defaulted; see KDA_LLM_MODEL."
            )
        self._client = client
        self._model = model
        self._sub_domain = sub_domain
        self._names = display_names or {}
        self._temperature = temperature
        self._max_attempts = max_attempts
        self._sleep = sleep or _sleep_with_jitter
        self.unparseable = 0

    def propose(
        self, pairs: Sequence[tuple[KnowledgeComponentId, KnowledgeComponentId]]
    ) -> Iterable[EdgeProposal]:
        for prerequisite, dependent in pairs:
            answer = self.ask(prerequisite, dependent)
            if answer is None:
                continue
            yield EdgeProposal(
                prerequisite=prerequisite,
                dependent=dependent,
                relation=answer.relation,
                confidence=answer.confidence,
                provenance=ProposalProvenance(
                    # What answered, not what was asked for. See ModelAnswer.served_model.
                    model=answer.served_model or self._model,
                    prompt_version=PROMPT_VERSION,
                    temperature=self._temperature,
                    seed=None,
                    requested_at=datetime.now(UTC),
                    raw_response=answer.raw,
                ),
            )

    def ask(
        self, prerequisite: KnowledgeComponentId, dependent: KnowledgeComponentId
    ) -> ModelAnswer | None:
        """One pair. `None` when the answer could not be read, never a guess."""
        body = {
            "model": self._model,
            "temperature": self._temperature,
            # Explicitly off. OmniRoute streams by default, and a Server-Sent Events body is
            # not the single JSON object an OpenAI-compatible response is usually assumed to
            # be. Asking for one answer rather than a token feed is both what this needs and
            # portable across gateways that default the other way.
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": USER_TEMPLATE.format(
                        sub_domain=self._sub_domain,
                        prerequisite=self._name(prerequisite),
                        dependent=self._name(dependent),
                    ),
                },
            ],
        }

        text, served_model = self._post(body)
        answer = parse_answer(text, served_model)
        if answer is None:
            self.unparseable += 1
            logger.warning(
                "llm_answer_unparseable",
                prerequisite=prerequisite,
                dependent=dependent,
                model=self._model,
                raw=text[:400],
            )
        return answer

    def _name(self, concept: KnowledgeComponentId) -> str:
        return self._names.get(str(concept), str(concept).replace("_", " "))

    def _post(self, body: dict[str, object]) -> tuple[str, str]:
        last: str = ""
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = self._client.post("/chat/completions", json=body)
            except httpx.HTTPError as error:
                last = f"transport error: {error}"
                if attempt == self._max_attempts:
                    raise LanguageModelError(
                        f"the gateway could not be reached after {attempt} attempt(s): {error}"
                    ) from error
                self._sleep(attempt)
                continue

            if response.status_code in RETRYABLE_STATUS:
                last = f"{response.status_code} {response.text[:200]}"
                if attempt == self._max_attempts:
                    raise LanguageModelError(
                        f"the gateway kept returning {response.status_code} after "
                        f"{attempt} attempt(s). On a free tier this usually means the rate "
                        "limit; the recorded answers so far are kept, so re-running resumes."
                    )
                logger.info("llm_retrying", status=response.status_code, attempt=attempt)
                self._sleep(attempt)
                continue

            if response.status_code >= 400:
                raise LanguageModelError(
                    f"the gateway refused the request with {response.status_code}: "
                    f"{response.text[:300]}"
                )

            # A body that is not the single JSON object expected - a stream, an HTML error
            # page from something in front of the gateway - is an unreadable answer, not a
            # crash. One bad response must not cost a sweep of hundreds.
            try:
                payload = response.json()
            except ValueError:
                logger.warning(
                    "llm_response_not_json",
                    content_type=response.headers.get("content-type", ""),
                    body=response.text[:300],
                )
                return "", ""

            return _read_completion(payload)

        raise LanguageModelError(f"no answer after {self._max_attempts} attempt(s): {last}")


def _sleep_with_jitter(attempt: int) -> None:
    """Exponential backoff with jitter, so parallel runs do not retry in lockstep."""
    time.sleep(min(2.0**attempt, 30.0) * (0.5 + random.random() / 2))


def _read_completion(payload: object) -> tuple[str, str]:
    """The assistant's text and the model that produced it.

    Both empty if the response is not shaped as expected, which the caller treats as an
    unreadable answer rather than a crash.
    """
    if not isinstance(payload, dict):
        return "", ""

    served = payload.get("model")
    served_model = served if isinstance(served, str) else ""

    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return "", served_model
    first = choices[0]
    if not isinstance(first, dict):
        return "", served_model
    message = first.get("message")
    if not isinstance(message, dict):
        return "", served_model
    content = message.get("content")
    return (content if isinstance(content, str) else ""), served_model


def parse_answer(text: str, served_model: str = "") -> ModelAnswer | None:
    """Read the JSON object out of a reply, tolerating the fencing models add.

    Deliberately forgiving about wrapping and strict about content. A model that returns the
    right JSON inside a code fence has answered the question; one that returns a relation the
    schema does not define, or a confidence outside [0, 1], has not, and inventing a reading
    for it would put a fabricated answer into the evidence.
    """
    candidate = _json_object_in(text)
    if candidate is None:
        return None
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None

    raw_relation = parsed.get("relation")
    if not isinstance(raw_relation, str):
        return None
    try:
        relation = Relation(raw_relation.strip().lower())
    except ValueError:
        return None

    raw_confidence = parsed.get("confidence")
    if not isinstance(raw_confidence, int | float) or isinstance(raw_confidence, bool):
        return None
    if not 0.0 <= float(raw_confidence) <= 1.0:
        return None

    return ModelAnswer(
        relation=relation,
        confidence=Probability(float(raw_confidence)),
        raw=text.strip(),
        served_model=served_model,
    )


def _json_object_in(text: str) -> str | None:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    return text[start : end + 1]


def build_client(
    base_url: str,
    api_key: str,
    timeout_seconds: float,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """The gateway client. A key, if there is one, goes in a header and nowhere else.

    An empty key is allowed rather than refused. OmniRoute runs locally and needs no
    credentials by default, so demanding one would block the configuration this project
    actually uses. The header is simply omitted when there is nothing to send, which is also
    what a hosted gateway will reject clearly if a key was needed after all.

    `transport` exists so a test can exercise this function itself - the base URL handling
    especially, since a gateway whose endpoint carries a path prefix would 404 every call if
    that prefix were dropped. It is None in every other caller.
    """
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    return httpx.Client(
        base_url=base_url.rstrip("/"),
        timeout=timeout_seconds,
        transport=transport,
        headers=headers,
    )
