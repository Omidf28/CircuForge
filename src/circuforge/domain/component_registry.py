"""Versioned records for ideal two-terminal passive components."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator

from circuforge.domain.specs import Model, Positive

MAX_REGISTRY_BYTES = 64 * 1024
MAX_COMPONENTS = 20
_VALUE_RANGES = {
    "resistor": ("ohm", 1e-3, 1e12),
    "capacitor": ("F", 1e-15, 1.0),
    "inductor": ("H", 1e-12, 1e3),
}
Terminal = Literal["terminal_a", "terminal_b"]


class PassivePins(Model):
    pin_1: Terminal
    pin_2: Terminal

    @model_validator(mode="after")
    def distinct_terminals(self):
        if self.pin_1 == self.pin_2:
            raise ValueError("Both terminals must map to distinct pins")
        return self


class PassiveComponent(Model):
    id: Annotated[str, Field(strict=True, pattern=r"^[a-z][a-z0-9-]{0,47}$")]
    revision: Annotated[int, Field(strict=True, ge=1, le=9999)]
    kind: Literal["resistor", "capacitor", "inductor"]
    nominal: Positive
    unit: Literal["ohm", "F", "H"]
    spice_model: Literal["ngspice_builtin_ideal"]
    pin_map: PassivePins
    origin: Literal["circuForge_ideal_reference"]
    license: Literal["NOASSERTION"]

    @model_validator(mode="after")
    def check_nominal(self):
        unit, low, high = _VALUE_RANGES[self.kind]
        if self.unit != unit:
            raise ValueError(f"{self.kind} nominal must use {unit}")
        if not low <= self.nominal <= high:
            raise ValueError(f"{self.kind} nominal must be in [{low}, {high}] {unit}")
        return self


class PassiveRegistry(Model):
    schema_version: Literal["circuforge-passive-registry-v1"]
    components: Annotated[tuple[PassiveComponent, ...], Field(min_length=1, max_length=MAX_COMPONENTS)]

    @model_validator(mode="after")
    def unique_revisions(self):
        keys = {(component.id, component.revision) for component in self.components}
        if len(keys) != len(self.components):
            raise ValueError("Component IDs and revisions must be unique as pairs")
        return self


def read_passive_registry(path: Path) -> tuple[PassiveRegistry, bytes]:
    """Validate a bounded manifest and return the exact bytes for provenance."""
    with path.open("rb") as stream:
        data = stream.read(MAX_REGISTRY_BYTES + 1)
    if len(data) > MAX_REGISTRY_BYTES:
        raise ValueError("Passive registry exceeds the input size limit")
    return PassiveRegistry.model_validate_json(data), data
