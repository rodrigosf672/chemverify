"""Tests for notebook parsing and dependency analysis."""

from pathlib import Path

import pytest

from chemverify.notebook.parser import (
    CellInfo,
    build_dependency_graph,
    extract_variable_assignments,
    parse_notebook,
)

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


class TestCellParsing:
    def test_extract_simple_assignment(self):
        cell = CellInfo(
            index=0,
            cell_type="code",
            source="concentration = 0.1",
            execution_count=1,
        )
        assignments = extract_variable_assignments(cell)
        assert len(assignments) == 1
        assert assignments[0].name == "concentration"

    def test_extract_multiple_assignments(self):
        cell = CellInfo(
            index=0,
            cell_type="code",
            source="c1 = 1.0\nv1 = 10.0\nc2 = c1 * v1 / v2",
            execution_count=1,
        )
        assignments = extract_variable_assignments(cell)
        names = [a.name for a in assignments]
        assert "c1" in names
        assert "v1" in names
        assert "c2" in names

    def test_skip_markdown_cells(self):
        cell = CellInfo(
            index=0,
            cell_type="markdown",
            source="# This is a header",
        )
        assignments = extract_variable_assignments(cell)
        assert assignments == []

    def test_skip_empty_cells(self):
        cell = CellInfo(
            index=0,
            cell_type="code",
            source="",
            is_empty=True,
        )
        assignments = extract_variable_assignments(cell)
        assert assignments == []

    def test_handle_syntax_error(self):
        cell = CellInfo(
            index=0,
            cell_type="code",
            source="this is not valid python {{{",
            execution_count=1,
        )
        assignments = extract_variable_assignments(cell)
        assert assignments == []


class TestDependencyGraph:
    def test_simple_dependency(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="x = 1", execution_count=1),
            CellInfo(index=1, cell_type="code", source="y = x + 1", execution_count=2),
        ]
        deps = build_dependency_graph(cells)
        assert "x" in deps[0].defines
        assert "x" in deps[1].uses

    def test_no_cross_cell_false_positive(self):
        cells = [
            CellInfo(index=0, cell_type="code", source="a = 1\nb = a + 1", execution_count=1),
        ]
        deps = build_dependency_graph(cells)
        assert "a" in deps[0].defines
        assert "b" in deps[0].defines


class TestNotebookParsing:
    def test_parse_fixture(self):
        fixture = FIXTURES_DIR / "simple_dilution.ipynb"
        if not fixture.exists():
            pytest.skip("Fixture not yet created")
        structure = parse_notebook(fixture)
        assert structure.cell_count > 0
        assert structure.language == "python"
