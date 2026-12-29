"""Replay the decisions after image registration using synthetic measurements."""

from dataclasses import dataclass
from math import isfinite
from statistics import median


@dataclass(frozen=True)
class Dial:
    start: float
    sweep: float
    low: float
    high: float
    clockwise: bool = True

    def __post_init__(self):
        if not all(isfinite(x) for x in (self.start, self.sweep, self.low, self.high)):
            raise ValueError("Nonfinite calibration")
        if not 0 < self.sweep < 360 or self.low >= self.high:
            raise ValueError("Invalid dial calibration")

    def convert(self, angle):
        """Angles increase clockwise. Withhold values outside the marked arc."""
        if not isfinite(angle):
            return None
        travel = (angle - self.start if self.clockwise else self.start - angle) % 360
        if travel > self.sweep:
            return None
        return self.low + (self.high - self.low) * travel / self.sweep


def read(dial, axis, ring, *, width, sharpness, prominence):
    """Select one end of a needle axis on the standard, large-dial path.

    ring contains the tip-band response at axis and axis + 180 degrees.
    Inputs represent features measured upstream. No pixels are loaded here.
    """
    a, b = ring
    if not all(isfinite(x) for x in (axis, a, b, width, sharpness, prominence)):
        return None
    if width < 350 or sharpness < 60 or prominence < 0.08:
        return None
    if min(a, b) < 0 or max(a, b) < max(0.05, 1.4 * min(a, b)):
        return None
    return dial.convert(axis if a > b else axis + 180)


def consensus(samples, span, *, small=False):
    """Return the median of the largest supported neighborhood, or None."""
    if not isfinite(span) or span <= 0:
        raise ValueError("Positive finite scale span required")
    values = [v for v in samples if type(v) in (int, float) and isfinite(v)][-7:]
    tolerance = max(1.0, span * (0.06 if small else 0.03))
    best = []
    for center in values:
        group = [v for v in values if abs(v - center) <= tolerance]
        if len(group) >= len(best):  # Favor the latest center when tied.
            best = group
    return median(best) if len(best) >= 4 else None


if __name__ == "__main__":
    # A 50–300 °C thermometer with a scale that wraps through north.
    dial = Dial(start=210, sweep=250, low=50, high=300)
    for label, ring, width in [
        ("Clear tip", (0.04, 0.15), 420),
        ("Ambiguous ends", (0.10, 0.12), 420),
        ("Too small for standard path", (0.04, 0.15), 204),
    ]:
        value = read(dial, 100, ring, width=width, sharpness=120, prominence=0.15)
        print(label, "->", "withheld" if value is None else f"{value:.1f} °C")

    values = [119, 121, 120, 120, 278, 281, 279]
    print("Independent voting example (synthetic °C)")
    for i, value in enumerate(values, 1):
        result = consensus(values[:i], span=250)
        print(
            f"{i}   raw {value}   display {result if result is not None else 'pending'}"
        )
