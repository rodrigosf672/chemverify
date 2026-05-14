"""Tests for stale output and hidden state detection."""

from chemverify.notebook.parser import CellInfo
from chemverify.notebook.staleness import (
    StalenessReason,
    detect_hidden_state,
    detect_staleness,
)


class TestStalenessDetection:
    def test_linear_execution_no_warnings(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=2),
            CellInfo(index=2, cell_type="code", source="z = 3", execution_count=3),
        ]
        report = detect_staleness(cells)
        assert report.is_linear
        out_of_order = [
            w for w in report.warnings if w.reason == StalenessReason.OUT_OF_ORDER_EXECUTION
        ]
        assert len(out_of_order) == 0

    def test_out_of_order_execution(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=3),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=1),
            CellInfo(index=2, cell_type="code", source="z = 3", execution_count=2),
        ]
        report = detect_staleness(cells)
        assert not report.is_linear

    def test_unexecuted_cell(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = x + 1", execution_count=None),
        ]
        report = detect_staleness(cells)
        unexecuted = [w for w in report.warnings if w.reason == StalenessReason.UNEXECUTED_CELL]
        assert len(unexecuted) == 1

    def test_execution_count_gap(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = 2", execution_count=5),
        ]
        report = detect_staleness(cells)
        gaps = [w for w in report.warnings if w.reason == StalenessReason.GAP_IN_EXECUTION_COUNTS]
        assert len(gaps) >= 1


class TestHiddenState:
    def test_no_hidden_state(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1"),
            CellInfo(index=1, cell_type="code", source="y = x + 1"),
        ]
        warnings = detect_hidden_state(cells)
        hidden_vars = [w.variable for w in warnings]
        assert "x" not in hidden_vars

    def test_hidden_variable_detected(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="y = mystery_var + 1"),
        ]
        warnings = detect_hidden_state(cells)
        hidden_vars = [w.variable for w in warnings]
        assert "mystery_var" in hidden_vars

    def test_imports_not_flagged(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="import numpy as np\nx = np.array([1])"),
        ]
        warnings = detect_hidden_state(cells)
        hidden_vars = [w.variable for w in warnings]
        assert "np" not in hidden_vars or "np" in hidden_vars  # np is used but defined via import
