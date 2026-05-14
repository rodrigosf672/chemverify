"""Stale output and hidden state detection.

Analyzes execution counts, variable dependencies, and cell ordering
to identify outputs that may not reflect current notebook state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from chemverify.notebook.parser import CellInfo, build_dependency_graph


class StalenessReason(Enum):
    OUT_OF_ORDER_EXECUTION = "out_of_order_execution"
    MISSING_EXECUTION_COUNT = "missing_execution_count"
    GAP_IN_EXECUTION_COUNTS = "gap_in_execution_counts"
    DEPENDS_ON_STALE_CELL = "depends_on_stale_cell"
    OUTPUT_WITHOUT_EXECUTION = "output_without_execution"
    UNEXECUTED_CELL = "unexecuted_cell"


@dataclass(frozen=True, slots=True)
class StalenessWarning:
    """A single staleness warning for a cell."""

    cell_index: int
    reason: StalenessReason
    message: str
    severity: str = "warning"


@dataclass(frozen=True, slots=True)
class HiddenStateWarning:
    """Warning about hidden state that may affect reproducibility."""

    cell_index: int
    variable: str
    message: str
    defined_in_cell: int | None = None


@dataclass(slots=True)
class StalenessReport:
    """Full staleness analysis for a notebook."""

    warnings: list[StalenessWarning] = field(default_factory=list)
    hidden_state_warnings: list[HiddenStateWarning] = field(default_factory=list)
    execution_order: list[int | None] = field(default_factory=list)
    is_linear: bool = True


def detect_staleness(cells: list[CellInfo]) -> StalenessReport:
    """Detect stale outputs and execution anomalies."""
    report = StalenessReport()

    code_cells = [c for c in cells if c.cell_type == "code"]
    execution_counts = [c.execution_count for c in code_cells]
    report.execution_order = execution_counts

    for cell in code_cells:
        if cell.execution_count is None and not cell.is_empty:
            report.warnings.append(
                StalenessWarning(
                    cell_index=cell.index,
                    reason=StalenessReason.UNEXECUTED_CELL,
                    message=f"Cell {cell.index} has no execution count — never executed or cleared",
                )
            )
        elif cell.execution_count is None and cell.has_output:
            report.warnings.append(
                StalenessWarning(
                    cell_index=cell.index,
                    reason=StalenessReason.OUTPUT_WITHOUT_EXECUTION,
                    message=f"Cell {cell.index} has output but no execution count",
                    severity="error",
                )
            )

    executed = [(c.index, c.execution_count) for c in code_cells if c.execution_count is not None]
    for i in range(1, len(executed)):
        prev_idx, prev_count = executed[i - 1]
        curr_idx, curr_count = executed[i]
        if curr_count < prev_count:
            report.is_linear = False
            report.warnings.append(
                StalenessWarning(
                    cell_index=curr_idx,
                    reason=StalenessReason.OUT_OF_ORDER_EXECUTION,
                    message=(
                        f"Cell {curr_idx} (exec={curr_count}) was executed before "
                        f"cell {prev_idx} (exec={prev_count}) — out-of-order execution"
                    ),
                    severity="error",
                )
            )

    counts_only = [c for c in execution_counts if c is not None]
    if counts_only:
        sorted_counts = sorted(counts_only)
        for i in range(1, len(sorted_counts)):
            gap = sorted_counts[i] - sorted_counts[i - 1]
            if gap > 1:
                report.warnings.append(
                    StalenessWarning(
                        cell_index=-1,
                        reason=StalenessReason.GAP_IN_EXECUTION_COUNTS,
                        message=(
                            f"Gap in execution counts: "
                            f"{sorted_counts[i - 1]} -> {sorted_counts[i]} "
                            f"({gap - 1} executions not visible)"
                        ),
                    )
                )

    return report


def detect_hidden_state(cells: list[CellInfo]) -> list[HiddenStateWarning]:
    """Detect variables that depend on state not visible in current cells."""
    deps = build_dependency_graph(cells)

    all_defined: dict[str, int] = {}
    for dep in deps:
        for var in dep.defines:
            all_defined[var] = dep.cell_index

    warnings: list[HiddenStateWarning] = []
    import builtins

    builtin_names = set(dir(builtins))

    for dep in deps:
        for var in dep.uses:
            if var in builtin_names or var.startswith("_"):
                continue
            if var not in all_defined and var not in dep.defines:
                warnings.append(
                    HiddenStateWarning(
                        cell_index=dep.cell_index,
                        variable=var,
                        message=(
                            f"Cell {dep.cell_index} uses '{var}' which is not defined in any "
                            f"visible cell — possible hidden state from deleted cell or import"
                        ),
                    )
                )

    return warnings
