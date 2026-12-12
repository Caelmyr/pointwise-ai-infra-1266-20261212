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


def axis_weights(length, cells):
    """Exact overlap weights of each source pixel in each output cell on one axis.

    Weights are normalised so every cell's weights sum to one.  The returned
    list has one entry per output cell and each entry holds ``(pixel,weight)``
    pairs with rational weights, so partial cells keep their real area.
    """
    cuts = sorted({Fraction(n,cells) for n in range(cells+1)} |
                  {Fraction(n,length) for n in range(length+1)})
    spans = [[] for _ in range(cells)]
    for low,high in zip(cuts,cuts[1:]):
        extent = high-low
        if not extent:
            continue
        middle = (low+high)/2
        cell = (middle*cells).numerator // (middle*cells).denominator
        pixel = (middle*length).numerator // (middle*length).denominator
        spans[cell].append((pixel,extent*cells))
    return spans


def area_means(spec, values):
    """Area-weighted mean source level for every lamp cell, exactly.

    Both grids cover the same rectangle, so the mean is the intersection-area
    weighted average of every source pixel that touches the cell, including
    partial pixels from non-integral grid ratios.
    """
    if len(values) != spec.camera[0]*spec.camera[1]:
        raise ValueError('camera grid is incomplete')
    camera_width, _ = spec.camera
    lamp_width, lamp_height = spec.lamps
    columns = axis_weights(spec.camera[0],lamp_width)
    rows = axis_weights(spec.camera[1],lamp_height)
    result = []
    for row in range(lamp_height):
        for column in range(lamp_width):
            total = Fraction(0)
            for source_y,weight_y in rows[row]:
                offset = source_y*camera_width
                for source_x,weight_x in columns[column]:
                    total += weight_x*weight_y*values[offset+source_x]
            result.append(total)
    return tuple(result)
