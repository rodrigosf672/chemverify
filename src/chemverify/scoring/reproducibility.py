"""Reproducibility and risk scoring engine.

Computes composite scores for notebook reproducibility based on
execution linearity, staleness, hidden state, dimensional consistency,
and provenance completeness.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from chemverify.notebook.parser import CellInfo
from chemverify.notebook.staleness import (
    StalenessReport,
    detect_hidden_state,
    detect_staleness,
)


@dataclass(frozen=True, slots=True)
class ScoreComponent:
    """A single scoring component with weight and value."""

    name: str
    score: float  # 0.0 (worst) to 1.0 (best)
    weight: float = 1.0
    details: str = ""


@dataclass(slots=True)
class ReproducibilityScore:
    """Composite reproducibility score for a notebook."""

    components: list[ScoreComponent] = field(default_factory=list)

    @property
    def overall_score(self) -> float:
        if not self.components:
            return 0.0
        total_weight = sum(c.weight for c in self.components)
        if total_weight == 0:
            return 0.0
        return sum(c.score * c.weight for c in self.components) / total_weight

    @property
    def grade(self) -> str:
        score = self.overall_score
        if score >= 0.9:
            return "A"
        if score >= 0.8:
            return "B"
        if score >= 0.7:
            return "C"
        if score >= 0.5:
            return "D"
        return "F"

    @property
    def risk_level(self) -> str:
        score = self.overall_score
        if score >= 0.8:
            return "low"
        if score >= 0.6:
            return "medium"
        if score >= 0.4:
            return "high"
        return "critical"


def score_execution_linearity(cells: list[CellInfo]) -> ScoreComponent:
    """Score based on whether cells were executed in order."""
    code_cells = [c for c in cells if c.cell_type == "code"]
    if not code_cells:
        return ScoreComponent(name="execution_linearity", score=1.0, details="No code cells")

    executed = [c for c in code_cells if c.execution_count is not None]
    if not executed:
        return ScoreComponent(
            name="execution_linearity",
            score=0.0,
            weight=2.0,
            details="No cells have execution counts",
        )

    in_order = all(
        executed[i].execution_count <= executed[i + 1].execution_count
        for i in range(len(executed) - 1)
    )

    if in_order:
        return ScoreComponent(
            name="execution_linearity",
            score=1.0,
            weight=2.0,
            details="All cells executed in linear order",
        )

    out_of_order_count = sum(
        1
        for i in range(len(executed) - 1)
        if executed[i].execution_count > executed[i + 1].execution_count
    )
    penalty = min(out_of_order_count / len(executed), 1.0)
    return ScoreComponent(
        name="execution_linearity",
        score=max(0.0, 1.0 - penalty),
        weight=2.0,
        details=f"{out_of_order_count} out-of-order execution(s) detected",
    )


def score_staleness(report: StalenessReport) -> ScoreComponent:
    """Score based on staleness warnings."""
    if not report.warnings:
        return ScoreComponent(name="staleness", score=1.0, details="No staleness detected")

    error_count = sum(1 for w in report.warnings if w.severity == "error")
    warning_count = sum(1 for w in report.warnings if w.severity == "warning")

    penalty = (error_count * 0.2) + (warning_count * 0.05)
    score = max(0.0, 1.0 - penalty)

    return ScoreComponent(
        name="staleness",
        score=score,
        weight=1.5,
        details=f"{error_count} errors, {warning_count} warnings",
    )


def score_hidden_state(cells: list[CellInfo]) -> ScoreComponent:
    """Score based on hidden state detection."""
    warnings = detect_hidden_state(cells)
    if not warnings:
        return ScoreComponent(name="hidden_state", score=1.0, details="No hidden state detected")

    unique_vars = len(set(w.variable for w in warnings))
    penalty = min(unique_vars * 0.1, 1.0)
    return ScoreComponent(
        name="hidden_state",
        score=max(0.0, 1.0 - penalty),
        weight=1.5,
        details=f"{unique_vars} variable(s) depend on non-visible state",
    )


def score_cell_completeness(cells: list[CellInfo]) -> ScoreComponent:
    """Score based on ratio of executed cells."""
    code_cells = [c for c in cells if c.cell_type == "code" and not c.is_empty]
    if not code_cells:
        return ScoreComponent(name="cell_completeness", score=1.0, details="No code cells")

    executed = sum(1 for c in code_cells if c.execution_count is not None)
    ratio = executed / len(code_cells)

    return ScoreComponent(
        name="cell_completeness",
        score=ratio,
        details=f"{executed}/{len(code_cells)} cells executed",
    )


def compute_reproducibility_score(cells: list[CellInfo]) -> ReproducibilityScore:
    """Compute the full reproducibility score for a notebook."""
    staleness_report = detect_staleness(cells)

    score = ReproducibilityScore(
        components=[
            score_execution_linearity(cells),
            score_staleness(staleness_report),
            score_hidden_state(cells),
            score_cell_completeness(cells),
        ]
    )
    return score
