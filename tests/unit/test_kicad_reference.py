from pathlib import Path
import runpy

import pytest

from circuforge.domain.component_registry import read_passive_registry
from circuforge.synthesis.kicad_rc import export_reference_rc


_ROOT = Path(__file__).resolve().parents[2]
_REGISTRY = _ROOT / "examples/passive-registry-v1.json"
_SCRIPT = _ROOT / "scripts/kicad_reference_rc.py"
_XML = b"""<export><components>
<comp ref="J1"><value>Signal ports</value></comp>
<comp ref="R1"><value>1k</value></comp>
<comp ref="C1"><value>100n</value></comp>
</components><nets>
<net name="/VIN"><node ref="J1" pin="1"/><node ref="R1" pin="1"/></net>
<net name="/VOUT"><node ref="J1" pin="2"/><node ref="R1" pin="2"/><node ref="C1" pin="1"/></net>
<net name="/GND"><node ref="J1" pin="3"/><node ref="C1" pin="2"/></net>
</nets></export>"""


def test_export_embeds_symbols_and_preserves_existing_file(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    target = tmp_path / "reference circuit.kicad_sch"
    export_reference_rc(registry, target)
    original = target.read_bytes()
    for symbol in ("Resistor", "Capacitor", "Ports"):
        assert f'(symbol "CircuForge:{symbol}"'.encode() in original
        assert f'(lib_id "CircuForge:{symbol}")'.encode() in original
    assert b'(project "reference circuit"' in original
    with pytest.raises(FileExistsError):
        export_reference_rc(registry, target)
    assert target.read_bytes() == original


def test_export_rejects_missing_passive_revision(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    filtered = registry.model_copy(update={"components": tuple(
        entry for entry in registry.components if entry.id != "ideal-r-05"
    )})
    target = tmp_path / "unavailable.kicad_sch"
    with pytest.raises(ValueError, match="ideal-r-05 revision 1"):
        export_reference_rc(filtered, target)
    assert not target.exists()


def test_audit_checks_pins_and_values():
    audit = runpy.run_path(str(_SCRIPT))["audit_netlist"]
    assert audit(_XML)["status"] == "passed"
    assert audit(_XML.replace(b'<node ref="C1" pin="1"/>', b''))["status"] == "mismatch"
    assert audit(_XML.replace(b'<value>100n</value>', b'<value>10n</value>'))["status"] == "mismatch"
    with pytest.raises(ValueError, match="Duplicate pin"):
        audit(_XML.replace(b'<node ref="C1" pin="2"/>', b'<node ref="C1" pin="1"/>'))


def test_missing_kicad_reports_blocked(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    target = tmp_path / "reference.kicad_sch"
    export_reference_rc(registry, target)
    verify = runpy.run_path(str(_SCRIPT))["verify_schematic"]
    result = verify(target, str(tmp_path / "missing-kicad-cli"))
    assert result == {"status": "blocked", "reason": "kicad-cli unavailable"}
