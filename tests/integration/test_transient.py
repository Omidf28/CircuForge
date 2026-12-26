"""Independent transient checks for energy storage in edited drawings."""
import numpy as np
import pytest

from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_examples import half_wave
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.transient import measure_transient


@pytest.mark.integration
def test_rc_startup_and_filtered_rectifier(tmp_path):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    rc = two_stage().remove("R2").remove("C2").connect("R1.2", "J1.2")
    r = measure_transient(rc, tmp_path / "rc", spice, drive="Sine")
    w, tau, t = 2*np.pi*1000, 1e-4, r.time_s
    expected = 5*(np.sin(w*t) - w*tau*np.cos(w*t) + w*tau*np.exp(-t/tau)) / (1+(w*tau)**2)
    np.testing.assert_allclose(r.vout, expected, atol=1e-4, rtol=0)
    sheet = half_wave().add("C", (4, 2)).edit("C1", value="1u")
    sheet = sheet.connect("C1.1", "J1.2").connect("C1.2", "J1.3")
    result = measure_transient(sheet, tmp_path / "filtered", spice, drive="Sine")
    last = result.vout[result.time_s > .003]
    assert 1.89 < min(last) < 1.92
    assert 4.29 < max(last) < 4.32
