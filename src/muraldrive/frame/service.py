"""Prepare a logical frame from the installed renderer or an operator card."""
import json

from ..canvas.contracts import shape, word
from ..canvas.service import logical_split, patch
from ..capture import service as capture
from ..harness import service as harness
from ..resample import service as resample
from ..resample.contracts import levels
from .contracts import Frame
from .storage import catalog, read, save


def compile_frame(db, spec, body):
    scan = capture.read(spec,body)
    source = capture.complete(spec,scan)
    projected = resample.legacy(spec,source)
    live = harness.current(db,spec)
    frame = Frame(spec.digest,capture.identity(scan),'corner',live.epoch,projected.levels)
    return save(db,frame)


def import_frame(db, spec, body):
    shape(body,'evidence levels','logical frame')
    source = word(body['evidence'],'evidence')
    pixels = levels(body['levels'],spec)
    live = harness.current(db,spec)
    return save(db,Frame(spec.digest,source,'operator',live.epoch,pixels))


def compare(db, spec, before, after):
    first = read(db,before)
    second = read(db,after)
    diff = resample.compare_levels(spec,list(first.levels),list(second.levels))
    return {'same_evidence':first.evidence==second.evidence,'epoch_delta':second.epoch-first.epoch,**diff}


def details(db, spec, identifier):
    frame = read(db,identifier)
    return {**frame.document(),'brightness':resample.describe(spec,frame.levels),
            'draft_wiring':harness.at(db,spec,frame.epoch).document()}


def crop(db, spec, identifier, bounds):
    frame = read(db,identifier)
    region = patch(spec,bounds)
    view = resample.compare_crop(spec,list(frame.levels),region['indices'])
    return {'frame':identifier,'region':region,**view}


def transmission_preview(db, spec, identifier):
    prepared = read(db,identifier)
    past = harness.at(db,spec,prepared.epoch)
    live = harness.current(db,spec)
    recorded = harness.encode(spec,prepared.levels,past)
    desired = harness.encode(spec,prepared.levels,live)
    difference = {address:{'draft':recorded[address],'live':desired[address]}
                  for address in sorted(recorded) if recorded[address] != desired[address]}
    return {'frame':identifier,'draft_epoch':past.epoch,'live_epoch':live.epoch,
            'address_changes':difference,'affected':len(difference)}


def materialize_cabinets(db, spec, identifier):
    prepared = read(db,identifier)
    group = []
    for label,indices in zip(('left','right'),logical_split(spec)):
        panel = [prepared.levels[index] for index in indices]
        group.append({'cabinet':label,'pixels':len(panel),'flux':sum(panel),'peak':max(panel)})
    return {'frame':identifier,'panels':group}


def frame_lineage(db, spec, source):
    records = []
    for seq,body in db.execute('SELECT rowid,body FROM frames ORDER BY rowid'):
        decoded = json.loads(body)
        if decoded['evidence'] != source:
            continue
        prepared = Frame.restore(decoded)
        if prepared.layout != spec.digest:
            continue
        records.append({'sequence':seq,'frame':decoded['frame'],'epoch':prepared.epoch,
                        'method':prepared.method,'flux':sum(prepared.levels)})
    return {'evidence':source,'frames':records}


def measure_against_capture(db, spec, identifier, body):
    prepared = read(db,identifier)
    scan = capture.read(spec,body)
    source = capture.complete(spec,scan)
    approximation = resample.legacy(spec,source)
    differences = resample.compare_levels(spec,list(approximation.levels),list(prepared.levels))
    return {'frame':identifier,'capture':capture.identity(scan),'same_evidence':prepared.evidence==capture.identity(scan),
            'legacy_difference':differences}


def compare_drafts(db, spec, first, second):
    one,two = read(db,first),read(db,second)
    past = harness.at(db,spec,one.epoch)
    revised = harness.at(db,spec,two.epoch)
    old_values = harness.encode(spec,one.levels,past)
    new_values = harness.encode(spec,two.levels,revised)
    changes = [{'address':pin,'from':old_values[pin],'to':new_values[pin]}
               for pin in sorted(old_values) if old_values[pin] != new_values[pin]]
    return {'from':first,'to':second,'same_epoch':one.epoch==two.epoch,
            'same_logical_levels':one.levels==two.levels,'changed_addresses':changes}


def verify_evidence(db, spec, identifier, body):
    prepared = read(db,identifier)
    scan = capture.read(spec,body)
    same = capture.identity(scan)==prepared.evidence
    view = capture.observations(spec,scan)
    return {'frame':identifier,'complete':not view['missing'],'source_matches':same,
            'recorded_source':prepared.evidence,'capture':view['source'],'observations':view['latest']}


def wire_diff(db, spec, identifier, epoch):
    artifact = read(db,identifier)
    draft = harness.at(db,spec,artifact.epoch)
    comparison = harness.at(db,spec,epoch)
    first = harness.encode(spec,artifact.levels,draft)
    second = harness.encode(spec,artifact.levels,comparison)
    moved = []
    for label,addresses in (('left',comparison.left),('right',comparison.right)):
        changes = [{'address':wire,'old':first[wire],'new':second[wire]}
                   for wire in addresses if first[wire]!=second[wire]]
        moved.append({'cabinet':label,'writes_changed':len(changes),'changes':changes,
                      'flux':sum(second[wire] for wire in addresses)})
    return {'frame':identifier,'draft_epoch':draft.epoch,'comparison_epoch':epoch,'cabinets':moved}
