"""Real capture timing and a production diagnostic wall session."""
import json
from pathlib import Path
import random
from statistics import mean
from time import perf_counter
import tracemalloc

from .canvas.service import parse
from .capture.service import collect, complete, identity, windows
from .resample.service import legacy
from .workbench import invoke


def demo(path):
    samples = Path('examples')
    invoke(path,'install',json.loads((samples/'layout.json').read_text()))
    frame = invoke(path,'compose',{'edition':'demo-edition','files':[
        str(samples/'initial.jsonl'),str(samples/'corrected.jsonl')],'width':3})
    invoke(path,'scan-wires',json.loads((samples/'harness-scan.json').read_text()))
    receipt = invoke(path,'light',{'frame':frame['frame'],'attempt':'demo-light'})
    return {'compose':frame,'receipt':receipt,'display':invoke(path,'readback',{}),
            'audit':invoke(path,'audit',{'attempt':'demo-light'})}


def scene(rows, seed):
    rng = random.Random(seed)
    tile_height = (rows+15)//16
    layout = parse({'wall':'bench-wall','camera':[16,tile_height],'lamps':[8,1],'seam':4,
                    'peak':255,'left':[f'l{x}' for x in range(4)],'right':[f'r{x}' for x in range(4)]})
    raw = [{'valid':True,'x':x,'y':y,'revision':1,'level':rng.randrange(256)}
           for y in range(tile_height) for x in range(16)]
    return layout,raw


def run(spec, rows, width):
    scan = collect(spec,windows(rows,width))
    return identity(scan), legacy(spec,complete(spec,scan)).levels


def bench(rows, width, rounds, seed):
    spec, raw = scene(rows,seed)
    times = []
    tracemalloc.start()
    try:
        for _ in range(rounds):
            started = perf_counter()
            source,levels = run(spec,raw,width)
            times.append(perf_counter()-started)
        memory = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    rank = (rounds*95+99)//100-1
    return {'rows':len(raw),'rounds':rounds,'width':width,'source':source,'levels':list(levels),
            'rows_per_second':round(len(raw)/mean(times),2),'p95_ms':round(sorted(times)[rank]*1000,3),
            'peak_bytes':memory}


def fuzz(rows, rounds, seed):
    spec,raw = scene(rows,seed)
    rng = random.Random(seed)
    source,levels = run(spec,raw,len(raw))
    for _ in range(rounds):
        records = [*raw,*raw[::6],{'valid':False,'x':'padding'}]
        rng.shuffle(records)
        if run(spec,records,rng.randrange(1,65)) != (source,levels):
            raise AssertionError('sample order or padding affected projection')
    return {'identical':True,'rounds':rounds,'seed':seed,'rows':len(raw),'source':source}
