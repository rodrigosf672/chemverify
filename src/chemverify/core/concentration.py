"""Concentration lineage and dilution chain verification.

Models concentration transformations as a directed graph,
enabling lineage tracking and consistency auditing across
multi-step preparation workflows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from uuid import UUID, uuid4

import networkx as nx

from chemverify.core.dimensions import Quantity, validate_dilution


class TransformationType(Enum):
    DILUTION = "dilution"
    STOCK_PREPARATION = "stock_preparation"
    SERIAL_DILUTION = "serial_dilution"
    PURITY_CORRECTION = "purity_correction"
    MOLECULAR_WEIGHT_CONVERSION = "molecular_weight_conversion"
    ALIQUOT = "aliquot"


@dataclass(frozen=True, slots=True)
class Solution:
    """A solution at a point in time."""

    id: UUID = field(default_factory=uuid4)
    name: str = ""
    concentration: Quantity | None = None
    volume: Quantity | None = None
    solute: str = ""
    solvent: str = "water"
    molecular_weight: Quantity | None = None
    purity: float = 1.0


@dataclass(frozen=True, slots=True)
class ConcentrationTransformation:
    """A single transformation step in a concentration lineage."""

    id: UUID = field(default_factory=uuid4)
    transformation_type: TransformationType = TransformationType.DILUTION
    source: Solution = field(default_factory=Solution)
    result: Solution = field(default_factory=Solution)
    description: str = ""
    cell_index: int | None = None
    line_number: int | None = None


@dataclass(slots=True)
class DilutionChain:
    """A sequence of dilutions forming a verifiable chain."""

    steps: list[ConcentrationTransformation] = field(default_factory=list)
    graph: nx.DiGraph = field(default_factory=nx.DiGraph)

    def add_step(self, step: ConcentrationTransformation) -> None:
        self.steps.append(step)
        self.graph.add_node(step.source.id, solution=step.source)
        self.graph.add_node(step.result.id, solution=step.result)
        self.graph.add_edge(
            step.source.id,
            step.result.id,
            transformation=step,
        )

    def verify_chain(self) -> list[str]:
        """Verify dimensional and numerical consistency of all steps."""
        errors: list[str] = []
        for step in self.steps:
            if step.transformation_type == TransformationType.DILUTION:
                src = step.source
                dst = step.result
                if (
                    src.concentration is not None
                    and src.volume is not None
                    and dst.concentration is not None
                    and dst.volume is not None
                ):
                    check = validate_dilution(
                        src.concentration,
                        src.volume,
                        dst.concentration,
                        dst.volume,
                    )
                    if not check.valid:
                        errors.append(f"Step {step.id}: {check.message}")
        return errors

    def get_lineage(self, solution_id: UUID) -> list[UUID]:
        """Get all ancestor solutions for a given solution."""
        if solution_id not in self.graph:
            return []
        return list(nx.ancestors(self.graph, solution_id))


@dataclass(slots=True)
class ConcentrationGraph:
    """Full concentration dependency graph for a notebook."""

    chains: list[DilutionChain] = field(default_factory=list)
    solutions: dict[UUID, Solution] = field(default_factory=dict)

    def register_solution(self, solution: Solution) -> None:
        self.solutions[solution.id] = solution

    def add_chain(self, chain: DilutionChain) -> None:
        self.chains.append(chain)
        for step in chain.steps:
            self.register_solution(step.source)
            self.register_solution(step.result)

    def verify_all(self) -> dict[str, list[str]]:
        """Verify all chains and return errors by chain index."""
        results: dict[str, list[str]] = {}
        for i, chain in enumerate(self.chains):
            errors = chain.verify_chain()
            if errors:
                results[f"chain_{i}"] = errors
        return results
