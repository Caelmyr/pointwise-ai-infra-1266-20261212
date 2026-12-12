"""Compose an area-accurate frame from camera microbatches and light it once."""
import json
from ..canvas.contracts import Mismatch, canonical, shape, word
from ..capture import service as capture
from ..harness import service as harness
from ..resample.sampling import area_means
from ..resample.quantize import plan as quantize_plan
from .contracts import Frame
from .storage import save


def compose_frame(db, spec, body):
    """Prepare one composed edition and record it atomically off the live scan.

    ``edition`` identifies the framed result.  The same edition with the same
    source means (and therefore the same frame) reuses the stored composition;
    a different source under the same identifier is refused.  ``blocks`` is any
    number of microbatches (or the CLI's ``files``/``width`` sample files):
    splitting, tail blocks, reordering and replays all collapse to the same
    adopted pixels before any geometry is applied.
    """
    if not isinstance(body,dict):
        raise ValueError('compose requires a JSON object')
    if 'files' in body:
        shape(body,'edition files width','compose request')
        capture_body = {'files':body['files'],'width':body['width']}
    else:
        shape(body,'edition blocks','compose request')
        capture_body = {'blocks':body['blocks']}
    edition = word(body['edition'],'edition')
    scan = capture.read(spec,capture_body)
    source = capture.complete(spec,scan)
    evidence = capture.identity(scan)
    means = area_means(spec,source)
    report = quantize_plan(spec,means)
    identity = canonical({'evidence':evidence,'means':[str(value) for value in means],
                          'layout':spec.digest})
    frame = Frame(spec.digest,evidence,'area',harness.current(db,spec).epoch,
                  tuple(report['levels']))
    prior = db.execute('SELECT content,frame,report FROM compositions WHERE edition=?',(edition,)).fetchone()
    if prior:
        if prior[0] != identity:
            raise Mismatch('edition already names a different composition')
        return json.loads(prior[2])
    document = frame.document()
    save(db,frame)
    summary = {'edition':edition,'frame':document['frame'],'layout':spec.digest,
               'evidence':evidence,'method':'area','epoch':frame.epoch,
               'ideal':[str(value) for value in means],**report}
    db.execute('INSERT INTO compositions VALUES (?,?,?,?)',
               (edition,identity,document['frame'],canonical(summary)))
    return summary


def composition(db, edition):
    row = db.execute('SELECT result FROM compositions WHERE edition=?',(edition,)).fetchone()
    return json.loads(row[0]) if row else None
