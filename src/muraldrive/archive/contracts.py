"""An address-level transaction and the image actually seen at commit time."""
from dataclasses import dataclass
from ..canvas.contracts import checksum


@dataclass(frozen=True)
class Output:
    attempt: str
    frame: str
    draft_epoch: int
    wired_epoch: int
    writes: dict[str,int]
    lamps: list[int]

    def document(self):
        data = vars(self)
        return {**data,'receipt':checksum(data)}

    @classmethod
    def restore(cls, body):
        if not isinstance(body,dict) or set(body) != set(cls.__dataclass_fields__) | {'receipt'}:
            raise ValueError('unrecognized output receipt')
        entry = cls(**{key:value for key,value in body.items() if key != 'receipt'})
        if entry.document() != body:
            raise ValueError('output checksum does not match stored writes')
        return entry
