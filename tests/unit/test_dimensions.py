"""Tests for the dimensional analysis engine."""

from chemverify.core.dimensions import (
    DimensionalContext,
    DimensionClass,
    Quantity,
    check_dimensional_consistency,
    validate_dilution,
)


class TestQuantity:
    def test_molarity_dimension_class(self):
        q = Quantity(magnitude=0.1, unit="molar")
        assert q.dimension_class == DimensionClass.CONCENTRATION

    def test_volume_dimension_class(self):
        q = Quantity(magnitude=50.0, unit="mL")
        assert q.dimension_class == DimensionClass.VOLUME

    def test_mass_dimension_class(self):
        q = Quantity(magnitude=5.0, unit="g")
        assert q.dimension_class == DimensionClass.MASS

    def test_compatible_units(self):
        q1 = Quantity(magnitude=1.0, unit="molar")
        q2 = Quantity(magnitude=500.0, unit="millimolar")
        assert q1.is_compatible(q2)

    def test_incompatible_units(self):
        q1 = Quantity(magnitude=1.0, unit="molar")
        q2 = Quantity(magnitude=50.0, unit="mL")
        assert not q1.is_compatible(q2)

    def test_unit_conversion(self):
        q = Quantity(magnitude=1.0, unit="molar")
        converted = q.to("millimolar")
        assert abs(converted.magnitude - 1000.0) < 1e-10

    def test_mass_concentration(self):
        q = Quantity(magnitude=10.0, unit="mg/mL")
        assert q.dimension_class == DimensionClass.MASS_CONCENTRATION


class TestDimensionalConsistency:
    def test_compatible_concentrations(self):
        lhs = Quantity(magnitude=0.1, unit="molar")
        rhs = Quantity(magnitude=100.0, unit="millimolar")
        result = check_dimensional_consistency(lhs, rhs)
        assert result.valid

    def test_incompatible_dimensions(self):
        lhs = Quantity(magnitude=0.1, unit="molar")
        rhs = Quantity(magnitude=50.0, unit="mL")
        result = check_dimensional_consistency(lhs, rhs)
        assert not result.valid
        assert "mismatch" in result.message.lower()


class TestDilutionValidation:
    def test_valid_dilution(self):
        c1 = Quantity(magnitude=1.0, unit="molar")
        v1 = Quantity(magnitude=10.0, unit="mL")
        c2 = Quantity(magnitude=0.1, unit="molar")
        v2 = Quantity(magnitude=100.0, unit="mL")
        result = validate_dilution(c1, v1, c2, v2)
        assert result.valid

    def test_invalid_dilution_numerically(self):
        c1 = Quantity(magnitude=1.0, unit="molar")
        v1 = Quantity(magnitude=10.0, unit="mL")
        c2 = Quantity(magnitude=0.5, unit="molar")
        v2 = Quantity(magnitude=100.0, unit="mL")
        result = validate_dilution(c1, v1, c2, v2)
        assert not result.valid

    def test_invalid_dilution_dimensional(self):
        c1 = Quantity(magnitude=1.0, unit="molar")
        v1 = Quantity(magnitude=10.0, unit="mL")
        c2 = Quantity(magnitude=10.0, unit="mg/mL")
        v2 = Quantity(magnitude=100.0, unit="mL")
        result = validate_dilution(c1, v1, c2, v2)
        assert not result.valid

    def test_serial_dilution_consistency(self):
        steps = [
            (1.0, 1.0, 0.1, 10.0),
            (0.1, 1.0, 0.01, 10.0),
            (0.01, 1.0, 0.001, 10.0),
        ]
        for c1_mag, v1_mag, c2_mag, v2_mag in steps:
            result = validate_dilution(
                Quantity(c1_mag, "molar"),
                Quantity(v1_mag, "mL"),
                Quantity(c2_mag, "molar"),
                Quantity(v2_mag, "mL"),
            )
            assert result.valid


class TestDimensionalContext:
    def test_consistent_reassignment(self):
        ctx = DimensionalContext()
        ctx.check_assignment("stock", Quantity(1.0, "molar"))
        result = ctx.check_assignment("stock", Quantity(500.0, "millimolar"))
        assert result.valid

    def test_inconsistent_reassignment(self):
        ctx = DimensionalContext()
        ctx.check_assignment("stock", Quantity(1.0, "molar"))
        result = ctx.check_assignment("stock", Quantity(50.0, "mL"))
        assert not result.valid
        assert len(ctx.violations) == 1
