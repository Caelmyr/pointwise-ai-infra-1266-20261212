"""The same two-cabinet buffer commit is used for every submission."""
from ..archive.contracts import Output
from ..archive.service import record
from ..canvas.contracts import Mismatch
from ..harness import service as harness


def commit(db, spec, image, live, request, body, writes):
    if image.layout != spec.digest:
        raise Mismatch('frame belongs to another logical canvas')
    levels = harness.decode(spec,writes,live)
    output = Output(request.attempt,request.frame,image.epoch,live.epoch,writes,levels)
    return record(db,output,body)


def digest_report(spec, actual, expected, live):
    order = harness.mapping(spec,live)
    bad = [index for index,value in enumerate(actual) if value != expected[index]]
    return {'image_matches':not bad,'wrong_cells':[{'index':index,'address':order[index],
                                                   'lit':actual[index],'desired':expected[index]} for index in bad],
            'flux_difference':sum(actual)-sum(expected)}
