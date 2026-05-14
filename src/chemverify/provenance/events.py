"""Provenance event model.

Defines the event schema for tracking scientific computation provenance
including concentration lineage, execution events, and environment state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4


class EventType(Enum):
    NOTEBOOK_EXECUTION = "notebook_execution"
    CELL_EXECUTION = "cell_execution"
    CONCENTRATION_DEFINED = "concentration_defined"
    DILUTION_PERFORMED = "dilution_performed"
    UNIT_CONVERSION = "unit_conversion"
    MOLECULAR_WEIGHT_APPLIED = "molecular_weight_applied"
    PURITY_CORRECTION = "purity_correction"
    ENVIRONMENT_SNAPSHOT = "environment_snapshot"
    VARIABLE_ASSIGNMENT = "variable_assignment"
    STALENESS_DETECTED = "staleness_detected"
    DIMENSIONAL_VIOLATION = "dimensional_violation"


@dataclass(frozen=True, slots=True)
class ProvenanceEvent:
    """A single provenance event in the computation lineage."""

    id: UUID = field(default_factory=uuid4)
    event_type: EventType = EventType.CELL_EXECUTION
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    notebook_path: str = ""
    cell_index: int | None = None
    line_number: int | None = None
    data: dict[str, Any] = field(default_factory=dict)
    parent_event_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ConcentrationEvent:
    """Event recording a concentration definition or transformation."""

    id: UUID = field(default_factory=uuid4)
    event_type: EventType = EventType.CONCENTRATION_DEFINED
    variable_name: str = ""
    magnitude: float = 0.0
    unit: str = ""
    solute: str = ""
    source_variable: str | None = None
    cell_index: int | None = None
    line_number: int | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class DilutionEvent:
    """Event recording a dilution operation."""

    id: UUID = field(default_factory=uuid4)
    source_concentration: float = 0.0
    source_concentration_unit: str = ""
    source_volume: float = 0.0
    source_volume_unit: str = ""
    result_concentration: float = 0.0
    result_concentration_unit: str = ""
    result_volume: float = 0.0
    result_volume_unit: str = ""
    is_consistent: bool = False
    cell_index: int | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class EnvironmentSnapshot:
    """Snapshot of the computational environment at a point in time."""

    id: UUID = field(default_factory=uuid4)
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    python_version: str = ""
    kernel_name: str = ""
    packages: dict[str, str] = field(default_factory=dict)
    platform: str = ""
    notebook_path: str = ""


@dataclass(slots=True)
class ProvenanceLog:
    """Ordered log of provenance events for a notebook session."""

    events: list[ProvenanceEvent] = field(default_factory=list)
    concentration_events: list[ConcentrationEvent] = field(default_factory=list)
    dilution_events: list[DilutionEvent] = field(default_factory=list)
    environment: EnvironmentSnapshot | None = None

    def record(self, event: ProvenanceEvent) -> None:
        self.events.append(event)

    def record_concentration(self, event: ConcentrationEvent) -> None:
        self.concentration_events.append(event)

    def record_dilution(self, event: DilutionEvent) -> None:
        self.dilution_events.append(event)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full provenance log to a dictionary."""
        return {
            "events": [
                {
                    "id": str(e.id),
                    "type": e.event_type.value,
                    "timestamp": e.timestamp.isoformat(),
                    "notebook_path": e.notebook_path,
                    "cell_index": e.cell_index,
                    "data": e.data,
                }
                for e in self.events
            ],
            "concentration_events": [
                {
                    "id": str(e.id),
                    "type": e.event_type.value,
                    "variable": e.variable_name,
                    "magnitude": e.magnitude,
                    "unit": e.unit,
                    "solute": e.solute,
                    "cell_index": e.cell_index,
                }
                for e in self.concentration_events
            ],
            "dilution_events": [
                {
                    "id": str(e.id),
                    "source_c": f"{e.source_concentration} {e.source_concentration_unit}",
                    "source_v": f"{e.source_volume} {e.source_volume_unit}",
                    "result_c": f"{e.result_concentration} {e.result_concentration_unit}",
                    "result_v": f"{e.result_volume} {e.result_volume_unit}",
                    "consistent": e.is_consistent,
                    "cell_index": e.cell_index,
                }
                for e in self.dilution_events
            ],
            "environment": {
                "python_version": self.environment.python_version,
                "kernel": self.environment.kernel_name,
                "packages": self.environment.packages,
                "platform": self.environment.platform,
            }
            if self.environment
            else None,
        }
