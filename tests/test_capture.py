from tests.fixtures import WallTest, SAMPLES, pixels


class TestCapture(WallTest):
    def test_late_highest_revision_wins_in_reversed_chunks(self):
        old,latest = pixels('initial'),pixels('corrected')
        first = self.call('inspect-capture',blocks=[old,latest])
        second = self.call('inspect-capture',blocks=[[r] for r in latest+old[::-1]+latest])
        self.assertEqual(first['source'],second['source'])
        self.assertEqual(second['replayed'],2)

    def test_repeated_old_revision_conflict_is_rejected(self):
        old,latest = pixels('initial'),pixels('corrected')
        revised = next(rec for rec in old if rec.get('x')==3)
        with self.assertRaisesRegex(ValueError,'conflicting revision'):
            self.call('inspect-capture',blocks=[latest,old,[{**revised,'level':0}]])

    def test_padding_with_invalid_coordinate_is_ignored(self):
        row = {'valid':False,'x':10**10,'y':'wrong transport field'}
        data = self.call('inspect-capture',blocks=[[row]])
        self.assertEqual((data['padding'],data['latest']),(1,0))

    def test_physical_tail_block_contributes_to_output(self):
        expected = self.call('inspect-capture',blocks=[pixels('initial')])
        file = self.call('inspect-capture',files=[str(SAMPLES/'initial.jsonl')],width=4)
        self.assertEqual(file['source'],expected['source'])
        self.assertEqual(file['missing'],[])

    def test_missing_pixel_rejects_before_installing_frame(self):
        with self.assertRaisesRegex(ValueError,'uncovered pixels'):
            self.call('compile',blocks=[pixels('initial')[:-1]])
        self.assertEqual(self.call('frames',after=0,limit=2)['frames'],[])

    def test_history_collapses_replays_and_keeps_versions(self):
        old,new = pixels('initial'),pixels('corrected')
        report = self.call('pixel-history',blocks=[new,old,new],x=4,y=0)
        self.assertEqual([entry['level'] for entry in report['revisions']],[2,3])
        self.assertEqual(report['repeated'],1)

    def test_capture_revision_counts_and_incomplete_rows(self):
        report = self.call('revisions',blocks=[pixels('initial')[:-1],pixels('corrected')])
        self.assertEqual(report['incomplete_rows'],[0])
        self.assertEqual(report['revision_counts'],{'1':5,'2':2})

    def test_same_histogram_still_preserves_shift_in_physical_coordinates(self):
        initial = pixels('initial')
        original = [initial,pixels('corrected')]
        shifted = [initial,pixels('shifted')]
        first = self.call('inspect-capture',blocks=original)
        second = self.call('inspect-capture',blocks=shifted)
        self.assertEqual(first['histogram'],second['histogram'])
        comparison = self.call('capture-diff',before=original,after=shifted)
        self.assertNotEqual(comparison['before'],comparison['after'])
        self.assertEqual([entry['x'] for entry in comparison['updates']],[4,5,7])


    def test_patch_provenance_reports_missing_coordinates_in_patch(self):
        body = {'box':{'x':6,'y':0,'width':2,'height':1},'blocks':[pixels('initial')[:-1]]}
        partial = self.call('capture-region',body)
        exact = self.call('capture-region',{**body,'blocks':[pixels('initial')]})
        self.assertNotEqual(partial['patch_digest'],exact['patch_digest'])
        self.assertEqual(partial['missing'],[[7,0]])
        self.assertEqual(exact['level_histogram'],{'1':2})
