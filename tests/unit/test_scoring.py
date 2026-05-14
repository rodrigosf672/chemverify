"""Tests for reproducibility scoring."""

from chemverify.notebook.parser import CellInfo
from chemverify.scoring.reproducibility import (
    compute_reproducibility_score,
    score_cell_completeness,
    score_execution_linearity,
)


class TestExecutionLinearityScoring:
    def test_perfect_linearity(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=2),
            CellInfo(index=2, cell_type="code", source="z = 3", execution_count=3),
        ]
        score = score_execution_linearity(cells)
        assert score.score == 1.0

    def test_out_of_order_penalty(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=3),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=1),
        ]
        score = score_execution_linearity(cells)
        assert score.score < 1.0


class TestCellCompleteness:
    def test_all_executed(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=2),
        ]
        score = score_cell_completeness(cells)
        assert score.score == 1.0

    def test_partial_execution(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=None),
        ]
        score = score_cell_completeness(cells)
        assert score.score == 0.5


class TestCompositeScore:
    def test_perfect_notebook(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = x + 1", execution_count=2),
            CellInfo(index=2, cell_type="code", source="z = y * 2", execution_count=3),
        ]
        score = compute_reproducibility_score(cells)
        assert score.overall_score >= 0.9
        assert score.grade == "A"
        assert score.risk_level == "low"

    def test_problematic_notebook(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=5),
            CellInfo(index=1, cell_type="code", source="y = mystery", execution_count=2),
            CellInfo(index=2, cell_type="code", source="z = 3", execution_count=None),
        ]
        score = compute_reproducibility_score(cells)
        assert score.overall_score < 0.8
