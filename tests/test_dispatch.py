import pytest

from dispatch import dispatch


def test_picks_the_nearest_driver():
    # Order 1 is at (3571, 9241). Drivers are at (0, 0) and (7919, 6101).
    # Order 0 is at (0, 0), right where driver 0 is.
    assert dispatch("python", 2, 2)[0] == 0 + (7919 - 3571) + (9241 - 6101)


@pytest.mark.parametrize("name", ["java", "rust"])
def test_same_answer_as_python(name, request):
    if name == "java":
        request.getfixturevalue("java")
    assert dispatch(name, 200, 500)[0] == dispatch("python", 200, 500)[0]
