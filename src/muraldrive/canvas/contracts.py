"""The logical camera and installation grid."""
from dataclasses import dataclass
import hashlib
import json


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def checksum(value):
    return hashlib.sha256(canonical(value).encode('ascii')).hexdigest()


def integer(value, label, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f'{label} must be an integer from {lower} through {upper}')
    return value


def word(value, label):
    if not isinstance(value,str) or not 1 <= len(value) <= 64:
        raise ValueError(f'{label} must be an identifier of 1 to 64 characters')
    if any(not char.isascii() or not (char.isalnum() or char in '-_.') for char in value):
        raise ValueError(f'{label} contains non-identifier characters')
    return value


def shape(value, fields, label):
    if not isinstance(value,dict) or set(value) != set(fields.split()):
        raise ValueError(f'{label} requires {fields}')


@dataclass(frozen=True)
class Layout:
    wall: str
    camera: tuple[int,int]
    lamps: tuple[int,int]
    seam: int
    peak: int
    left: tuple[str,...]
    right: tuple[str,...]

    @property
    def size(self):
        return self.lamps[0] * self.lamps[1]

    def document(self):
        return {'wall':self.wall, 'camera':list(self.camera), 'lamps':list(self.lamps), 'seam':self.seam,
                'peak':self.peak, 'left':list(self.left), 'right':list(self.right)}

    @property
    def digest(self):
        return checksum(self.document())


class Mismatch(ValueError):
    """A request conflicts with already recorded installation state."""


class Absent(ValueError):
    """An installation object has not been recorded."""
