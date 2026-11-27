"""Contrast gate for the Liquid Glass layer: text on the aurora background and on each glass material.
Usage: uv run python scripts/glass_contrast.py   (exit 1 when any pair misses its target).
Mirrors src/styles/background.css (aurora stops) and glass.css (tint alphas); keep the constants in sync."""

import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from palettes import cr, hexc, lin

CSS = pathlib.Path(__file__).parent.parent / "src/styles/palettes.css"
# aurora stops: (L, C, hue offset) per theme; background.css uses oklch(from var(--accent) L C calc(h + dh))
AURORA = {
    "light": [(0.94, 0.045, 0), (0.95, 0.04, 55), (0.93, 0.05, -50), (0.96, 0.03, 160)],
    "dark": [(0.23, 0.05, 0), (0.22, 0.045, 55), (0.24, 0.05, -50), (0.21, 0.03, 160)],
}
GLASS = {"regular": 0.72, "thick": 0.86, "clear": 0.45}  # surface alpha in glass.css
# role -> minimum contrast; clear glass holds icons only, so it is checked at 3:1
TARGETS = {
    "--text": 7.0,
    "--text-muted": 4.5,
    "--text-faint": 4.5,
    "--accent-text": 4.5,
}


def parse() -> dict[str, dict[str, dict[str, str]]]:
    out: dict[str, dict[str, dict[str, str]]] = {}
    for name, body in re.findall(
        r':root(?:\[data-palette="(\w+)"\])? \{([^}]*)\}', CSS.read_text()
    ):
        roles: dict[str, dict[str, str]] = {}
        for role, light, dark in re.findall(
            r"(--[\w-]+): light-dark\((#\w+), (#\w+)\)", body
        ):
            roles.setdefault("light", {})[role] = light
            roles.setdefault("dark", {})[role] = dark
        if roles:
            out[name or "sage"] = roles
    return out


def rgb(h: str) -> tuple[float, ...]:
    return tuple(int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))


def to_hex(c: tuple[float, ...]) -> str:
    return "#%02x%02x%02x" % tuple(round(min(1, max(0, x)) * 255) for x in c)


def hue(h: str) -> float:
    r, g, b = (lin(x) for x in rgb(h))
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b2 = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return math.degrees(math.atan2(b2, a)) % 360


def over(top: str, alpha: float, under: str) -> str:
    # sRGB-space alpha compositing, as color-mix(in srgb) and the compositor do
    return to_hex(
        tuple(
            alpha * t + (1 - alpha) * u
            for t, u in zip(rgb(top), rgb(under), strict=True)
        )
    )


def main() -> int:
    fails, worst = [], 99.0
    for pal, themes in parse().items():
        for theme, r in themes.items():
            h = hue(r["--accent"])
            stops = [hexc(L, C, h + dh) for L, C, dh in AURORA[theme]] + [r["--bg"]]
            grounds = {"aurora": stops}
            for mat, a in GLASS.items():
                grounds[mat] = [over(r["--surface"], a, s) for s in stops]
            for ground, colors in grounds.items():
                for role, target in TARGETS.items():
                    need = 3.0 if ground == "clear" else target
                    got = min(cr(r[role], c) for c in colors)
                    worst = min(worst, got / need)
                    if got < need:
                        fails.append(
                            f"{pal}/{theme} {role} on {ground}: {got:.2f} < {need}"
                        )
    print("\n".join(fails) or f"all pass (worst margin x{worst:.2f})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
