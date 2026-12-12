"""Monitor the installed logical brightness before controller addressing."""
from collections import Counter
from itertools import groupby
from fractions import Fraction
from statistics import median_low
from ..canvas.contracts import integer
from ..canvas.service import cell, logical_split, seam_pairs
from .contracts import Projection, levels
from .sampling import corner_indices, project, trace


def legacy(spec, values):
    return project(spec, values)


def describe(spec, values):
    projection = Projection(*spec.lamps,tuple(values))
    first,second = logical_split(spec)
    contrasts = [abs(values[left]-values[right]) for left,right in seam_pairs(spec)]
    return {'rows':projection.rows(),'total':projection.flux,'peak':projection.peak,
            'cabinet_flux':[sum(values[i] for i in first),sum(values[i] for i in second)],
            'seam_differences':contrasts,'nonzero':sum(level != 0 for level in values)}


def stats(spec, raw):
    view = levels(raw,spec)
    counts = Counter(view)
    return {'median':median_low(view),'distribution':{str(key):count for key,count in sorted(counts.items())},
            'mean':str(Fraction(sum(view),len(view))),**describe(spec,view)}


def input_projection(spec, values):
    projected = legacy(spec,values)
    return {'source_flux':sum(values),'source_mean':str(Fraction(sum(values),len(values))),
            'output_mean':str(Fraction(projected.flux,len(projected.levels))),
            'output':describe(spec,projected.levels)}


def trace_cell(spec, row, column):
    spot = cell(spec,column,row)
    source = trace(spec,row,column)
    return {'index':spot,**source}


def compare_levels(spec, earlier, newer):
    left,right = levels(earlier,spec),levels(newer,spec)
    differences = [b-a for a,b in zip(left,right)]
    width = spec.lamps[0]
    return {'delta_total':sum(differences),'max_change':max(abs(change) for change in differences),
            'changed':[{'x':index%width,'y':index//width,'from':left[index],'to':right[index]}
                       for index,change in enumerate(differences) if change],
            'seam_changes':[differences[a]-differences[b] for a,b in seam_pairs(spec)]}


def compare_crop(spec, values, indices):
    view = levels(values,spec)
    patch = [[view[i] for i in row] for row in indices]
    means = [str(Fraction(sum(row),len(row))) for row in patch]
    return {'rows':patch,'row_means':means,'total':sum(map(sum,patch))}


def source_histogram(spec, raw, segments):
    if len(raw) != spec.camera[0]*spec.camera[1]:
        raise ValueError('camera grid is incomplete')
    seen = Counter(corner_indices(spec))
    choose = [raw[index] for index in sorted(seen)]
    max_level = integer(segments,'histogram step',1,spec.peak)
    recorded = Counter((value // max_level)*max_level for value in choose)
    all_values = Counter((value // max_level)*max_level for value in raw)
    return {'used_pixels':len(choose),'discarded_pixels':len(raw)-len(choose),
            'used':dict(sorted(recorded.items())),'all':dict(sorted(all_values.items()))}


def seam_report(spec, raw):
    pixels = levels(raw,spec)
    pairs = []
    for row,(a,b) in enumerate(seam_pairs(spec)):
        pairs.append({'row':row,'left':pixels[a],'right':pixels[b],'difference':pixels[a]-pixels[b]})
    return {'rows':pairs,'matched':sum(item['difference']==0 for item in pairs),
            'worst':max(abs(item['difference']) for item in pairs)}


def retained_levels(spec, before, after):
    left,right = levels(before,spec),levels(after,spec)
    groups = {name:Counter() for name in ('left','right')}
    groups_left,groups_right = logical_split(spec)
    for indices,cabinet in ((groups_left,'left'),(groups_right,'right')):
        for position in indices:
            first,second = left[position],right[position]
            direction = 'raised' if first<second else 'lowered' if first>second else 'unchanged'
            groups[cabinet][direction] += 1
    return {'changes':{name:dict(group) for name,group in groups.items()},'floor_total':sum(min(x,y) for x,y in zip(left,right))}


def projection_stability(spec, original, revised):
    before = legacy(spec,original)
    after = legacy(spec,revised)
    changed = sum(a!=b for a,b in zip(original,revised))
    output = compare_levels(spec,list(before.levels),list(after.levels))
    return {'changed_in_camera':changed,'changed_in_output':len(output['changed']),
            'source_flux_delta':sum(revised)-sum(original),'output':output}


def overlay_report(spec, reference, check, tolerance):
    first,second = levels(reference,spec),levels(check,spec)
    limit = integer(tolerance,'tolerance',0,spec.peak)
    left,right = logical_split(spec)
    groups = []
    for panel,indices in (('left',left),('right',right)):
        distances = [abs(first[index]-second[index]) for index in indices]
        groups.append({'panel':panel,'within':sum(delta<=limit for delta in distances),'total':len(indices),
                       'max':max(distances),'error':sum(distances)})
    return {'tolerance':limit,'panels':groups}


def brightness_runs(spec, raw):
    pixels = levels(raw,spec)
    width,height = spec.lamps
    result = []
    for row in range(height):
        offset = 0
        spans = []
        for level,items in groupby(pixels[row*width:(row+1)*width]):
            count = sum(1 for _ in items)
            spans.append({'start':offset,'end':offset+count,'level':level,
                          'cabinet':'left' if offset+count<=spec.seam else 'right' if offset>=spec.seam else 'both'})
            offset += count
        result.append({'row':row,'spans':spans})
    return {'rows':result,'count':sum(len(record['spans']) for record in result)}


def edge_loss(spec, raw):
    pixels = levels(raw,spec)
    width,height = spec.lamps
    patterns = []
    for boundary in range(1,width):
        offsets = [pixels[row*width+boundary]-pixels[row*width+boundary-1] for row in range(height)]
        patterns.append({'column':boundary,'abs_sum':sum(abs(value) for value in offsets),
                         'largest':max(abs(value) for value in offsets),'signed_sum':sum(offsets)})
    return {'boundaries':patterns,'seam':patterns[spec.seam-1]}
