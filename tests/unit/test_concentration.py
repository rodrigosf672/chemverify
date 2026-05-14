"""Tests for concentration lineage and dilution chain verification."""

from chemverify.core.concentration import (
    ConcentrationTransformation,
    DilutionChain,
    Solution,
    TransformationType,
)
from chemverify.core.dimensions import Quantity


class TestDilutionChain:
    def test_valid_serial_dilution(self):
        chain = DilutionChain()

        chain.add_step(
            ConcentrationTransformation(
                transformation_type=TransformationType.DILUTION,
                source=Solution(
                    name="stock",
                    concentration=Quantity(1.0, "molar"),
                    volume=Quantity(1.0, "mL"),
                ),
                result=Solution(
                    name="dilution_1",
                    concentration=Quantity(0.1, "molar"),
                    volume=Quantity(10.0, "mL"),
                ),
            )
        )

        errors = chain.verify_chain()
        assert errors == []

    def test_invalid_dilution_detected(self):
        chain = DilutionChain()

        chain.add_step(
            ConcentrationTransformation(
                transformation_type=TransformationType.DILUTION,
                source=Solution(
                    name="stock",
                    concentration=Quantity(1.0, "molar"),
                    volume=Quantity(1.0, "mL"),
                ),
                result=Solution(
                    name="dilution_1",
                    concentration=Quantity(0.5, "molar"),
                    volume=Quantity(10.0, "mL"),
                ),
            )
        )

        errors = chain.verify_chain()
        assert len(errors) == 1

    def test_lineage_tracking(self):
        chain = DilutionChain()

        s1 = Solution(
            name="stock", concentration=Quantity(1.0, "molar"), volume=Quantity(10.0, "mL")
        )
        s2 = Solution(name="d1", concentration=Quantity(0.1, "molar"), volume=Quantity(100.0, "mL"))
        s3 = Solution(
            name="d2", concentration=Quantity(0.01, "molar"), volume=Quantity(100.0, "mL")
        )

        chain.add_step(
            ConcentrationTransformation(
                transformation_type=TransformationType.DILUTION,
                source=s1,
                result=s2,
            )
        )
        chain.add_step(
            ConcentrationTransformation(
                transformation_type=TransformationType.DILUTION,
                source=s2,
                result=s3,
            )
        )

        ancestors = chain.get_lineage(s3.id)
        assert s1.id in ancestors
        assert s2.id in ancestors
