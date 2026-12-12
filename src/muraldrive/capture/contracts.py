"""A revision is attached to one physical camera pixel."""
from dataclasses import dataclass
from ..canvas.contracts import integer, shape


@dataclass(frozen=True, order=True)
class Pixel:
    y: int
    x: int
    revision: int
    level: int

    @property
    def point(self):
        return self.y,self.x

    def document(self):
        return {'x':self.x,'y':self.y,'revision':self.revision,'level':self.level}

    @classmethod
    def parse(cls, data, spec):
        shape(data,'valid x y revision level','camera pixel')
        return cls(integer(data['y'],'y',0,spec.camera[1]-1),integer(data['x'],'x',0,spec.camera[0]-1),
                   integer(data['revision'],'revision',1,2**31-1),integer(data['level'],'level',0,spec.peak))


@dataclass(frozen=True)
class Scan:
    samples: tuple[Pixel,...]
    physical: int
    padding: int
    replayed: int
    older: int

    def positions(self):
        return {sample.point:sample for sample in self.samples}

    def missing(self, dimensions):
        occupied = self.positions()
        width,height = dimensions
        return [[col,row] for row in range(height) for col in range(width) if (row,col) not in occupied]
