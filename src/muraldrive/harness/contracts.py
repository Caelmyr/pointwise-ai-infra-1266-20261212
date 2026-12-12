"""A scanned wire order, separate from the camera and renderer."""
from dataclasses import dataclass
from ..canvas.contracts import checksum, integer, shape, word


@dataclass(frozen=True)
class Wiring:
    epoch: int
    scan: str
    left: tuple[str,...]
    right: tuple[str,...]

    def document(self):
        return {'epoch':self.epoch,'scan':self.scan,'left':list(self.left),'right':list(self.right)}

    @property
    def digest(self):
        return checksum(self.document())


@dataclass(frozen=True)
class Rewire:
    scan: str
    expected: int
    left: tuple[str,...]
    right: tuple[str,...]

    def document(self):
        return {'scan':self.scan,'expected':self.expected,'left':list(self.left),'right':list(self.right)}

    @classmethod
    def parse(cls, data):
        shape(data,'scan expected left right','harness scan')
        for cabinet in ('left','right'):
            if not isinstance(data[cabinet],list):
                raise ValueError('cabinet addresses must be an array')
        return cls(word(data['scan'],'scan'),integer(data['expected'],'epoch',0,2**31-1),
                   tuple(word(x,'address') for x in data['left']),tuple(word(x,'address') for x in data['right']))
