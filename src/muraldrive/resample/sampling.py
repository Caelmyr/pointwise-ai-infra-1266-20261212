"""Legacy corner-sample projection and per-cell alignment probes."""
from fractions import Fraction
from .contracts import Projection


def corner_indices(spec):
    source_width,source_height = spec.camera
    out_width,out_height = spec.lamps
    cols = tuple(col*source_width//out_width for col in range(out_width))
    for row in range(out_height):
        start = (row*source_height//out_height)*source_width
        yield from (start+col for col in cols)


def project(spec, values):
    return Projection(*spec.lamps,tuple(values[index] for index in corner_indices(spec)))


def trace(spec, row, col):
    iw,ih = spec.camera
    ow,oh = spec.lamps
    x = Fraction(col*iw,ow)
    y = Fraction(row*ih,oh)
    return {'output':[col,row],'corner':[str(x),str(y)],'source_pixel':[int(x),int(y)],
            'extent':[str(Fraction((col+1)*iw,ow)-x),str(Fraction((row+1)*ih,oh)-y)]}
