import pytest

from urjanetra.domain.format import format_inr, format_number_in


@pytest.mark.parametrize(
    ("value", "text"),
    [(340000, "₹3,40,000"), (1234567, "₹12,34,567"), (70.4, "₹70"), (70.5, "₹71"), (999, "₹999")],
)
def test_format_inr(value: float, text: str) -> None:
    assert format_inr(value) == text


@pytest.mark.parametrize(
    ("value", "decimals", "text"),
    [
        (222800, 0, "2,22,800"),
        (2.25, 1, "2.3"),
        (-1500, 0, "-1,500"),
        (12345678.9, 1, "1,23,45,678.9"),
    ],
)
def test_format_number_in(value: float, decimals: int, text: str) -> None:
    assert format_number_in(value, decimals) == text
