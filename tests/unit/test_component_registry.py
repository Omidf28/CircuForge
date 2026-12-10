import json
from pathlib import Path

import pytest

from circuforge.domain.component_registry import MAX_REGISTRY_BYTES, PassiveRegistry, read_passive_registry


MANIFEST = Path(__file__).resolve().parents[2] / "examples/passive-registry-v1.json"


def test_reference_registry_and_revisions():
    registry, raw = read_passive_registry(MANIFEST)
    assert len(registry.components) == 20
    data = json.loads(raw)
    first = data["components"][0]
    data["components"] = [first, {**first, "revision": 2}]
    assert [entry.revision for entry in PassiveRegistry.model_validate(data).components] == [1, 2]
    data["components"][1]["revision"] = 1
    with pytest.raises(ValueError, match="unique"):
        PassiveRegistry.model_validate(data)


@pytest.mark.parametrize("changes", [
    {"nominal": "1\n.include external.cir"},
    {"nominal": float("inf")},
    {"nominal": 0.0001},
    {"unit": "F"},
    {"revision": True},
    {"id": "../device"},
    {"spice_model": "external_subcircuit"},
    {"netlist": ".control"},
    {"pin_map": {"pin_1": "terminal_a", "pin_2": "terminal_a"}},
    {"license": "MIT"},
])
def test_registry_rejects_untyped_or_unsupported_entries(changes):
    data = json.loads(MANIFEST.read_bytes())
    data["components"][0].update(changes)
    with pytest.raises(ValueError):
        PassiveRegistry.model_validate(data)


def test_registry_file_size_is_bounded(tmp_path):
    manifest = tmp_path / "large.json"
    manifest.write_bytes(b" " * (MAX_REGISTRY_BYTES + 1))
    with pytest.raises(ValueError, match="size limit"):
        read_passive_registry(manifest)
