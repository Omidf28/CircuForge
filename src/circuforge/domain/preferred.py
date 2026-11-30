"""Nominal preferred values for the supported physical component range."""
from bisect import bisect_left, bisect_right

# IEC 60063 E24 values include departures from a rounded geometric progression.
_E24_SIGNIFICANDS = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30,
                     33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91)
# Parse each decimal once so bounds and exact nominal SI inputs round identically.
_E24 = tuple(float(f"{value}e{exponent}") for exponent in range(-16, 12)
             for value in _E24_SIGNIFICANDS)


def e24_values(minimum: float, maximum: float) -> tuple[float, ...]:
    """Return the sorted nominal values inside inclusive, validated bounds."""
    return _E24[bisect_left(_E24, minimum):bisect_right(_E24, maximum)]
