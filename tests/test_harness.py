from muraldrive.canvas.contracts import Absent, Mismatch
from tests.fixtures import WallTest, wiring


class TestHarness(WallTest):
    def test_switch_retains_original_epoch(self):
        adopted = self.call('scan-wires',wiring())
        self.assertEqual(adopted['epoch'],1)
        self.assertEqual(self.call('wires',epoch=0)['mapping']['2'],'R0')
        self.assertEqual(self.call('wires',epoch=1)['mapping']['2'],'R1')

    def test_cabinet_cannot_borrow_address_from_other_side(self):
        with self.assertRaisesRegex(ValueError,'own addresses'):
            self.call('scan-wires',{**wiring(),'right':['L1','R0']})

    def test_same_scan_id_replays_or_conflicts(self):
        first = self.call('scan-wires',wiring())
        self.assertEqual(first,self.call('scan-wires',wiring()))
        with self.assertRaises(Mismatch):
            self.call('scan-wires',{**wiring(),'expected':1})

    def test_scan_cannot_replace_an_unseen_epoch(self):
        with self.assertRaisesRegex(Mismatch,'outdated'):
            self.call('scan-wires',{**wiring(),'expected':1})
        self.assertEqual(len(self.call('scan-history')),1)

    def test_unknown_epoch_is_explicit(self):
        with self.assertRaises(Absent):
            self.call('wires',epoch=9)

    def test_same_wire_has_history_of_physical_meaning(self):
        self.call('scan-wires',wiring())
        history = self.call('address-trace',address='R0')['history']
        self.assertEqual([hit['logical_index'] for hit in history],[2,3])

    def test_wire_point_report_lists_active_and_previous_meaning(self):
        self.call('scan-wires',wiring())
        report = self.call('wire-points',epoch=0,indices=[0,2])
        self.assertEqual([row['unchanged'] for row in report['points']],[True,False])
        self.assertEqual(report['points'][1]['active'],'R1')
