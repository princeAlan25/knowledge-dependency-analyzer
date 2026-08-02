from pydantic import BaseModel, Field

from kda.features.backward_tracing.tracer import TraceResult


class TraceRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=64)
    failed_component_id: str = Field(min_length=1, max_length=128)


class TraceStepResponse(BaseModel):
    component_id: str
    depth: int
    posterior: float
    evidence: str
    mastered: bool
    discriminability: float = Field(
        description="P(correct | mastered) minus P(correct | not mastered) at this component"
    )
    weak: bool = Field(description="True when the parameters can barely tell mastery from guessing")


class TraceResponse(BaseModel):
    student_id: str
    failed_component_id: str
    halt_reason: str
    gap_component_id: str | None
    threshold: float
    visited: int
    weak_verdicts: int = Field(
        description="How many visited components were assessed on weak parameters"
    )
    gap_is_weak: bool = Field(
        description="True when the named gap is itself a component the evidence cannot settle"
    )
    steps: list[TraceStepResponse]

    @classmethod
    def of(cls, result: TraceResult) -> "TraceResponse":
        return cls(
            student_id=result.student_id,
            failed_component_id=result.failed_component,
            halt_reason=result.halt_reason.value,
            gap_component_id=result.gap,
            threshold=result.threshold.value,
            visited=result.visited,
            weak_verdicts=len(result.weak_steps),
            gap_is_weak=result.gap_is_weak,
            steps=[
                TraceStepResponse(
                    component_id=step.component,
                    depth=step.depth,
                    posterior=step.posterior.value,
                    evidence=step.evidence.value,
                    mastered=step.mastered,
                    discriminability=step.discriminability.value,
                    weak=step.weak,
                )
                for step in result.steps
            ],
        )
