from datetime import datetime

from pydantic import BaseModel, Field

from kda.features.explanations.explanation import Explanation, Topic

# A cap on what a caller may send. This endpoint puts text to a language model, and without a
# bound the facts field is a way to write the prompt from the browser.
MAX_FACTS = 16
MAX_FACT_LENGTH = 400


class ExplanationRequestBody(BaseModel):
    topic: Topic = Field(description="What is being explained. A closed set.")
    facts: dict[str, str] = Field(
        max_length=MAX_FACTS,
        description=(
            "Figures this system already computed, as name and value. They are given to the "
            "model as settled fact; it is asked what they mean, never what they are."
        ),
    )


class ExplanationResponse(BaseModel):
    """One short explanation, and who wrote it.

    The model is named rather than implied. A paragraph sitting beside a measured figure with
    no attribution reads as though the system asserted it, and the difference between what
    this project computed and what a language model said about it is the difference the thesis
    turns on.
    """

    text: str
    model: str = Field(description="The model that wrote this, as the gateway reported it")
    generated_at: datetime
    topic: str
    written_by_a_language_model: bool = Field(
        default=True,
        description=(
            "Always true. Present so a client cannot render this text without having been "
            "told what it is."
        ),
    )

    @classmethod
    def of(cls, explanation: Explanation) -> "ExplanationResponse":
        return cls(
            text=explanation.text,
            model=explanation.model,
            generated_at=explanation.generated_at,
            topic=explanation.topic.value,
        )
