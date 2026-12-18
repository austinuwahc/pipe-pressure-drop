"""Command line: python -m pipeflow ...

Examples
  python -m pipeflow drop --flow 72 --id 102.26 --length 250 --fitting elbow_90_long_radius=6 --fitting gate_valve_open=2 --rise 8
  python -m pipeflow size --flow 72
"""
import argparse

from .core import Fluid, WATER_20C, ROUGHNESS_MM, SCH40_ID_MM, K_FITTINGS, pressure_drop, size_line


def _fluid(args) -> Fluid:
    if args.density is None and args.viscosity is None:
        return WATER_20C
    if args.density is None or args.viscosity is None:
        raise SystemExit("give both --density and --viscosity, or neither (water at 20 C)")
    return Fluid("custom", args.density, args.viscosity)


def _roughness(args) -> float:
    if args.roughness is not None:
        return args.roughness
    return ROUGHNESS_MM[args.material]


def _print(r, title):
    print(title)
    print(f"  Inside diameter     {r.diameter_mm:10.2f} mm")
    print(f"  Velocity            {r.velocity:10.2f} m/s")
    print(f"  Reynolds number     {r.reynolds:10.0f}   ({r.regime})")
    print(f"  Friction factor     {r.friction_factor:10.4f}   (Darcy)")
    print(f"  Straight pipe       {r.dp_pipe_kpa:10.2f} kPa")
    print(f"  Fittings / valves   {r.dp_fittings_kpa:10.2f} kPa")
    print(f"  Elevation           {r.dp_static_kpa:10.2f} kPa")
    print(f"  TOTAL               {r.dp_total_kpa:10.2f} kPa  = {r.dp_total_bar:.3f} bar")
    print(f"  Gradient            {r.dp_per_100m_kpa:10.2f} kPa per 100 m")
    for w in r.warnings:
        print(f"  WARNING: {w}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="pipeflow", description="Liquid line pressure drop and sizing (Darcy-Weisbach).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--flow", type=float, required=True, help="flow rate, m3/h")
        sp.add_argument("--density", type=float, help="kg/m3 (default: water at 20 C)")
        sp.add_argument("--viscosity", type=float, help="dynamic viscosity, Pa.s (default: water at 20 C)")
        sp.add_argument("--material", choices=sorted(ROUGHNESS_MM), default="carbon_steel")
        sp.add_argument("--roughness", type=float, help="absolute roughness, mm (overrides --material)")

    d = sub.add_parser("drop", help="pressure drop for one line size")
    common(d)
    g = d.add_mutually_exclusive_group(required=True)
    g.add_argument("--id", type=float, help="inside diameter, mm")
    g.add_argument("--nps", choices=list(SCH40_ID_MM), help="nominal size, Schedule 40")
    d.add_argument("--length", type=float, required=True, help="straight length, m")
    d.add_argument("--rise", type=float, default=0.0, help="outlet height minus inlet height, m")
    d.add_argument("--fitting", action="append", default=[], metavar="NAME=COUNT",
                   help=f"repeatable. Names: {', '.join(K_FITTINGS)}; or K=<value>=COUNT")

    s = sub.add_parser("size", help="smallest Schedule 40 size within the limits")
    common(s)
    s.add_argument("--max-velocity", type=float, default=3.0, help="m/s (default 3.0)")
    s.add_argument("--max-dp", type=float, default=40.0, help="kPa per 100 m (default 40)")

    a = p.parse_args(argv)
    fluid, rough = _fluid(a), _roughness(a)

    if a.cmd == "drop":
        fittings = {}
        for item in a.fitting:
            name, _, count = item.rpartition("=")
            fittings[name] = fittings.get(name, 0) + int(count)
        id_mm = a.id if a.id else SCH40_ID_MM[a.nps]
        r = pressure_drop(a.flow, id_mm, a.length, fluid, rough, fittings, a.rise)
        _print(r, f"{a.flow} m3/h of {fluid.name} through {a.length} m of pipe")
    else:
        res = size_line(a.flow, fluid, a.max_velocity, a.max_dp, rough)
        if res is None:
            print("No Schedule 40 size up to 12 inch meets the limits.")
            return 1
        nps, r = res
        _print(r, f"Smallest size for {a.flow} m3/h: NPS {nps} Sch 40 (limits {a.max_velocity} m/s, {a.max_dp} kPa/100 m)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
