"""Putting figures this system computed into plain words, on request.

The model explains; it never computes. Every number is worked out by the tracer, by BKT or by
an evaluation script and handed over already settled, and the prompt says as much. Nothing on
any screen depends on this succeeding: the deterministic text renders first and stays, this is
asked for by a button, and when the gateway is unreachable a paragraph is missing and nothing
else changes.
"""

from kda.features.explanations.errors import (
    EmptyExplanationError,
    ExplainerUnavailableError,
    ExplanationError,
)
from kda.features.explanations.explainer import LanguageModelExplainer
from kda.features.explanations.explanation import (
    INSTRUCTIONS,
    SYSTEM_PROMPT,
    Explanation,
    ExplanationRequest,
    Topic,
    render_prompt,
)

__all__ = [
    "INSTRUCTIONS",
    "SYSTEM_PROMPT",
    "EmptyExplanationError",
    "ExplainerUnavailableError",
    "Explanation",
    "ExplanationError",
    "ExplanationRequest",
    "LanguageModelExplainer",
    "Topic",
    "render_prompt",
]
