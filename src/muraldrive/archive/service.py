"""Store controller writes and verify the physical readback ledger."""
import json
from ..canvas.contracts import Absent, Mismatch, canonical
from .contracts import Output
from .storage import connect, transaction


def replay(db, attempt, body):
    row = db.execute('SELECT request,result FROM emissions WHERE attempt=?',(attempt,)).fetchone()
    if not row:
        return None
    if row[0] != canonical(body):
        raise Mismatch('attempt already names a different submission')
    return Output.restore(json.loads(row[1])).document()


def record(db, output, body):
    result = output.document()
    db.execute('INSERT INTO emissions VALUES (?,?,?,?)',
               (output.attempt,output.frame,canonical(body),canonical(result)))
    db.executemany('''INSERT INTO lamps VALUES (?,?,?) ON CONFLICT(address) DO UPDATE SET
                      brightness=excluded.brightness,attempt=excluded.attempt''',
                   [(address,value,output.attempt) for address,value in output.writes.items()])
    return result


def receipt(db, attempt):
    row = db.execute('SELECT result FROM emissions WHERE attempt=?',(attempt,)).fetchone()
    if not row:
        raise Absent('unknown light-up receipt')
    return Output.restore(json.loads(row[0]))


def snapshot(db):
    last = db.execute('SELECT attempt FROM emissions ORDER BY rowid DESC LIMIT 1').fetchone()
    physical = list(db.execute('SELECT address,brightness,attempt FROM lamps ORDER BY address'))
    return {'last_attempt':last[0] if last else None,'writes':{key:value for key,value,_ in physical},
            'origin_attempts':sorted({attempt for _,_,attempt in physical})}


def counts(db):
    attempts = db.execute('SELECT COUNT(*) FROM emissions').fetchone()[0]
    lamp_count = db.execute('SELECT COUNT(*) FROM lamps').fetchone()[0]
    frames = db.execute('SELECT COUNT(DISTINCT frame) FROM emissions').fetchone()[0]
    return {'attempts':attempts,'address_count':lamp_count,'frames_used':frames}


def history(db, frame, limit):
    samples = db.execute('SELECT result FROM emissions WHERE frame=? ORDER BY rowid DESC LIMIT ?',
                         (frame,limit)).fetchall()
    return [Output.restore(json.loads(row[0])).document() for row in samples]


def check_snapshot(db):
    observed = snapshot(db)
    if not observed['last_attempt']:
        return {'valid':not observed['writes'],'different_addresses':[]}
    committed = receipt(db,observed['last_attempt']).writes
    wires = observed['writes']
    differences = sorted(addr for addr in set(committed)|set(wires) if committed.get(addr) != wires.get(addr))
    consistent = observed['origin_attempts'] == [observed['last_attempt']]
    return {'valid':not differences and consistent,'different_addresses':differences,'single_origin':consistent}


def transition(db, before, after):
    first,second = receipt(db,before),receipt(db,after)
    altered = {}
    for wire in sorted(first.writes.keys() | second.writes.keys()):
        old,new = first.writes.get(wire),second.writes.get(wire)
        if old != new:
            altered[wire] = [old,new]
    return {'from':before,'to':after,'frame_changed':first.frame!=second.frame,
            'wiring_changed':first.wired_epoch!=second.wired_epoch,'altered':altered}


def address_history(db, address, limit):
    values = []
    for raw, in db.execute('SELECT result FROM emissions ORDER BY rowid DESC LIMIT ?',(limit,)):
        saved = Output.restore(json.loads(raw))
        if address in saved.writes:
            values.append({'attempt':saved.attempt,'frame':saved.frame,'epoch':saved.wired_epoch,
                           'level':saved.writes[address]})
    return {'address':address,'history':values}


def epoch_summary(db):
    groups = {}
    for raw, in db.execute('SELECT result FROM emissions ORDER BY rowid'):
        output = Output.restore(json.loads(raw))
        value = groups.setdefault(str(output.wired_epoch),{'count':0,'frames':set(),'sum_flux':0,'last':None})
        value['count'] += 1
        value['frames'].add(output.frame)
        value['sum_flux'] += sum(output.lamps)
        value['last'] = output.attempt
    return {'epochs':{key:{**data,'frames':sorted(data['frames'])} for key,data in groups.items()}}


def history_page(db, after, count):
    records = db.execute('SELECT rowid,result FROM emissions WHERE rowid>? ORDER BY rowid LIMIT ?',
                         (after,count+1)).fetchall()
    items = []
    for sequence,raw in records[:count]:
        current = Output.restore(json.loads(raw))
        items.append({'sequence':sequence,'attempt':current.attempt,'frame':current.frame,
                      'wired_epoch':current.wired_epoch,'address_count':len(current.writes),
                      'flux':sum(current.lamps),'receipt':current.document()['receipt']})
    return {'entries':items,'next':items[-1]['sequence'] if len(records)>count else None}
