"""Output levels and their measured distribution."""
from dataclasses import dataclass
from ..canvas.contracts import integer


def levels(raw, spec):
    if not isinstance(raw,list) or len(raw) != spec.size:
        raise ValueError(f'frame requires exactly {spec.size} PWM levels')
    return tuple(integer(value,'PWM',0,spec.peak) for value in raw)


@dataclass(frozen=True)
class Projection:
    width: int
    height: int
    levels: tuple[int,...]

    def rows(self):
        return [list(self.levels[i:i+self.width]) for i in range(0,len(self.levels),self.width)]

    @property
    def flux(self):
        return sum(self.levels)

    @property
    def peak(self):
        return max(self.levels)
