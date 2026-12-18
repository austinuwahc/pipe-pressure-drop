"""Single-phase, incompressible pipe flow: Darcy-Weisbach pressure drop and line sizing.

All inputs and outputs are in SI units unless a name says otherwise
(mm for diameters and roughness, m3/h for flow, bar and kPa for pressure).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# Absolute roughness in mm (typical values for new pipe; check your project data).
ROUGHNESS_MM = {
    "carbon_steel": 0.045,
    "stainless_steel": 0.015,
    "galvanised_steel": 0.15,
    "cast_iron": 0.26,
    "copper": 0.0015,
    "pvc": 0.0015,
    "hdpe": 0.007,
}

# Inside diameters (mm) of ASME B36.10M Schedule 40 carbon steel pipe, by NPS.
SCH40_ID_MM = {
    "1/2": 15.80, "3/4": 20.93, "1": 26.64, "1-1/4": 35.05, "1-1/2": 40.89,
    "2": 52.50, "2-1/2": 62.71, "3": 77.93, "4": 102.26, "6": 154.05,
    "8": 202.72, "10": 254.51, "12": 303.23,
}

# Typical resistance coefficients K for fittings and valves (fully turbulent flow).
K_FITTINGS = {
    "elbow_90_long_radius": 0.3,
    "elbow_90_standard": 0.75,
    "elbow_45": 0.4,
    "tee_through_run": 0.4,
    "tee_through_branch": 1.0,
    "gate_valve_open": 0.15,
    "globe_valve_open": 6.0,
    "ball_valve_open": 0.05,
    "swing_check_valve": 2.0,
    "pipe_entrance_sharp": 0.5,
    "pipe_exit": 1.0,
}

LAMINAR_LIMIT = 2300.0
TURBULENT_LIMIT = 4000.0


@dataclass
class Fluid:
    """A fluid at its flowing temperature."""
    name: str
    density: float      # kg/m3
    viscosity: float    # dynamic viscosity, Pa.s


WATER_20C = Fluid("water at 20 C", density=998.2, viscosity=1.002e-3)


def reynolds(density: float, velocity: float, diameter_m: float, viscosity: float) -> float:
    """Reynolds number Re = rho * v * D / mu."""
    if min(density, diameter_m, viscosity) <= 0:
        raise ValueError("density, diameter and viscosity must be positive")
    return density * abs(velocity) * diameter_m / viscosity


def friction_factor(re: float, rel_roughness: float) -> float:
    """Darcy friction factor.

    Laminar (Re < 2300): f = 64 / Re.
    Otherwise: Colebrook-White, solved by fixed-point iteration from the
    Swamee-Jain starting value. Between Re 2300 and 4000 the flow is
    transitional and no formula is reliable; the Colebrook value is returned
    as a conservative estimate and PipeResult.warnings says so.
    """
    if re <= 0:
        raise ValueError("Reynolds number must be positive")
    if rel_roughness < 0:
        raise ValueError("relative roughness cannot be negative")
    if re < LAMINAR_LIMIT:
        return 64.0 / re
    f = swamee_jain(max(re, TURBULENT_LIMIT), rel_roughness)
    for _ in range(50):
        rhs = -2.0 * math.log10(rel_roughness / 3.7 + 2.51 / (re * math.sqrt(f)))
        f_new = 1.0 / rhs ** 2
        if abs(f_new - f) < 1e-12:
            return f_new
        f = f_new
    return f


def swamee_jain(re: float, rel_roughness: float) -> float:
    """Explicit approximation to Colebrook-White (within about 1 % for 5e3 < Re < 1e8)."""
    return 0.25 / math.log10(rel_roughness / 3.7 + 5.74 / re ** 0.9) ** 2


@dataclass
class PipeResult:
    diameter_mm: float
    velocity: float              # m/s
    reynolds: float
    regime: str
    friction_factor: float
    dp_pipe_kpa: float           # straight pipe
    dp_fittings_kpa: float       # fittings and valves (K method)
    dp_static_kpa: float         # elevation change (positive = uphill)
    dp_total_kpa: float
    dp_per_100m_kpa: float       # straight pipe only
    warnings: list[str] = field(default_factory=list)

    @property
    def dp_total_bar(self) -> float:
        return self.dp_total_kpa / 100.0


def pressure_drop(
    flow_m3h: float,
    diameter_mm: float,
    length_m: float,
    fluid: Fluid = WATER_20C,
    roughness_mm: float = ROUGHNESS_MM["carbon_steel"],
    fittings: dict[str, int] | None = None,
    elevation_change_m: float = 0.0,
) -> PipeResult:
    """Pressure drop for a line of one size.

    fittings maps a name in K_FITTINGS (or a custom K value as the key "K=<value>")
    to how many of them there are, e.g. {"elbow_90_long_radius": 4, "gate_valve_open": 2}.
    """
    if flow_m3h <= 0 or diameter_mm <= 0 or length_m < 0:
        raise ValueError("flow and diameter must be positive, length cannot be negative")
    d = diameter_mm / 1000.0
    area = math.pi * d ** 2 / 4.0
    v = flow_m3h / 3600.0 / area
    re = reynolds(fluid.density, v, d, fluid.viscosity)
    eps_d = (roughness_mm / 1000.0) / d
    f = friction_factor(re, eps_d)
    dyn = fluid.density * v ** 2 / 2.0                       # dynamic pressure, Pa

    k_total = 0.0
    for name, count in (fittings or {}).items():
        if name.startswith("K="):
            k = float(name[2:])
        elif name in K_FITTINGS:
            k = K_FITTINGS[name]
        else:
            raise KeyError(f"unknown fitting '{name}'. Known: {', '.join(K_FITTINGS)}")
        k_total += k * count

    dp_pipe = f * (length_m / d) * dyn
    dp_fit = k_total * dyn
    dp_static = fluid.density * 9.80665 * elevation_change_m

    warnings: list[str] = []
    if re < LAMINAR_LIMIT:
        regime = "laminar"
    elif re < TURBULENT_LIMIT:
        regime = "transitional"
        warnings.append("Transitional flow (2300 < Re < 4000): friction factor is uncertain.")
    else:
        regime = "turbulent"
    if fittings and regime != "turbulent":
        warnings.append("K values for fittings assume turbulent flow; fitting losses may be underestimated.")

    return PipeResult(
        diameter_mm=diameter_mm,
        velocity=v,
        reynolds=re,
        regime=regime,
        friction_factor=f,
        dp_pipe_kpa=dp_pipe / 1000.0,
        dp_fittings_kpa=dp_fit / 1000.0,
        dp_static_kpa=dp_static / 1000.0,
        dp_total_kpa=(dp_pipe + dp_fit + dp_static) / 1000.0,
        dp_per_100m_kpa=(f * (100.0 / d) * dyn) / 1000.0,
        warnings=warnings,
    )


def size_line(
    flow_m3h: float,
    fluid: Fluid = WATER_20C,
    max_velocity: float = 3.0,
    max_dp_per_100m_kpa: float = 40.0,
    roughness_mm: float = ROUGHNESS_MM["carbon_steel"],
    sizes: dict[str, float] | None = None,
) -> tuple[str, PipeResult] | None:
    """Smallest standard size that meets both the velocity and the pressure-drop limit.

    The default limits (3 m/s, 40 kPa per 100 m) are only a common starting point for
    water service; use the limits in your project's design basis.
    Returns (NPS, result), or None if no listed size is big enough.
    """
    table = sizes or SCH40_ID_MM
    for nps, id_mm in sorted(table.items(), key=lambda kv: kv[1]):
        r = pressure_drop(flow_m3h, id_mm, 100.0, fluid, roughness_mm)
        if r.velocity <= max_velocity and r.dp_per_100m_kpa <= max_dp_per_100m_kpa:
            return nps, r
    return None
