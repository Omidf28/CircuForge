"""Illustrative steady-state temperature rise from a measured power history."""
from dataclasses import asdict, dataclass
import math
from typing import TYPE_CHECKING

from pydantic import Field

from circuforge.domain.specs import Model
from circuforge.synthesis.schematic_ac import branches

if TYPE_CHECKING:
    from circuforge.simulation.meter import MeterCapture


class Limits(Model):
    """Example assumptions, replace with effective values for the actual assembly."""
    tau_s: float = Field(default=20., ge=.001, le=1e6, strict=True, allow_inf_nan=False)
    rated_w: float = Field(default=.25, gt=0, le=1e6, strict=True, allow_inf_nan=False)
    theta_c_per_w: float = Field(default=200., gt=0, le=1e6, strict=True, allow_inf_nan=False)
    max_c: float = Field(default=100., gt=-273.15, le=2000, strict=True, allow_inf_nan=False)
    series_ohm: float | None = Field(default=None, ge=0, le=1e6, strict=True, allow_inf_nan=False)


class Environment(Model):
    ambient_c: float = Field(default=25., gt=-273.15, le=1000, strict=True, allow_inf_nan=False)


@dataclass(frozen=True)
class Estimate:
    basis: str
    limits: Limits | None = None
    loss_w: float | None = None
    temperature_c: float | None = None
    load_percent: float | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class ThermalReport:
    ambient_c: float
    parts: dict[str, Estimate]

    def summary(self) -> dict:
        return {
            "model": "Steady state if full-capture average loss persists. Example limits unless edited.",
            "ambient_c": self.ambient_c,
            "parts": {ref: {**asdict(row), "limits": row.limits.model_dump() if row.limits else None}
                      for ref, row in self.parts.items()},
        }


def estimate(loss_w: float, basis: str, ambient_c: float, limits: Limits) -> Estimate:
    temp = ambient_c + loss_w * limits.theta_c_per_w
    load = 100 * loss_w / limits.rated_w
    if loss_w < 0 or not all(math.isfinite(n) for n in (temp, load)):
        raise ValueError("Loss or temperature outside the model range")
    warnings = []
    if loss_w >= limits.rated_w:
        warnings.append("Power limit")
    elif load >= 80:
        warnings.append("Near limit")
    if temp >= limits.max_c:
        warnings.append("Hot")
    return Estimate(basis, limits, loss_w, temp, load, tuple(warnings))


def thermal_report(capture: "MeterCapture", *, ambient_c: float = 25.,
                   overrides: dict[str, Limits] | None = None) -> ThermalReport:
    """Project heat only where an electrical loss model is available."""
    ambient_c = Environment(ambient_c=ambient_c).ambient_c
    overrides = overrides or {}
    parts = {part.ref: part for part in branches(capture.sheet, transient=True)}
    supported = {ref for ref in parts if ref[0] in "RDQMCL"}
    if not supported.issuperset(overrides):
        raise ValueError("Choose a part with a loss model")
    rows = {}
    for ref, power in capture.power.items():
        kind = ref[0]
        if kind in "TWSB":
            rows[ref] = Estimate("No thermal model")
            continue
        if ref not in supported:
            rows[ref] = Estimate("Unknown rail loss" if kind == "U" else "Source")
            continue
        limits = Limits.model_validate(overrides[ref].model_dump()) if ref in overrides else Limits()
        if kind not in "CL" and limits.series_ohm is not None:
            raise ValueError("Series loss applies only to capacitors and inductors")
        if kind in "RCL":
            # C and L terminal work includes reversible storage. Model only
            # user-specified winding or equivalent series resistance as heat.
            resistance = parts[ref].value if kind == "R" else limits.series_ohm
            if resistance is None:
                rows[ref] = Estimate("Set ESR" if kind == "C" else "Set DCR", limits)
                continue
            rms = capture.readings(capture.current(ref + ".1"))["rms"]
            loss = rms * rms * resistance
            basis = {"R": "I_rms² R", "C": "I_rms² ESR", "L": "I_rms² DCR"}[kind]
        else:
            # The fixed D and Q templates have no dynamic charge-storage model.
            if power < 0:
                rows[ref] = Estimate("Net delivery", limits)
                continue
            loss = power
            basis = "Mean terminal watts"
        rows[ref] = estimate(loss, basis, ambient_c, limits)
    return ThermalReport(ambient_c, rows)
