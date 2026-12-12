"""Recover ordered source pixels and produce a stable evidence identifier."""
from collections import Counter
from ..canvas.contracts import checksum
from .contracts import Pixel, Scan
from .transport import blocks, windows


def collect(spec, chunks):
    last = {}
    known = {}
    padding = replayed = physical = 0
    for block in chunks:
        if not isinstance(block,list):
            raise ValueError('every microbatch must be a list')
        for raw in block:
            physical += 1
            if not isinstance(raw,dict) or type(raw.get('valid')) is not bool:
                raise ValueError('camera pixel requires a Boolean valid flag')
            if not raw['valid']:
                padding += 1
                continue
            pixel = Pixel.parse(raw,spec)
            identity = (*pixel.point,pixel.revision)
            former = known.setdefault(identity,pixel)
            if former != pixel:
                raise ValueError(f'conflicting revision {pixel.revision} at {pixel.x},{pixel.y}')
            if former is not pixel:
                replayed += 1
                continue
            old = last.get(pixel.point)
            if old is None or old.revision < pixel.revision:
                last[pixel.point] = pixel
    return Scan(tuple(sorted(last.values())),physical,padding,replayed,len(known)-len(last))


def read(spec, body):
    return collect(spec,blocks(body))


def identity(scan):
    return checksum([sample.document() for sample in scan.samples])


def complete(spec, scan):
    if len(scan.samples) != spec.camera[0]*spec.camera[1]:
        first = scan.missing(spec.camera)[:4]
        raise ValueError(f'camera source has uncovered pixels starting at {first}')
    return [sample.level for sample in scan.samples]


def observations(spec, scan):
    levels = Counter(pixel.level for pixel in scan.samples)
    return {'source':identity(scan),'latest':len(scan.samples),'physical':scan.physical,
            'padding':scan.padding,'replayed':scan.replayed,'superseded':scan.older,
            'histogram':{str(level):count for level,count in sorted(levels.items())},
            'missing':scan.missing(spec.camera)}


def delta(before, after):
    old = before.positions()
    fresh = after.positions()
    updates = []
    for position in sorted(set(old) | set(fresh)):
        left = old.get(position)
        right = fresh.get(position)
        if left == right:
            continue
        updates.append({'x':position[1],'y':position[0],
                        'before':left.document() if left else None,'after':right.document() if right else None})
    return {'before':identity(before),'after':identity(after),'updates':updates}


def bands(scan, rows):
    estimates = [{'pixels':0,'total':0,'unique_levels':set()} for _ in range(rows)]
    for pixel in scan.samples:
        data = estimates[pixel.y]
        data['pixels'] += 1
        data['total'] += pixel.level
        data['unique_levels'].add(pixel.level)
    return [{'y':index,**entry,'unique_levels':sorted(entry['unique_levels'])}
            for index,entry in enumerate(estimates)]


def pixel_history(spec, body, y, x):
    found = {}
    repeated = 0
    for block in blocks(body):
        if not isinstance(block,list):
            raise ValueError('every microbatch must be a list')
        for raw in block:
            if not isinstance(raw,dict) or type(raw.get('valid')) is not bool:
                raise ValueError('camera pixel requires a Boolean valid flag')
            if not raw['valid'] or (raw.get('y'),raw.get('x')) != (y,x):
                continue
            entry = Pixel.parse(raw,spec)
            previous = found.setdefault(entry.revision,entry)
            if previous != entry:
                raise ValueError(f'conflicting revision {entry.revision} at {x},{y}')
            repeated += previous is not entry
    return {'x':x,'y':y,'repeated':repeated,'revisions':[found[k].document() for k in sorted(found)]}


def revision_report(spec, scan):
    revisions = Counter(pixel.revision for pixel in scan.samples)
    rows = {}
    for pixel in scan.samples:
        current = rows.setdefault(pixel.y,{'first':pixel.revision,'last':pixel.revision,'count':0})
        current['first'] = min(current['first'],pixel.revision)
        current['last'] = max(current['last'],pixel.revision)
        current['count'] += 1
    incomplete = [index for index in range(spec.camera[1]) if rows.get(index,{}).get('count') != spec.camera[0]]
    return {'source':identity(scan),'revision_counts':{str(k):v for k,v in sorted(revisions.items())},
            'rows':[{**data,'y':index} for index,data in sorted(rows.items())],
            'incomplete_rows':incomplete}


def coverage_region(scan, x, y, width, height):
    observed = scan.positions()
    missing = []
    used = []
    for row in range(y,y+height):
        for column in range(x,x+width):
            item = observed.get((row,column))
            if item is None:
                missing.append([column,row])
            else:
                used.append(item)
    histogram = Counter(sample.level for sample in used)
    return {'source':identity(scan),'covered':len(used),'missing':missing,
            'patch_digest':checksum([sample.document() for sample in used]),
            'level_histogram':{str(level):count for level,count in sorted(histogram.items())},
            'bounds':{'x':x,'y':y,'width':width,'height':height}}
