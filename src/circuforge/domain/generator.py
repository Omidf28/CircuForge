"""Bounded function generator. Amplitude is half the peak-to-peak voltage."""
from typing import Literal, Self, get_args

from pydantic import Field, model_validator

from circuforge.domain.specs import Model


Waveform = Literal["Sine", "Pulse", "Triangle", "Sawtooth"]
WAVEFORMS = get_args(Waveform)


class Generator(Model):
    waveform: Waveform = "Sine"
    cycles: int = Field(default=4, strict=True, ge=4, le=16)
    frequency_hz: float = Field(default=1000, strict=True, ge=1, le=1e6, allow_inf_nan=False)
    amplitude_v: float = Field(default=5, strict=True, ge=.001, le=10, allow_inf_nan=False)
    offset_v: float = Field(default=0, strict=True, ge=-10, le=10, allow_inf_nan=False)
    duty_percent: float = Field(default=50, strict=True, ge=1, le=99, allow_inf_nan=False)

    @model_validator(mode="after")
    def limits(self) -> Self:
        if abs(self.offset_v) + self.amplitude_v > 10:
            raise ValueError("Both signal peaks must stay between -10 and +10 V")
        if self.waveform != "Pulse" and self.duty_percent != 50:
            raise ValueError("Duty cycle applies to Pulse only")
        return self

    @property
    def period(self) -> float:
        return 1 / self.frequency_hz

    @property
    def delay_fraction(self) -> float:
        # Keep both edges inside the period, even at 99% duty.
        return min(.1, (1 - self.duty_percent / 100) / 2)

    @classmethod
    def preset(cls, waveform: str) -> Self:
        if waveform == "Pulse":
            return cls(waveform="Pulse", amplitude_v=2.5, offset_v=2.5)
        return cls(waveform=waveform)


def validated_generator(drive: Generator | str) -> Generator:
    if isinstance(drive, Generator):
        return Generator.model_validate(drive.model_dump(warnings=False))
    return Generator.preset(drive)
