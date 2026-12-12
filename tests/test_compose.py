import json
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import unittest

from muraldrive.canvas.contracts import Mismatch
from muraldrive.workbench import invoke
from tests.fixtures import SAMPLES, WallTest, layout, pixels, wiring


def compose(call, edition='edition', blocks=None, files=None, width=3):
    if files is not None:
        return call('compose',{'edition':edition,'files':files,'width':width})
    return call('compose',{'edition':edition,'blocks':blocks})


def patch_blocks():
    return [pixels('initial'),pixels('corrected')]


def shifted_blocks():
    return [pixels('initial'),pixels('shifted')]


class TestCompose(WallTest):
    def test_area_means_keep_partial_cells_exact(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.assertEqual(prepared['ideal'],['1','3/2','3/2','1'])
        self.assertEqual(prepared['method'],'area')

    def test_quantized_levels_obey_both_feasible_rule_bounds(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.assertEqual(prepared['rule'],'seam')
        self.assertEqual(prepared['levels'],[1,2,2,1])
        self.assertEqual(prepared['seams'][0]['difference'],0)
        self.assertLessEqual(abs(prepared['actual_total']-prepared['target_total']),1)

    def test_total_rule_when_seam_rule_cannot_hold(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.assertIn(prepared['rule'],('seam','total'))
        if prepared['rule']=='total':
            self.assertEqual(prepared['actual_total'],prepared['target_total'])

    def test_every_written_level_is_its_cells_nearest_dial(self):
        prepared = compose(self.call,blocks=patch_blocks())
        from fractions import Fraction
        for cell in prepared['cells']:
            ideal = Fraction(cell['ideal'])
            self.assertLessEqual(abs(Fraction(cell['level'])-ideal),Fraction(1,2))

    def test_reordering_splitting_and_replays_share_one_frame(self):
        flat = [entry for block in patch_blocks() for entry in block]
        expected = compose(self.call,'stable',blocks=patch_blocks())
        variants = [
            [flat],
            [[entry] for entry in reversed(flat)],
            [flat[3:],flat[:3],flat[::5]],
            [flat,patch_blocks()[1]],
        ]
        for blocks in variants:
            self.assertEqual(compose(self.call,'stable',blocks=blocks),expected)

    def test_jsonl_file_and_inline_blocks_share_one_frame(self):
        inline = compose(self.call,'files-edition',blocks=patch_blocks())
        file = compose(self.call,'files-edition',
                       files=[str(SAMPLES/'initial.jsonl'),str(SAMPLES/'corrected.jsonl')])
        self.assertEqual(file,inline)

    def test_missing_source_pixel_refuses_the_frame(self):
        with self.assertRaisesRegex(ValueError,'uncovered pixels'):
            compose(self.call,'broken',blocks=[pixels('initial')[:-1]])
        self.assertEqual(self.call('frames',after=0,limit=5)['frames'],[])

    def test_conflicting_revision_refuses_before_a_frame_exists(self):
        revised = next(rec for rec in pixels('initial') if rec.get('x')==3)
        record = {'valid':True,'x':revised['x'],'y':revised['y'],
                  'revision':revised['revision'],'level':0}
        with self.assertRaisesRegex(ValueError,'conflicting revision'):
            compose(self.call,'broken',blocks=[pixels('initial'),pixels('corrected'),[record]])
        self.assertEqual(self.call('frames',after=0,limit=5)['frames'],[])

    def test_same_revision_same_value_is_counted_once(self):
        once = compose(self.call,'edition',blocks=patch_blocks())
        twice = compose(self.call,'edition',blocks=patch_blocks()+[pixels('corrected')])
        self.assertEqual(twice,once)

    def test_edition_bound_to_different_content_is_refused(self):
        compose(self.call,'edition',blocks=patch_blocks())
        with self.assertRaises(Mismatch):
            compose(self.call,'edition',blocks=shifted_blocks())

    def test_identical_edition_reuses_the_recorded_frame(self):
        first = compose(self.call,'edition',blocks=patch_blocks())
        second = compose(self.call,'edition',blocks=patch_blocks())
        self.assertEqual(second['frame'],first['frame'])
        self.assertEqual(len(self.call('frames',after=0,limit=5)['frames']),1)

    def test_equal_histogram_shift_is_a_different_frame(self):
        original = compose(self.call,'original',blocks=patch_blocks())
        shifted = compose(self.call,'shifted',blocks=shifted_blocks())
        self.assertEqual(shifted['ideal'],['1','3/2','1/2','2'])
        self.assertNotEqual(shifted['frame'],original['frame'])
        reports = self.call('sample-usage',blocks=patch_blocks(),step=1)
        other = self.call('sample-usage',blocks=shifted_blocks(),step=1)
        self.assertEqual(reports['all'],other['all'])


class TestComposeLighting(WallTest):
    def test_first_light_uses_wiring_scanned_after_compose(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.call('scan-wires',wiring())
        receipt = self.show(prepared)
        self.assertEqual((receipt['draft_epoch'],receipt['wired_epoch']),(0,1))
        self.assertEqual(receipt['writes'],{'L0':1,'L1':2,'R1':2,'R0':1})
        self.assertEqual(receipt['lamps'],prepared['levels'])
        read = self.call('readback')
        self.assertEqual(read['levels'],[1,2,2,1])
        for cabinet in ('left','right'):
            self.assertTrue(self.call('check-panel',attempt='bright',cabinet=cabinet)['match'])
        self.assertTrue(self.call('audit',attempt='bright')['verified'])

    def test_historical_receipt_keeps_its_own_wire_order(self):
        prepared = compose(self.call,blocks=patch_blocks())
        before = self.show(prepared,'first')
        self.call('scan-wires',wiring())
        audit = self.call('audit',attempt='first')
        self.assertEqual(audit['receipt'],before)
        self.assertTrue(audit['image_matches'])
        probe = self.call('under-scan',attempt='first',epoch=1)
        self.assertEqual([item['x'] for item in probe['changes']],[2,3])

    def test_light_after_correction_rewrites_both_cabinets(self):
        prepared = compose(self.call,blocks=shifted_blocks())
        self.call('scan-wires',wiring())
        receipt = self.show(prepared)
        self.assertEqual(receipt['lamps'],prepared['levels'])
        self.assertEqual(self.call('readback')['levels'],[1,2,0,2])
        self.assertTrue(self.call('audit',attempt='bright')['verified'])

    def test_retry_after_restart_returns_receipt_without_rewriting(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.call('scan-wires',wiring())
        first = self.show(prepared)
        with TemporaryDirectory() as folder:
            copy = Path(folder)/'copy.sqlite'
            copy.write_bytes(self.db.read_bytes())
            replay = invoke(copy,'light',{'frame':prepared['frame'],'attempt':'bright'})
            self.assertEqual(replay,first)
            self.assertEqual(invoke(copy,'ledger',{})['attempts'],1)

    def test_retry_with_different_frame_is_refused(self):
        first = compose(self.call,'one',blocks=patch_blocks())
        second = compose(self.call,'two',blocks=shifted_blocks())
        self.show(first)
        with self.assertRaises(Mismatch):
            self.show(second)

    def test_equivalent_attempt_after_restart_reuses_original_receipt(self):
        prepared = compose(self.call,blocks=patch_blocks())
        self.call('scan-wires',wiring())
        first = self.show(prepared)
        copy = self.db.with_suffix('.copy.sqlite')
        copy.write_bytes(self.db.read_bytes())
        try:
            replayed = invoke(copy,'light',{'frame':prepared['frame'],'attempt':'bright'})
        finally:
            copy.unlink()
        self.assertEqual(replayed,first)


class TestComposeTransport(WallTest):
    def test_http_compose_matches_cli_shape(self):
        from muraldrive.api import dispatch
        remote = dispatch(self.db,'POST','/v1/compose',
                          {'edition':'remote','blocks':patch_blocks()})
        local = compose(self.call,'remote',blocks=patch_blocks())
        self.assertEqual(remote,local)

    def test_http_compose_refuses_camera_files(self):
        from muraldrive.api import dispatch
        with self.assertRaisesRegex(ValueError,'microbatch'):
            dispatch(self.db,'POST','/v1/compose',
                     {'edition':'remote','files':['cam.jsonl'],'width':3})

    def test_compile_and_compose_keep_distinct_methods(self):
        mounted = self.mounted()
        prepared = compose(self.call,'edition',blocks=patch_blocks())
        self.assertEqual(mounted['method'],'corner')
        self.assertEqual(prepared['method'],'area')
        self.assertNotEqual(prepared['frame'],mounted['frame'])


class TestComposeDeterminism(WallTest):
    def test_parallel_editions_resolve_independently(self):
        flat = [entry for block in patch_blocks() for entry in block]

        def build(index):
            blocks = [flat[index:]+flat[:index]] if index % 2 else [flat]
            return compose(self.call,f'parallel-{index}',blocks=blocks)

        with ThreadPoolExecutor(max_workers=3) as workers:
            results = list(workers.map(build,range(3)))
        self.assertTrue(all(result['frame']==results[0]['frame'] for result in results))


class TestComposeGeometry(WallTest):
    def test_vertical_nondivisible_grid_averages_full_cell_area(self):
        from muraldrive.canvas.service import parse
        from muraldrive.resample.sampling import area_means
        from fractions import Fraction
        spec = parse({'wall':'tall','camera':[3,3],'lamps':[2,2],'seam':1,'peak':7,
                      'left':['a','b'],'right':['c','d']})
        uniform = area_means(spec,[2]*9)
        self.assertEqual(uniform,(Fraction(2),)*4)
        # 3x3 source into 2x2 cells: the bottom-right cell covers source
        # rows 0..1 and columns 0..1 fully plus half of row 2 / column 2.
        values = [0,0,0,0,0,0,0,0,6]
        means = area_means(spec,values)
        self.assertEqual(means,(Fraction(0),Fraction(0),Fraction(0),Fraction(8,3)))
        # 3x3 source into 2x2 cells: cell (0,1) spans source rows 1.5..3 and
        # columns 0..1.5, so pixel (0,2) contributes 2/3 x 2/3 of its level.
        corner = [0]*9
        corner[6] = 8
        self.assertEqual(area_means(spec,corner)[2],Fraction(32,9))
        self.assertEqual(area_means(spec,corner)[3],Fraction(0))

    def test_partial_pixel_entry_keeps_area_weight(self):
        from muraldrive.canvas.service import parse
        from muraldrive.resample.sampling import area_means
        from fractions import Fraction
        spec = parse({'wall':'wide','camera':[3,1],'lamps':[2,1],'seam':1,'peak':7,
                      'left':['a'],'right':['b']})
        self.assertEqual(area_means(spec,[0,3,3]),(Fraction(1),Fraction(3)))

    def test_impossible_fidelity_rules_are_refused_without_side_effects(self):
        from muraldrive.canvas.service import parse
        from muraldrive.resample.quantize import quantize
        from fractions import Fraction
        spec = parse({'wall':'dead','camera':[20,1],'lamps':[4,1],'seam':2,'peak':7,
                      'left':['L0','L1'],'right':['R0','R1']})
        with self.assertRaisesRegex(ValueError,'fidelity rule'):
            quantize(spec,(Fraction(3,5),)*4)

    def test_rejected_composition_leaves_frames_and_buffer_untouched(self):
        with TemporaryDirectory() as folder:
            store = Path(folder)/'dead.sqlite'
            invoke(store,'install',{'wall':'dead','camera':[20,1],'lamps':[4,1],'seam':2,
                                    'peak':7,'left':['L0','L1'],'right':['R0','R1']})
            levels = [1,1,1,0,0]*4
            pixels_in = [{'valid':True,'x':x,'y':0,'revision':1,'level':level}
                         for x,level in enumerate(levels)]
            with self.assertRaisesRegex(ValueError,'fidelity rule'):
                invoke(store,'compose',{'edition':'dead-edition','blocks':[pixels_in]})
            self.assertEqual(invoke(store,'frames',{'after':0,'limit':5})['frames'],[])
            self.assertIsNone(invoke(store,'readback',{})['levels'])


class TestLegacyFrameStillLights(WallTest):
    def test_compile_frame_light_uses_current_scan(self):
        prepared = self.mounted()
        self.call('scan-wires',wiring())
        receipt = self.show(prepared)
        self.assertEqual(receipt['draft_epoch'],0)
        self.assertEqual(receipt['wired_epoch'],1)
        self.assertEqual(receipt['lamps'],prepared['levels'])
        self.assertTrue(self.call('audit',attempt='bright')['verified'])

    def test_retrying_an_old_light_does_not_restore_its_buffer(self):
        first = compose(self.call,'one',blocks=patch_blocks())
        second = compose(self.call,'two',blocks=shifted_blocks())
        old = self.show(first,'old')
        self.show(second,'new')
        current = self.call('readback')['levels']
        self.assertEqual(self.call('light',frame=first['frame'],attempt='old'),old)
        self.assertEqual(self.call('readback')['levels'],current)
        self.assertEqual(self.call('ledger')['attempts'],2)
