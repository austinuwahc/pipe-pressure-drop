# pipe-pressure-drop

![tests](https://github.com/austinuwahc/pipe-pressure-drop/actions/workflows/tests.yml/badge.svg)

A small Python tool for the hand calculations a piping engineer does every day on liquid lines:
**velocity, Reynolds number, friction factor, pressure drop and line sizing**.

I spent years on piping and layout design for oil and gas processing plants and on building services (MEP) systems.
This is the check I would do by hand or in a spreadsheet, written as tested code, so the method is clear and the result can be repeated.

## What it does

- **Pressure drop** with the Darcy-Weisbach equation
  - friction factor from **Colebrook-White** (turbulent) or **64/Re** (laminar)
  - losses through **fittings and valves** with the K method
  - **elevation** change (static head)
  - a warning when the flow is **transitional** (Re 2,300 to 4,000), where no friction-factor formula is reliable
- **Line sizing**: the smallest Schedule 40 size (ASME B36.10M) that meets a maximum velocity and a maximum pressure drop per 100 m
- Built-in roughness values for common pipe materials and K values for common fittings
- Any liquid: give its density and viscosity at the flowing temperature (default: water at 20 °C)

## Quick start

Needs Python 3.9 or newer. Nothing else to install.

```bash
git clone https://github.com/austinuwahc/pipe-pressure-drop.git
cd pipe-pressure-drop

# 72 m3/h of water, 4" Sch 40, 250 m, six long-radius elbows, two gate valves, 8 m rise
python -m pipeflow drop --flow 72 --nps 4 --length 250 \
    --fitting elbow_90_long_radius=6 --fitting gate_valve_open=2 --rise 8

# smallest size for 72 m3/h within 3 m/s and 40 kPa per 100 m
python -m pipeflow size --flow 72
```

Output of the first example:

```
72.0 m3/h of water at 20 C through 250.0 m of pipe
  Inside diameter         102.26 mm
  Velocity                  2.44 m/s
  Reynolds number         248076   (turbulent)
  Friction factor         0.0181   (Darcy)
  Straight pipe           131.28 kPa
  Fittings / valves         6.22 kPa
  Elevation                78.31 kPa
  TOTAL                   215.80 kPa  = 2.158 bar
  Gradient                 52.51 kPa per 100 m
```

Other liquids and materials:

```bash
python -m pipeflow drop --flow 30 --id 52.5 --length 120 \
    --density 850 --viscosity 0.004 --material stainless_steel
```

## Use it from Python

```python
from pipeflow import pressure_drop, size_line, Fluid

glycol = Fluid("30% ethylene glycol at 5 C", density=1045, viscosity=0.0035)
r = pressure_drop(flow_m3h=25, diameter_mm=77.93, length_m=180, fluid=glycol,
                  fittings={"elbow_90_standard": 8, "tee_through_branch": 2, "globe_valve_open": 1})
print(f"{r.velocity:.2f} m/s, {r.dp_total_kpa:.1f} kPa, {r.regime}")
```

## Method

| Quantity | Equation |
|---|---|
| Velocity | v = Q / (π D² / 4) |
| Reynolds number | Re = ρ v D / μ |
| Laminar friction factor | f = 64 / Re |
| Turbulent friction factor | 1/√f = −2 log₁₀( (ε/D)/3.7 + 2.51/(Re √f) ), solved by iteration |
| Straight pipe | ΔP = f (L/D) ρ v² / 2 |
| Fittings | ΔP = ΣK ρ v² / 2 |
| Elevation | ΔP = ρ g Δz |

The tests check the friction factor against a known Moody chart point, against the Blasius equation for smooth pipe and against the Swamee-Jain approximation, and check the pressure drop against a hand calculation.

```bash
pip install pytest
python -m pytest
```

## Limits

- Single-phase, incompressible flow only: liquids, or gases with a small pressure drop (under about 10 % of inlet pressure). Not for two-phase flow or long gas lines.
- Roughness and K values are typical published values. Use your project's own data and design basis where they differ.
- This is a design aid. It does not replace a checked calculation to your company's procedures and the codes that apply (for example ASME B31.3).

## About

Written by Augustine Uwah AMIMechE, Mechanical Design Engineer (piping, plant layout and building services), with help from an AI coding assistant. The engineering method and the checks are mine to answer for.

Licence: MIT
