"""Logical PWM image with provenance and its drafting harness epoch."""
from dataclasses import dataclass
from ..canvas.contracts import checksum


@dataclass(frozen=True)
class Frame:
    layout: str
    evidence: str
    method: str
    epoch: int
    levels: tuple[int,...]

    def document(self):
        detail = {'layout':self.layout,'evidence':self.evidence,'method':self.method,
                  'epoch':self.epoch,'levels':list(self.levels)}
        return {'frame':checksum(detail),**detail}

    @classmethod
    def restore(cls, body):
        frame = cls(body['layout'],body['evidence'],body['method'],body['epoch'],tuple(body['levels']))
        if frame.document() != body:
            raise ValueError('saved frame fails the content checksum')
        return frame
