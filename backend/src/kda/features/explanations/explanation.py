"""Asking a language model to put a figure this system computed into plain words.

The distinction this slice exists to protect: **the model explains, it never computes**. Every
number is worked out by the tracer, by BKT, or by an evaluation script, and is handed to the
model already decided. The model is asked to say what it means, in a sentence a teacher can
act on. It is never asked what the number is.

That is not fussiness. The charter's case for this system over a neural one is that a halt can
be explained from the model rather than narrated about it, and a screen where the explanation
came from somewhere other than the computation would give that away. So:

  - Deterministic text is always on screen first, and stays there. This is an addition.
  - Nothing here is called unless a reader asks for it, so a defence never waits on a network.
  - The answer is labelled with the model that wrote it, because an unattributed sentence next
    to a measured figure reads as though the system asserted it.
  - When the gateway is unreachable the screen loses a paragraph and nothing else.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Topic(Enum):
    """What is being explained.

    A closed set rather than free text from the client. Each topic carries its own instruction
    below, so a caller cannot reach this endpoint and have the model answer an arbitrary
    question - which would turn a explain-the-figure feature into a general chat surface
    sitting on the project's gateway credentials.
    """

    TRACE_STEP = "trace_step"
    GAP = "gap"
    MARK_BOUNDS = "mark_bounds"
    EVALUATION_METRIC = "evaluation_metric"
    GLOSSARY_TERM = "glossary_term"
    LEARNER_TREND = "learner_trend"


@dataclass(frozen=True, slots=True)
class ExplanationRequest:
    topic: Topic
    # Figures already computed by this system. Passed in so the model has no reason to invent
    # any, and so the prompt can tell it plainly that these are settled.
    facts: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class Explanation:
    text: str
    model: str
    generated_at: datetime
    topic: Topic


SYSTEM_PROMPT = (
    "You explain figures produced by a diagnostic system to a secondary school teacher in "
    "Rwanda. The system finds the earliest concept a learner has not mastered by walking "
    "backwards through a prerequisite graph and estimating mastery with Bayesian Knowledge "
    "Tracing.\n\n"
    "Rules you must follow exactly:\n"
    "1. Every figure you are given has already been computed. Treat all of them as settled "
    "fact. Never recompute, adjust, round differently, or contradict one.\n"
    "2. Never state a number that you were not given. If something would need a figure you do "
    "not have, say what is missing instead of estimating it.\n"
    "3. Do not speculate about the learner as a person, their ability, their effort, or their "
    "circumstances. You know only what is listed.\n"
    "4. Two or three sentences. Plain words. No preamble, no headings, no bullet points, no "
    "restating the question.\n"
    "5. Write for someone deciding what to teach next, not for a statistician.\n"
    "6. If the figures indicate the result is weak or uncertain, say so plainly rather than "
    "softening it.\n"
    "7. Read each label exactly as written. A threshold is not a proportion, an estimate for "
    "one concept is not a figure about all of them, and a count is not a percentage. If a "
    "label is ambiguous to you, describe the figure without interpreting it.\n"
    "8. Never claim this system beats, outperforms or improves on a published result. It "
    "implements the standard method, so a figure near a published one means the baseline was "
    "reproduced, which is the intended outcome and not a victory.\n"
    "9. Plain sentences only. No markdown, no asterisks, no bold, no italics.\n\n"
    "Reply with the explanation only. Do not show your reasoning."
)

# What each topic is asking for. Kept beside the system prompt so the whole instruction a
# model receives can be read in one place and quoted in the thesis.
INSTRUCTIONS: Mapping[Topic, str] = {
    Topic.TRACE_STEP: (
        "Explain what this one concept's result means for the learner, and whether it can be "
        "relied on."
    ),
    Topic.GAP: (
        "Explain why this concept is the one to teach next, and what teaching it should " "achieve."
    ),
    Topic.MARK_BOUNDS: (
        "Explain what this mark can and cannot tell the teacher about whether the learner has "
        "learned the concept."
    ),
    Topic.EVALUATION_METRIC: (
        "Explain what this measured result says about how well the system works, and what it "
        "does not say."
    ),
    Topic.GLOSSARY_TERM: (
        "Explain this term as it is used in this system, using the figures given as the " "example."
    ),
    Topic.LEARNER_TREND: (
        "Explain what this learner's movement across sessions shows, and what it is too early "
        "to conclude."
    ),
}


def render_prompt(request: ExplanationRequest) -> str:
    """The user turn: the instruction for this topic, then the settled figures."""
    lines = [INSTRUCTIONS[request.topic], "", "Figures, already computed by the system:"]
    lines.extend(f"- {name}: {value}" for name, value in sorted(request.facts.items()))
    return "\n".join(lines)
