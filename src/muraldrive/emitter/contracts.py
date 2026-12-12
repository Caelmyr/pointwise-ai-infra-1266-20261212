"""A controller submission and an addressed maintenance write."""
from dataclasses import dataclass
from ..canvas.contracts import integer, shape, word


@dataclass(frozen=True)
class Send:
    attempt: str
    frame: str

    @classmethod
    def parse(cls, data):
        shape(data,'attempt frame','light-up')
        return cls(word(data['attempt'],'attempt'),word(data['frame'],'frame'))


@dataclass(frozen=True)
class Addressed:
    send: Send
    epoch: int
    writes: dict[str,int]

    @classmethod
    def parse(cls, spec, data):
        shape(data,'attempt frame epoch writes','address packet')
        values = data['writes']
        if not isinstance(values,dict) or len(values) != spec.size:
            raise ValueError('address packet must contain one value for every lamp')
        parsed = {word(address,'address'):integer(level,'PWM',0,spec.peak) for address,level in values.items()}
        return cls(Send.parse({'attempt':data['attempt'],'frame':data['frame']}),
                   integer(data['epoch'],'epoch',0,2**31-1),parsed)
