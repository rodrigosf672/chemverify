"""Notebook parsing and structural analysis.

Extracts cell metadata, execution counts, source code,
and outputs from Jupyter notebooks for downstream analysis.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

import nbformat


@dataclass(frozen=True, slots=True)
class CellInfo:
    """Parsed information about a single notebook cell."""

    index: int
    cell_type: str
    source: str
    execution_count: int | None = None
    has_output: bool = False
    output_count: int = 0
    is_empty: bool = False


@dataclass(frozen=True, slots=True)
class NotebookStructure:
    """Structural representation of a parsed notebook."""

    path: Path
    kernel_spec: str
    language: str
    cell_count: int
    cells: list[CellInfo]
    nbformat_version: tuple[int, int]


def parse_notebook(path: Path) -> NotebookStructure:
    """Parse a notebook file into a structural representation."""
    nb = nbformat.read(path, as_version=4)

    kernel_spec = nb.metadata.get("kernelspec", {}).get("name", "unknown")
    language = nb.metadata.get("kernelspec", {}).get("language", "python")

    cells: list[CellInfo] = []
    for i, cell in enumerate(nb.cells):
        source = cell.source.strip()
        cells.append(
            CellInfo(
                index=i,
                cell_type=cell.cell_type,
                source=source,
                execution_count=cell.get("execution_count"),
                has_output=bool(cell.get("outputs")),
                output_count=len(cell.get("outputs", [])),
                is_empty=len(source) == 0,
            )
        )

    return NotebookStructure(
        path=path,
        kernel_spec=kernel_spec,
        language=language,
        cell_count=len(cells),
        cells=cells,
        nbformat_version=(nb.nbformat, nb.nbformat_minor),
    )


@dataclass(slots=True)
class VariableAssignment:
    """A variable assignment extracted from notebook source."""

    name: str
    cell_index: int
    line_number: int
    source_fragment: str


@dataclass(slots=True)
class DependencyInfo:
    """Variable dependency information for a cell."""

    cell_index: int
    defines: list[str] = field(default_factory=list)
    uses: list[str] = field(default_factory=list)


def extract_variable_assignments(cell: CellInfo) -> list[VariableAssignment]:
    """Extract variable assignments from a code cell via AST analysis."""
    if cell.cell_type != "code" or cell.is_empty:
        return []

    assignments: list[VariableAssignment] = []
    try:
        tree = ast.parse(cell.source)
    except SyntaxError:
        return []

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    line = (
                        cell.source.splitlines()[node.lineno - 1]
                        if node.lineno <= len(cell.source.splitlines())
                        else ""
                    )
                    assignments.append(
                        VariableAssignment(
                            name=target.id,
                            cell_index=cell.index,
                            line_number=node.lineno,
                            source_fragment=line.strip(),
                        )
                    )
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            line = (
                cell.source.splitlines()[node.lineno - 1]
                if node.lineno <= len(cell.source.splitlines())
                else ""
            )
            assignments.append(
                VariableAssignment(
                    name=node.target.id,
                    cell_index=cell.index,
                    line_number=node.lineno,
                    source_fragment=line.strip(),
                )
            )

    return assignments


def build_dependency_graph(cells: list[CellInfo]) -> list[DependencyInfo]:
    """Build inter-cell variable dependency information."""
    deps: list[DependencyInfo] = []

    for cell in cells:
        if cell.cell_type != "code" or cell.is_empty:
            continue

        try:
            tree = ast.parse(cell.source)
        except SyntaxError:
            deps.append(DependencyInfo(cell_index=cell.index))
            continue

        defines: list[str] = []
        uses: list[str] = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        defines.append(target.id)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                uses.append(node.id)

        deps.append(
            DependencyInfo(
                cell_index=cell.index,
                defines=defines,
                uses=uses,
            )
        )

    return deps
