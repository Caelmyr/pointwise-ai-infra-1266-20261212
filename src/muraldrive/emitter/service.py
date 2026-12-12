"""Light a prepared frame and re-read physical buffers and historical receipts."""
from ..archive import service as archive
from ..canvas.contracts import Mismatch
from ..canvas.service import logical_split
from ..frame import service as frame
from ..harness import service as harness
from ..resample import service as resample
from .contracts import Addressed, Send
from .controller import commit, digest_report


def light(db, spec, body):
    """Light an image at the wiring that is live inside the commit transaction.

    The buffer is built from the current scan, not from the scan that was
    current when the image was drafted.  A harness re-scan between compose and
    the first light-up therefore moves each logical cell to its present
    address, and both cabinet buffers change in the same transaction.  The
    historical receipt still records the draft epoch plus the wired epoch, so
    audits replay old receipts under their own wiring.
    """
    request = Send.parse(body)
    previous = archive.replay(db,request.attempt,body)
    if previous is not None:
        return previous
    image = frame.read(db,request.frame)
    live = harness.current(db,spec)
    writes = harness.encode(spec,image.levels,live)
    return commit(db,spec,image,live,request,body,writes)


def addressed(db, spec, body):
    packet = Addressed.parse(spec,body)
    previous = archive.replay(db,packet.send.attempt,body)
    if previous is not None:
        return previous
    image = frame.read(db,packet.send.frame)
    live = harness.current(db,spec)
    if packet.epoch != live.epoch:
        raise Mismatch('address packet requires the current harness epoch')
    if packet.writes != harness.encode(spec,image.levels,live):
        raise Mismatch('address packet does not deliver the referenced image')
    return commit(db,spec,image,live,packet.send,body,packet.writes)


def readback(db, spec):
    buffer = archive.snapshot(db)
    live = harness.current(db,spec)
    if not buffer['writes']:
        return {**buffer,'epoch':live.epoch,'levels':None,'display':None}
    values = harness.decode(spec,buffer['writes'],live)
    return {**buffer,'epoch':live.epoch,'levels':values,'display':resample.describe(spec,values)}


def audit(db, spec, attempt):
    receipt = archive.receipt(db,attempt)
    wired = harness.at(db,spec,receipt.wired_epoch)
    image = frame.read(db,receipt.frame)
    visible = harness.decode(spec,receipt.writes,wired)
    report = digest_report(spec,visible,image.levels,wired)
    verified = visible == receipt.lamps and receipt.draft_epoch == image.epoch and image.layout == spec.digest
    return {'verified':verified,'frame':receipt.frame,'receipt':receipt.document(),**report}


def locate(db, spec, attempt, index):
    stored = archive.receipt(db,attempt)
    live = harness.at(db,spec,stored.wired_epoch)
    image = frame.read(db,stored.frame)
    address = harness.mapping(spec,live)[index]
    return {'attempt':attempt,'address':address,'index':index,'level':stored.writes[address],
            'target':image.levels[index],'epoch':stored.wired_epoch}


def diff_display(db, spec, attempt):
    latest = readback(db,spec)
    historical = archive.receipt(db,attempt)
    if latest['levels'] is None:
        return {'displayed':False,'since':attempt,'epoch':latest['epoch']}
    movement = resample.compare_levels(spec,historical.lamps,latest['levels'])
    return {'displayed':True,'since':attempt,'epoch':latest['epoch'],
            'last_attempt':latest['last_attempt'],**movement}


def cabinet_audit(db, spec, attempt):
    result = audit(db,spec,attempt)
    history = result['receipt']
    desired = frame.read(db,result['frame']).levels
    visible = history['lamps']
    live = harness.at(db,spec,history['wired_epoch'])
    mapping = harness.mapping(spec,live)
    cabinets = {}
    for panel,indices in zip(('left','right'),logical_split(spec)):
        mismatch = {mapping[index]:{'expected':desired[index],'visible':visible[index]}
                    for index in indices if desired[index]!=visible[index]}
        cabinets[panel] = {'available':len(indices),'mismatch':mismatch,
                           'flux':sum(visible[index] for index in indices)}
    return {'attempt':attempt,'epoch':live.epoch,'verified':result['verified'],'cabinets':cabinets}


def inspection_packet(db, spec, identifier):
    image = frame.read(db,identifier)
    live = harness.current(db,spec)
    draft = harness.at(db,spec,image.epoch)
    source = harness.encode(spec,image.levels,draft)
    physical = harness.decode(spec,source,live)
    return {'frame':identifier,'source_epoch':draft.epoch,'live_epoch':live.epoch,
            'expected':list(image.levels),'if_sent_now':physical,
            **digest_report(spec,physical,image.levels,live)}


def history_under_scan(db, spec, attempt, epoch):
    old = archive.receipt(db,attempt)
    live = harness.at(db,spec,epoch)
    old_harness = harness.at(db,spec,old.wired_epoch)
    if old_harness.epoch == live.epoch:
        return {'epoch':epoch,'attempt':attempt,'levels':old.lamps,'changes':[]}
    current = harness.decode(spec,old.writes,live)
    compared = resample.compare_levels(spec,old.lamps,current)
    return {'epoch':epoch,'attempt':attempt,'levels':current,'changes':compared['changed']}


def compare_attempts(db, spec, before, after):
    first,second = archive.receipt(db,before),archive.receipt(db,after)
    projected = resample.compare_levels(spec,first.lamps,second.lamps)
    locations = harness.mapping(spec,harness.at(db,spec,second.wired_epoch))
    for cell in projected['changed']:
        index = cell['y']*spec.lamps[0]+cell['x']
        cell['current_address'] = locations[index]
    return {'before':before,'after':after,'same_frame':first.frame==second.frame,
            'epochs':[first.wired_epoch,second.wired_epoch],**projected}


def check_panel(db, spec, attempt, panel):
    if panel not in ('left','right'):
        raise ValueError('cabinet must be left or right')
    recorded = archive.receipt(db,attempt)
    prepared = frame.read(db,recorded.frame)
    committed = harness.at(db,spec,recorded.wired_epoch)
    groups = logical_split(spec)
    indices = groups[0 if panel=='left' else 1]
    addresses = harness.mapping(spec,committed)
    levels = []
    for index in indices:
        level = recorded.writes[addresses[index]]
        levels.append({'index':index,'address':addresses[index],'actual':level,
                       'planned':prepared.levels[index],'consistent_storage':level==recorded.lamps[index]})
    return {'attempt':attempt,'cabinet':panel,'epoch':committed.epoch,'cells':levels,
            'match':all(row['actual']==row['planned'] and row['consistent_storage'] for row in levels)}
