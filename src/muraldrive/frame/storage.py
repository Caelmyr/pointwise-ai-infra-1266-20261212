"""Immutable frame index for audit and repeated controller use."""
import json
from ..canvas.contracts import Absent, canonical
from .contracts import Frame


def save(db, frame):
    body = frame.document()
    db.execute('INSERT OR IGNORE INTO frames VALUES (?,?)',(body['frame'],canonical(body)))
    return body


def read(db, frame):
    record = db.execute('SELECT body FROM frames WHERE frame=?',(frame,)).fetchone()
    if not record:
        raise Absent('unknown logical frame')
    return Frame.restore(json.loads(record[0]))


def catalog(db, after, count):
    items = db.execute('SELECT rowid,body FROM frames WHERE rowid>? ORDER BY rowid LIMIT ?',
                       (after,count+1)).fetchall()
    more = len(items) > count
    selected = items[:count]
    return {'frames':[{'sequence':order,**Frame.restore(json.loads(raw)).document()} for order,raw in selected],
            'next':selected[-1][0] if more else None}
