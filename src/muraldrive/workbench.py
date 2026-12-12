"""Dispatch commands to a single installation store transaction."""
from .archive import service as archive
from .canvas import service as canvas
from .canvas.contracts import Absent, integer, shape, word
from .capture import service as capture
from .emitter import service as emitter
from .frame import service as frame
from .frame.compose import compose_frame
from .harness import service as harness
from .resample import service as resample


def named(body, key):
    shape(body,key,key)
    return word(body[key],key)


def coordinate(spec, body, camera=False):
    shape(body,'x y','coordinate')
    w,h = spec.camera if camera else spec.lamps
    return integer(body['x'],'x',0,w-1),integer(body['y'],'y',0,h-1)


def extract(body, field):
    shape(body,field,field)
    return body[field]


def read_capture(db, spec, body):
    return capture.observations(spec,capture.read(spec,body))


def compare_capture(db, spec, request):
    shape(request,'before after','source delta')
    return capture.delta(capture.read(spec,{'blocks':request['before']}),capture.read(spec,{'blocks':request['after']}))


def pixel_history(db, spec, body):
    shape(body,'x y blocks','pixel history')
    x,y = coordinate(spec,{'x':body['x'],'y':body['y']},camera=True)
    return capture.pixel_history(spec,{'blocks':body['blocks']},y,x)


def show_projection(db, spec, body):
    source = capture.complete(spec,capture.read(spec,body))
    return resample.input_projection(spec,source)


def crop(db, spec, body):
    shape(body,'frame box','inspect crop')
    return frame.crop(db,spec,word(body['frame'],'frame'),body['box'])


def compare_frame(db, spec, body):
    shape(body,'before after','frame comparison')
    return frame.compare(db,spec,word(body['before'],'before'),word(body['after'],'after'))


def compare_wires(db, spec, body):
    shape(body,'before after','wiring comparison')
    left = integer(body['before'],'before',0,2**31-1)
    right = integer(body['after'],'after',0,2**31-1)
    return harness.compare(db,spec,left,right)


def catalog(db, spec, body):
    shape(body,'after limit','frame index')
    return frame.catalog(db,integer(body['after'],'after',0,2**53-1),integer(body['limit'],'limit',1,100))


def emitted_history(db, spec, body):
    shape(body,'frame limit','emission history')
    return archive.history(db,word(body['frame'],'frame'),integer(body['limit'],'limit',1,100))


def source_histogram(db, spec, body):
    shape(body,'blocks step','sample usage')
    values = capture.complete(spec,capture.read(spec,{'blocks':body['blocks']}))
    return resample.source_histogram(spec,values,body['step'])


def locate(db, spec, body):
    shape(body,'attempt index','historic lamp')
    return emitter.locate(db,spec,word(body['attempt'],'attempt'),integer(body['index'],'index',0,spec.size-1))


def transitions(db, spec, body):
    shape(body,'before after','address transition')
    return archive.transition(db,word(body['before'],'before'),word(body['after'],'after'))


def frame_with_capture(db, spec, body, handler):
    shape(body,'frame blocks','frame capture check')
    return handler(db,spec,word(body['frame'],'frame'),{'blocks':body['blocks']})


def address_history(db, spec, body):
    shape(body,'address limit','address history')
    return archive.address_history(db,word(body['address'],'address'),integer(body['limit'],'limit',1,100))


def epoch_body(body):
    return integer(extract(body,'epoch'),'epoch',0,2**31-1)


def with_scan(db, spec, body):
    shape(body,'attempt epoch','view under another scan')
    return emitter.history_under_scan(db,spec,word(body['attempt'],'attempt'),integer(body['epoch'],'epoch',0,2**31-1))


def wire_points(db, spec, body):
    shape(body,'epoch indices','address assignment')
    epoch = integer(body['epoch'],'epoch',0,2**31-1)
    if not isinstance(body['indices'],list) or len(body['indices']) > 100:
        raise ValueError('provide an array of at most 100 coordinates')
    indices = [integer(i,'index',0,spec.size-1) for i in body['indices']]
    return harness.match_points(db,spec,epoch,indices)


def dual_capture(db, spec, body):
    shape(body,'before after','projection comparison')
    captures = [capture.complete(spec,capture.read(spec,{'blocks':body[key]})) for key in ('before','after')]
    return resample.projection_stability(spec,*captures)


def two_levels(db, spec, body):
    shape(body,'before after','power retention')
    return resample.retained_levels(spec,body['before'],body['after'])


def overlay(db, spec, body):
    shape(body,'reference check tolerance','overlay')
    return resample.overlay_report(spec,body['reference'],body['check'],body['tolerance'])


def drafts(db, spec, body):
    shape(body,'before after','draft comparison')
    return frame.compare_drafts(db,spec,word(body['before'],'before'),word(body['after'],'after'))


def by_epoch(db, spec, body):
    shape(body,'frame epoch','frame wire comparison')
    return frame.wire_diff(db,spec,word(body['frame'],'frame'),integer(body['epoch'],'epoch',0,2**31-1))


def diff_attempts(db, spec, body):
    shape(body,'before after','visible frame comparison')
    return emitter.compare_attempts(db,spec,word(body['before'],'before'),word(body['after'],'after'))


def capture_region(db, spec, body):
    shape(body,'box blocks','capture region')
    box = body['box']
    shape(box,'x y width height','camera box')
    x = integer(box['x'],'x',0,spec.camera[0]-1)
    y = integer(box['y'],'y',0,spec.camera[1]-1)
    width = integer(box['width'],'width',1,spec.camera[0]-x)
    height = integer(box['height'],'height',1,spec.camera[1]-y)
    data = capture.read(spec,{'blocks':body['blocks']})
    return capture.coverage_region(data,x,y,width,height)


def cabinet_check(db, spec, body):
    shape(body,'attempt cabinet','cabinet inspection')
    return emitter.check_panel(db,spec,word(body['attempt'],'attempt'),word(body['cabinet'],'cabinet'))


def output_page(db, spec, body):
    shape(body,'after limit','output page')
    start = integer(body['after'],'after',0,2**53-1)
    count = integer(body['limit'],'limit',1,100)
    return archive.history_page(db,start,count)


READ = {
    'capture-region':capture_region,'check-panel':cabinet_check,'output-page':output_page,
    'brightness-runs':lambda db,spec,body:resample.brightness_runs(spec,extract(body,'levels')),
    'edge-loss':lambda db,spec,body:resample.edge_loss(spec,extract(body,'levels')),
    'wire-frame':by_epoch,'attempt-diff':diff_attempts,
    'wire-order':lambda db,spec,body:harness.live_order(db,spec),
    'camera-window':lambda db,spec,body:canvas.overlap_window(spec,body),
    'placement':lambda db,spec,body:canvas.placement(spec,body),
    'revisions':lambda db,spec,body:capture.revision_report(spec,capture.read(spec,body)),
    'seam':lambda db,spec,body:resample.seam_report(spec,extract(body,'levels')),
    'retained-levels':two_levels,'projection-diff':dual_capture,'overlay':overlay,
    'address-trace':lambda db,spec,body:harness.history_for(db,spec,named(body,'address')),
    'cabinet-wires':lambda db,spec,body:harness.cabinet_status(db,spec,epoch_body(body)),
    'scan-context':lambda db,spec,body:harness.scan_context(db,spec,named(body,'scan')),
    'wire-points':wire_points,'frame-lineage':lambda db,spec,body:frame.frame_lineage(db,spec,named(body,'evidence')),
    'project-frame':lambda db,spec,body:frame_with_capture(db,spec,body,frame.measure_against_capture),
    'source-check':lambda db,spec,body:frame_with_capture(db,spec,body,frame.verify_evidence),'draft-diff':drafts,
    'cabinet-audit':lambda db,spec,body:emitter.cabinet_audit(db,spec,named(body,'attempt')),
    'inspect-packet':lambda db,spec,body:emitter.inspection_packet(db,spec,named(body,'frame')),
    'under-scan':with_scan,'address-history':address_history,'epoch-summary':lambda db,spec,body:archive.epoch_summary(db),
    'layout':lambda db,spec,body:canvas.describe(spec),
    'layout-diff':lambda db,spec,body:canvas.compare_layout(spec,body),
    'geometry':lambda db,spec,body:canvas.geometry_report(spec),
    'footprint':lambda db,spec,body:canvas.footprint(spec,*coordinate(spec,body)),
    'inspect-capture':read_capture,'capture-diff':compare_capture,'pixel-history':pixel_history,
    'source-rows':lambda db,spec,body:capture.bands(capture.read(spec,body),spec.camera[1]),
    'projection':show_projection,'sample-usage':source_histogram,
    'sample-location':lambda db,spec,body:resample.trace_cell(spec,*reversed(coordinate(spec,body))),
    'brightness':lambda db,spec,body:resample.stats(spec,extract(body,'levels')),
    'wires':lambda db,spec,body:harness.report(db,spec,integer(extract(body,'epoch'),'epoch',0,2**31-1)),
    'scan-history':lambda db,spec,body:harness.history(db,spec),'wiring-diff':compare_wires,
    'frames':catalog,'frame':lambda db,spec,body:frame.details(db,spec,named(body,'frame')),
    'frame-diff':compare_frame,'crop':crop,
    'preview-writes':lambda db,spec,body:frame.transmission_preview(db,spec,named(body,'frame')),
    'cabinet-image':lambda db,spec,body:frame.materialize_cabinets(db,spec,named(body,'frame')),
    'readback':lambda db,spec,body:emitter.readback(db,spec),'locate':locate,
    'audit':lambda db,spec,body:emitter.audit(db,spec,named(body,'attempt')),
    'display-diff':lambda db,spec,body:emitter.diff_display(db,spec,named(body,'attempt')),
    'ledger':lambda db,spec,body:archive.counts(db),'integrity':lambda db,spec,body:archive.check_snapshot(db),
    'emissions':emitted_history,'transitions':transitions,
}
WRITE = {'compile':frame.compile_frame,'compose':compose_frame,'import-frame':frame.import_frame,
         'scan-wires':harness.change,'light':emitter.light,'send-addresses':emitter.addressed}
COMMANDS = sorted(set(READ)|set(WRITE)|{'install'})


def invoke(path, name, data):
    if not isinstance(data,dict):
        raise ValueError('commands require a JSON object')
    if name not in COMMANDS:
        raise Absent('unknown wall command')
    with archive.connect(path) as db, archive.transaction(db,name in WRITE or name=='install'):
        if name == 'install':
            return canvas.install(db,data)
        return (READ.get(name) or WRITE[name])(db,canvas.current(db),data)
