"""Maintain explicit, historical continuity across cabinet scans."""
import json
from ..canvas.contracts import Absent, Mismatch, canonical
from .addresses import decode, encode, mapping, moves, point_addresses
from .contracts import Rewire, Wiring


def original(spec):
    return Wiring(0,'initial',spec.left,spec.right)


def stored(row):
    value = json.loads(row)
    return Wiring(value['epoch'],value['scan'],tuple(value['left']),tuple(value['right']))


def current(db, spec):
    row = db.execute('SELECT result FROM scans ORDER BY epoch DESC LIMIT 1').fetchone()
    return stored(row[0]) if row else original(spec)


def at(db, spec, epoch):
    if epoch == 0:
        return original(spec)
    row = db.execute('SELECT result FROM scans WHERE epoch=?',(epoch,)).fetchone()
    if not row:
        raise Absent('harness epoch is missing')
    return stored(row[0])


def change(db, spec, data):
    scan = Rewire.parse(data)
    serialized = canonical(scan.document())
    prior = db.execute('SELECT request,result FROM scans WHERE scan=?',(scan.scan,)).fetchone()
    if prior:
        if prior[0] != serialized:
            raise Mismatch('scan already records different wiring')
        return json.loads(prior[1])
    live = current(db,spec)
    if live.epoch != scan.expected:
        raise Mismatch('scan is based on an outdated harness epoch')
    if len(set(scan.left)) != len(scan.left) or set(scan.left) != set(spec.left):
        raise ValueError('left harness must permute its own addresses')
    if len(set(scan.right)) != len(scan.right) or set(scan.right) != set(spec.right):
        raise ValueError('right harness must permute its own addresses')
    result = Wiring(live.epoch+1,scan.scan,scan.left,scan.right).document()
    db.execute('INSERT INTO scans VALUES (?,?,?,?)',(scan.scan,result['epoch'],serialized,canonical(result)))
    return result


def report(db, spec, epoch):
    witness = at(db,spec,epoch)
    return {'wiring':witness.document(),'digest':witness.digest,
            'mapping':{str(index):address for index,address in sorted(mapping(spec,witness).items())},
            'moves_since_install':moves(spec,original(spec),witness)}


def history(db, spec):
    return [original(spec).document(),*(json.loads(row[0]) for row in db.execute('SELECT result FROM scans ORDER BY epoch'))]


def compare(db, spec, by, to):
    earlier = at(db,spec,by)
    later = at(db,spec,to)
    return {'from':earlier.digest,'to':later.digest,'changed':moves(spec,earlier,later)}


def history_for(db, spec, address):
    rows = []
    first = original(spec)
    side = 'left' if address in spec.left else 'right' if address in spec.right else None
    if side is None:
        raise Absent('address is not wired in this installation')
    snapshots = [first]
    snapshots.extend(stored(row[0]) for row in db.execute('SELECT result FROM scans ORDER BY epoch'))
    for item in snapshots:
        inverse = {pin:position for position,pin in mapping(spec,item).items()}
        rows.append({'epoch':item.epoch,'scan':item.scan,'logical_index':inverse[address]})
    return {'address':address,'side':side,'history':rows}


def cabinet_status(db, spec, epoch):
    harness = at(db,spec,epoch)
    initial = original(spec)
    changes = {}
    for side in ('left','right'):
        start = getattr(initial,side)
        latest = getattr(harness,side)
        slot = {pin:index for index,pin in enumerate(latest)}
        differences = [{'address':pin,'initial_slot':index,'actual_slot':slot[pin]}
                       for index,pin in enumerate(start) if index!=slot[pin]]
        changes[side] = {'addresses':len(latest),'unchanged':len(latest)-len(differences),'moved':differences}
    return {'epoch':epoch,'scan':harness.scan,'cabinets':changes}


def scan_context(db, spec, label):
    stored_scan = db.execute('SELECT request,result FROM scans WHERE scan=?',(label,)).fetchone()
    if stored_scan is None:
        raise Absent('scan has not been recorded')
    request, data = map(json.loads,stored_scan)
    live = current(db,spec)
    return {'request':request,'result':data,'still_live':data['epoch']==live.epoch,
            'changes':compare(db,spec,request['expected'],data['epoch'])['changed']}


def match_points(db, spec, epoch, indices):
    prepared = at(db,spec,epoch)
    live = current(db,spec)
    return {'from_epoch':prepared.epoch,'live_epoch':live.epoch,
            'points':point_addresses(spec,prepared,live,indices)}


def live_order(db, spec):
    live = current(db,spec)
    addresses = mapping(spec,live)
    width,height = spec.lamps
    rows = [[addresses[row*width+col] for col in range(width)] for row in range(height)]
    return {'epoch':live.epoch,'rows':rows,'cabinet_split':spec.seam}
