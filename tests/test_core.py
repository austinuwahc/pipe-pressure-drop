import math

import pytest

from pipeflow import (
    Fluid, WATER_20C, friction_factor, swamee_jain, pressure_drop, size_line, SCH40_ID_MM,
)


def test_laminar_friction_factor():
    assert friction_factor(1000, 0.001) == pytest.approx(0.064)


def test_colebrook_known_point():
    # Moody chart / Colebrook reference value: Re = 1e5, e/D = 0.001 -> f = 0.0222
    assert friction_factor(1e5, 0.001) == pytest.approx(0.0222, abs=2e-4)


def test_smooth_pipe_matches_blasius():
    # Blasius f = 0.316 Re^-0.25 is accurate for smooth pipe around Re = 2e4
    re = 2e4
    assert friction_factor(re, 0.0) == pytest.approx(0.316 * re ** -0.25, rel=0.03)


@pytest.mark.parametrize("re", [1e4, 1e5, 1e6, 1e7])
@pytest.mark.parametrize("rr", [1e-5, 1e-4, 1e-3, 1e-2])
def test_swamee_jain_close_to_colebrook(re, rr):
    # Swamee-Jain is an explicit fit; it differs from Colebrook by up to about 2-3 %
    # at the rough, low-Re corner of the Moody chart.
    assert swamee_jain(re, rr) == pytest.approx(friction_factor(re, rr), rel=0.03)


def test_pressure_drop_hand_check():
    # 72 m3/h of water in 4" Sch 40 (ID 102.26 mm), 100 m, carbon steel 0.045 mm
    r = pressure_drop(72, 102.26, 100)
    v = 0.02 / (math.pi * 0.10226 ** 2 / 4)
    assert r.velocity == pytest.approx(v, rel=1e-6)
    assert r.regime == "turbulent"
    dp = r.friction_factor * (100 / 0.10226) * WATER_20C.density * v ** 2 / 2 / 1000
    assert r.dp_pipe_kpa == pytest.approx(dp, rel=1e-9)
    assert 45 < r.dp_pipe_kpa < 60          # about 0.5 bar per 100 m


def test_fittings_and_elevation_add_up():
    r = pressure_drop(72, 102.26, 100, fittings={"elbow_90_long_radius": 4, "K=2.5": 1}, elevation_change_m=10)
    dyn = WATER_20C.density * r.velocity ** 2 / 2
    assert r.dp_fittings_kpa == pytest.approx((4 * 0.3 + 2.5) * dyn / 1000)
    assert r.dp_static_kpa == pytest.approx(998.2 * 9.80665 * 10 / 1000)
    assert r.dp_total_kpa == pytest.approx(r.dp_pipe_kpa + r.dp_fittings_kpa + r.dp_static_kpa)


def test_unknown_fitting_raises():
    with pytest.raises(KeyError):
        pressure_drop(10, 52.5, 10, fittings={"banana_valve": 1})


def test_transitional_warning():
    oil = Fluid("light oil", 850, 0.05)
    r = pressure_drop(30, 52.5, 10, oil)          # Re is about 3,400
    assert r.regime == "transitional"
    assert any("Transitional" in w for w in r.warnings)


def test_size_line_picks_smallest_that_passes():
    nps, r = size_line(72)
    assert r.velocity <= 3.0 and r.dp_per_100m_kpa <= 40.0
    sizes = sorted(SCH40_ID_MM.items(), key=lambda kv: kv[1])
    smaller = [s for s in sizes if s[1] < SCH40_ID_MM[nps]]
    if smaller:
        rs = pressure_drop(72, smaller[-1][1], 100)
        assert rs.velocity > 3.0 or rs.dp_per_100m_kpa > 40.0


def test_bad_input():
    with pytest.raises(ValueError):
        pressure_drop(0, 50, 10)
