from muraldrive.canvas.contracts import Mismatch
from tests.fixtures import WallTest, wiring


class TestEmitter(WallTest):
    def test_real_address_writes_are_visible_for_initial_layout(self):
        prepared = self.operator_image()
        result = self.show(prepared)
        read = self.call('readback')
        self.assertEqual(read['writes'],result['writes'])
        self.assertEqual(read['levels'],prepared['levels'])

    def test_no_display_before_first_submission(self):
        result = self.call('readback')
        self.assertIsNone(result['levels'])
        self.assertEqual(result['writes'],{})

    def test_invalid_addressed_packet_is_atomic(self):
        prepared = self.operator_image()
        with self.assertRaisesRegex(Mismatch,'does not deliver'):
            self.call('send-addresses',attempt='target',frame=prepared['frame'],epoch=0,
                      writes={'L0':1,'L1':2,'R0':1,'R1':2})
        self.assertEqual(self.call('ledger')['attempts'],0)
        self.assertIsNone(self.call('readback')['last_attempt'])

    def test_fresh_harness_address_packet_lights_the_reference(self):
        prepared = self.operator_image()
        self.call('scan-wires',wiring())
        result = self.call('send-addresses',attempt='target',frame=prepared['frame'],epoch=1,
                           writes={'L0':1,'L1':2,'R0':1,'R1':2})
        self.assertEqual(result['lamps'],[1,2,2,1])
        self.assertTrue(self.call('audit',attempt='target')['image_matches'])
        panel = self.call('check-panel',attempt='target',cabinet='right')
        self.assertTrue(panel['match'])
        self.assertEqual([cell['address'] for cell in panel['cells']],['R1','R0'])

    def test_historical_audit_uses_emission_time_wire_meaning(self):
        prepared = self.operator_image()
        before = self.show(prepared)
        self.call('scan-wires',wiring())
        audit = self.call('audit',attempt='bright')
        self.assertEqual(audit['receipt'],before)
        self.assertTrue(audit['image_matches'])
        self.assertEqual(self.call('readback')['levels'],[1,2,1,2])

    def test_address_level_callback_targets_the_historical_slot(self):
        self.show(self.operator_image())
        self.call('scan-wires',wiring())
        result = self.call('locate',attempt='bright',index=2)
        self.assertEqual((result['address'],result['epoch'],result['level']),('R0',0,2))

    def test_transfer_of_old_buffer_under_new_scan_exposes_seam_error(self):
        prepared = self.operator_image()
        self.show(prepared)
        self.call('scan-wires',wiring())
        probe = self.call('under-scan',attempt='bright',epoch=1)
        self.assertEqual(probe['levels'],[1,2,1,2])
        self.assertEqual([item['x'] for item in probe['changes']],[2,3])

    def test_outdated_maintenance_epoch_does_not_replace_buffer(self):
        prepared = self.operator_image()
        initial = self.show(prepared)
        self.call('scan-wires',wiring())
        with self.assertRaisesRegex(Mismatch,'current harness epoch'):
            self.call('send-addresses',attempt='maintenance',frame=prepared['frame'],epoch=0,writes=initial['writes'])
        self.assertEqual(self.call('ledger')['attempts'],1)

    def test_relight_after_rewire_tracks_current_wires_not_draft_wires(self):
        image = self.operator_image()
        first = self.show(image,'first')
        self.call('scan-wires',wiring())
        second = self.show(image,'second')
        result = self.call('attempt-diff',before='first',after='second')
        self.assertEqual(result['epochs'],[0,1])
        self.assertTrue(result['same_frame'])
        self.assertEqual(result['changed'],[])
        self.assertEqual([first['writes']['R1'],second['writes']['R1']],[1,2])
        self.assertEqual(second['lamps'],[1,2,2,1])
