"""Symbolic dimensional analysis engine.

Provides unit propagation, dimensional consistency checking, and
concentration transformation validation using Pint as the underlying
unit registry with chemistry-specific extensions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Self

import pint

_ureg = pint.UnitRegistry()
_ureg.define("molar = mol / liter = M")
_ureg.define("millimolar = millimol / liter = mM")
_ureg.define("micromolar = micromol / liter = uM = µM")
_ureg.define("nanomolar = nanomol / liter = nM")


class DimensionClass(Enum):
    MASS = "mass"
    VOLUME = "volume"
    AMOUNT = "amount"
    CONCENTRATION = "concentration"
    MASS_CONCENTRATION = "mass_concentration"
    DIMENSIONLESS = "dimensionless"
    TIME = "time"
    TEMPERATURE = "temperature"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Quantity:
    """An immutable physical quantity with magnitude and unit."""

    magnitude: float
    unit: str

    @property
    def pint_quantity(self) -> pint.Quantity:
        return _ureg.Quantity(self.magnitude, self.unit)

    @property
    def dimension_class(self) -> DimensionClass:
        q = self.pint_quantity
        dim = q.dimensionality
        if dim == {"[length]": 3}:
            return DimensionClass.VOLUME
        if dim == {"[mass]": 1}:
            return DimensionClass.MASS
        if dim == {"[substance]": 1}:
            return DimensionClass.AMOUNT
        if dim == {"[substance]": 1, "[length]": -3}:
            return DimensionClass.CONCENTRATION
        if dim == {"[mass]": 1, "[length]": -3}:
            return DimensionClass.MASS_CONCENTRATION
        if dim == {}:
            return DimensionClass.DIMENSIONLESS
        if dim == {"[time]": 1}:
            return DimensionClass.TIME
        if dim == {"[temperature]": 1}:
            return DimensionClass.TEMPERATURE
        return DimensionClass.UNKNOWN

    def to(self, target_unit: str) -> Self:
        converted = self.pint_quantity.to(target_unit)
        return self.__class__(magnitude=converted.magnitude, unit=target_unit)

    def is_compatible(self, other: Quantity) -> bool:
        return self.pint_quantity.is_compatible_with(other.pint_quantity)


@dataclass(frozen=True, slots=True)
class DimensionalCheck:
    """Result of a dimensional consistency check."""

    valid: bool
    lhs: Quantity
    rhs: Quantity
    message: str


@dataclass(slots=True)
class DimensionalContext:
    """Tracks dimensional state across a sequence of operations."""

    quantities: dict[str, Quantity] = field(default_factory=dict)
    violations: list[DimensionalCheck] = field(default_factory=list)

    def assign(self, name: str, quantity: Quantity) -> None:
        self.quantities[name] = quantity

    def check_assignment(self, name: str, quantity: Quantity) -> DimensionalCheck:
        if name in self.quantities:
            existing = self.quantities[name]
            if not existing.is_compatible(quantity):
                check = DimensionalCheck(
                    valid=False,
                    lhs=existing,
                    rhs=quantity,
                    message=(
                        f"Variable '{name}' reassigned with incompatible dimensions: "
                        f"{existing.unit} ({existing.dimension_class.value}) vs "
                        f"{quantity.unit} ({quantity.dimension_class.value})"
                    ),
                )
                self.violations.append(check)
                return check
        self.assign(name, quantity)
        return DimensionalCheck(valid=True, lhs=quantity, rhs=quantity, message="OK")


def check_dimensional_consistency(lhs: Quantity, rhs: Quantity) -> DimensionalCheck:
    """Check whether two quantities are dimensionally compatible."""
    if lhs.is_compatible(rhs):
        return DimensionalCheck(
            valid=True,
            lhs=lhs,
            rhs=rhs,
            message=(
                f"Compatible: {lhs.unit} and {rhs.unit} "
                f"share dimension {lhs.dimension_class.value}"
            ),
        )
    return DimensionalCheck(
        valid=False,
        lhs=lhs,
        rhs=rhs,
        message=(
            f"Dimensional mismatch: {lhs.unit} ({lhs.dimension_class.value}) "
            f"is incompatible with {rhs.unit} ({rhs.dimension_class.value})"
        ),
    )


def validate_dilution(c1: Quantity, v1: Quantity, c2: Quantity, v2: Quantity) -> DimensionalCheck:
    """Validate C1*V1 = C2*V2 dimensional consistency."""
    if not c1.is_compatible(c2):
        return DimensionalCheck(
            valid=False,
            lhs=c1,
            rhs=c2,
            message=f"Concentration units incompatible: {c1.unit} vs {c2.unit}",
        )
    if not v1.is_compatible(v2):
        return DimensionalCheck(
            valid=False,
            lhs=v1,
            rhs=v2,
            message=f"Volume units incompatible: {v1.unit} vs {v2.unit}",
        )

    lhs_product = c1.pint_quantity * v1.pint_quantity
    rhs_product = c2.pint_quantity * v2.pint_quantity

    lhs_converted = lhs_product.to(rhs_product.units)
    ratio = abs(lhs_converted.magnitude - rhs_product.magnitude) / max(
        abs(rhs_product.magnitude), 1e-30
    )

    if ratio > 1e-6:
        return DimensionalCheck(
            valid=False,
            lhs=c1,
            rhs=c2,
            message=(
                f"Dilution equation C1*V1 != C2*V2: "
                f"{lhs_converted.magnitude:.6g} != {rhs_product.magnitude:.6g} "
                f"(relative error: {ratio:.2e})"
            ),
        )

    return DimensionalCheck(
        valid=True,
        lhs=c1,
        rhs=c2,
        message="Dilution equation C1*V1 = C2*V2 is dimensionally and numerically consistent",
    )
