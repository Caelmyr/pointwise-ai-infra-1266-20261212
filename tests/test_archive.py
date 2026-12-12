from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from muraldrive.archive.service import connect, transaction
from muraldrive.canvas.contracts import Mismatch
from tests.fixtures import WallTest, wiring


class TestArchive(WallTest):
    def test_repeated_attempt_returns_original_transaction(self):
        frame = self.operator_image()
        first = self.show(frame)
        self.call('scan-wires',wiring())
        self.assertEqual(self.show(frame),first)
        self.assertEqual(self.call('ledger')['attempts'],1)

    def test_repeated_attempt_with_new_frame_conflicts(self):
        self.show(self.operator_image())
        with self.assertRaises(Mismatch):
            self.show(self.mounted())
        self.assertEqual(self.call('ledger')['attempts'],1)

    def test_output_transaction_rollback_retains_earlier_addresses(self):
        self.show(self.operator_image())
        with connect(self.db) as db:
            with self.assertRaisesRegex(RuntimeError,'abort rehearsal'):
                with transaction(db,True):
                    db.execute('UPDATE lamps SET brightness=0')
                    raise RuntimeError('abort rehearsal')
        self.assertEqual(self.call('readback')['levels'],[1,2,2,1])

    def test_integrity_finds_wrong_physical_address(self):
        self.show(self.operator_image())
        with connect(self.db) as db, transaction(db,True):
            db.execute("UPDATE lamps SET brightness=0 WHERE address='R0'")
        result = self.call('integrity')
        self.assertFalse(result['valid'])
        self.assertEqual(result['different_addresses'],['R0'])

    def test_frame_history_keeps_each_emission_epoch(self):
        frame = self.operator_image()
        self.show(frame,'first')
        self.call('scan-wires',wiring())
        self.show(frame,'second')
        receipts = self.call('emissions',frame=frame['frame'],limit=5)
        self.assertEqual([row['wired_epoch'] for row in receipts],[1,0])

    def test_address_history_keeps_output_attempt(self):
        self.show(self.operator_image())
        self.show(self.mounted(),'late')
        history = self.call('address-history',address='R0',limit=2)['history']
        self.assertEqual([(row['attempt'],row['level']) for row in history],[('late',3),('bright',2)])

    def test_epoch_report_distinguishes_historical_flux(self):
        frame = self.operator_image()
        self.show(frame,'first')
        self.call('scan-wires',wiring())
        self.show(frame,'second')
        epochs = self.call('epoch-summary')['epochs']
        self.assertEqual([epochs[key]['sum_flux'] for key in ('0','1')],[6,6])
        self.assertEqual(epochs['1']['last'],'second')


    def test_output_page_has_a_stable_sequence_and_exact_entry(self):
        frame = self.operator_image()
        first = self.show(frame,'z-first')
        second = self.show(frame,'a-second')
        first_page = self.call('output-page',after=0,limit=1)
        second_page = self.call('output-page',after=first_page['next'],limit=1)
        self.assertEqual(first_page['entries'][0]['receipt'],first['receipt'])
        self.assertEqual(second_page['entries'][0]['receipt'],second['receipt'])
        self.assertIsNone(second_page['next'])


class TestStorage(unittest.TestCase):
    def test_parallel_first_open_installs_one_schema(self):
        with TemporaryDirectory() as root:
            path = Path(root)/'concurrent.sqlite'
            gate = Barrier(3,timeout=5)

            def query_once():
                gate.wait()
                with connect(path) as db:
                    found = db.execute('PRAGMA user_version').fetchone()
                    snapshots = db.execute('SELECT COUNT(*) FROM lamps').fetchone()
                    return found,snapshots

            with ThreadPoolExecutor(max_workers=3) as workers:
                results = [workers.submit(query_once) for _ in range(3)]
                self.assertEqual([job.result() for job in results],[((1,),(0,))]*3)
