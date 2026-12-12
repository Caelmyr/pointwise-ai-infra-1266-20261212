"""Integer coordinates and the rectangular split of the logical wall."""
from .contracts import integer, word


def dimensions(raw, label):
    if not isinstance(raw,list) or len(raw) != 2:
        raise ValueError(f'{label} must be [width,height]')
    return tuple(integer(item,label,1,1024) for item in raw)


def pins(raw, expected):
    if not isinstance(raw,list) or len(raw) != expected:
        raise ValueError(f'expected {expected} physical addresses')
    canonical = tuple(word(name,'address') for name in raw)
    if len(set(canonical)) != expected:
        raise ValueError('a physical address repeats')
    return canonical


def cell(spec, column, row):
    width, height = spec.lamps
    integer(column,'column',0,width-1)
    integer(row,'row',0,height-1)
    return row*width+column


def logical_split(spec):
    width,height = spec.lamps
    left = []
    right = []
    for row in range(height):
        begin = row*width
        left.extend(range(begin,begin+spec.seam))
        right.extend(range(begin+spec.seam,begin+width))
    return tuple(left), tuple(right)


def overlap_axis(length, from_count, to_count):
    start = length*from_count
    stop = (length+1)*from_count
    return {'lo':start,'hi':stop,'denominator':to_count}


def seam_pairs(spec):
    width,height = spec.lamps
    return [(row*width+spec.seam-1,row*width+spec.seam) for row in range(height)]
