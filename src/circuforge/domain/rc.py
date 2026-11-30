"""First-order RC pole and passband for purely resistive terminations."""
import math
from typing import Literal, NamedTuple


class RCShape(NamedTuple):
    pole_resistance_ohm: float
    passband_gain: float

    def cutoff_hz(self, capacitance_f: float) -> float:
        return 1 / (2 * math.pi * self.pole_resistance_ohm * capacitance_f)


def rc_shape(topology: str, resistance_ohm: float, source_ohm: float,
             load: float | Literal["infinite"]) -> RCShape:
    if topology == "rc_lowpass":
        series = source_ohm + resistance_ohm
        if load == "infinite":
            return RCShape(series, 1.0)
        gain = load / (load + series)
        return RCShape(series * gain, gain)
    shunt = resistance_ohm if load == "infinite" else resistance_ohm * load / (resistance_ohm + load)
    total = source_ohm + shunt
    return RCShape(total, shunt / total)
