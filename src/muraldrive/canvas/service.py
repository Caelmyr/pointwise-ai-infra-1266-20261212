"""Install and inspect the wall's immutable grid dimensions."""
import json
from .contracts import Absent, Layout, Mismatch, canonical, integer, shape, word
from .geometry import cell, dimensions, logical_split, overlap_axis, pins, seam_pairs


def parse(body):
    shape(body,'wall camera lamps seam peak left right','layout')
    camera = dimensions(body['camera'],'camera')
    lamps = dimensions(body['lamps'],'lamps')
    if lamps[0] < 2:
        raise ValueError('a two-cabinet wall must be at least two lamps wide')
    seam = integer(body['seam'],'seam',1,lamps[0]-1)
    left = pins(body['left'],seam*lamps[1])
    right = pins(body['right'],(lamps[0]-seam)*lamps[1])
    if set(left) & set(right):
        raise ValueError('cabinets must have disjoint addresses')
    return Layout(word(body['wall'],'wall'),camera,lamps,seam,integer(body['peak'],'peak',1,4095),left,right)


def install(db, body):
    config = parse(body)
    prior = db.execute('SELECT body FROM wall WHERE singleton=1').fetchone()
    serialized = canonical(config.document())
    if prior is None:
        db.execute('INSERT INTO wall VALUES (1,?)',(serialized,))
    elif prior[0] != serialized:
        raise Mismatch('this store already belongs to a different layout')
    return describe(config)


def current(db):
    prior = db.execute('SELECT body FROM wall WHERE singleton=1').fetchone()
    if prior is None:
        raise Absent('install a wall layout first')
    return parse(json.loads(prior[0]))


def describe(spec):
    left,right = logical_split(spec)
    return {'digest':spec.digest,'layout':spec.document(),'cabinet_sizes':[len(left),len(right)],
            'seam_pairs':seam_pairs(spec)}


def footprint(spec, column, row):
    index = cell(spec,column,row)
    return {'index':index,'cabinet':'left' if column < spec.seam else 'right',
            'x':overlap_axis(column,spec.camera[0],spec.lamps[0]),
            'y':overlap_axis(row,spec.camera[1],spec.lamps[1])}


def patch(spec, box):
    shape(box,'x y width height','patch')
    x = integer(box['x'],'x',0,spec.lamps[0]-1)
    y = integer(box['y'],'y',0,spec.lamps[1]-1)
    width = integer(box['width'],'width',1,spec.lamps[0]-x)
    height = integer(box['height'],'height',1,spec.lamps[1]-y)
    stride = spec.lamps[0]
    rows = [[row*stride+column for column in range(x,x+width)] for row in range(y,y+height)]
    crosses = x < spec.seam < x+width
    return {'indices':rows,'crosses_seam':crosses,'box':box}


def geometry_report(spec):
    camera_width,camera_height = spec.camera
    wall_width,wall_height = spec.lamps
    return {'camera_pixels':camera_width*camera_height,'output_pixels':wall_width*wall_height,
            'cell_width':{'numerator':camera_width,'denominator':wall_width},
            'cell_height':{'numerator':camera_height,'denominator':wall_height},
            'integral_horizontal':camera_width % wall_width == 0,
            'integral_vertical':camera_height % wall_height == 0,
            'seam_column':spec.seam}


def compare_layout(spec, body):
    candidate = parse(body)
    changes = {}
    proposed = candidate.document()
    for key,value in spec.document().items():
        revised = proposed[key]
        if value != revised:
            changes[key] = {'current':value,'proposed':revised}
    return {'from':spec.digest,'to':candidate.digest,'changes':changes,
            'compatible_pixels':spec.camera == candidate.camera and spec.lamps == candidate.lamps}


def placement(spec, data):
    shape(data,'cabinets','placement')
    supplied = data['cabinets']
    if not isinstance(supplied,dict) or set(supplied) != {'left','right'}:
        raise ValueError('placement requires named left and right cabinets')
    result = []
    for cabinet,expected in (('left',spec.left),('right',spec.right)):
        received = pins(supplied[cabinet],len(expected))
        result.append({'cabinet':cabinet,'missing':sorted(set(expected)-set(received)),
                       'unexpected':sorted(set(received)-set(expected)),
                       'initial_order':received==expected})
    return {'wall':spec.wall,'cabinets':result}


def overlap_window(spec, box):
    region = patch(spec,box)
    x,y,w,h = (box[key] for key in ('x','y','width','height'))
    camera_width,camera_height = spec.camera
    lamp_width,lamp_height = spec.lamps
    top_left = (x*camera_width//lamp_width,y*camera_height//lamp_height)
    bottom_right = (((x+w)*camera_width+lamp_width-1)//lamp_width,
                    ((y+h)*camera_height+lamp_height-1)//lamp_height)
    return {'region':region,'camera_bounds':{'lo':list(top_left),'hi':list(bottom_right)},
            'camera_pixel_count':(bottom_right[0]-top_left[0])*(bottom_right[1]-top_left[1])}
