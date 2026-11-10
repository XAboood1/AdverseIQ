import pytest

from evaluation.safety_checks import CHECKS


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "identifier,group,description,check,variant", CHECKS, ids=[row[0] for row in CHECKS]
)
async def test_targeted_software_safety_control(
    identifier, group, description, check, variant
):
    assert await check(variant)
