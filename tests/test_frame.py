from tests.fixtures import WallTest, pixels, wiring


class TestFrame(WallTest):
    def test_file_and_inline_shape_can_share_logical_identity(self):
        first = self.mounted()
        old,new = pixels('initial'),pixels('corrected')
        second = self.call('compile',blocks=[[entry] for entry in new+old[::-1]+new])
        self.assertEqual(first,second)

    def test_operator_frame_rejects_wrong_pixel_count(self):
        with self.assertRaisesRegex(ValueError,'exactly 4'):
            self.call('import-frame',evidence='source',levels=[1,2,3])

    def test_drafting_epoch_remains_fixed_after_rescan(self):
        image = self.operator_image()
        self.call('scan-wires',wiring())
        report = self.call('frame',frame=image['frame'])
        self.assertEqual(report['epoch'],0)
        self.assertEqual(report['draft_wiring']['right'],['R0','R1'])

    def test_cropping_crosses_actual_seam(self):
        prepared = self.operator_image()
        info = self.call('crop',frame=prepared['frame'],box={'x':1,'y':0,'width':2,'height':1})
        self.assertEqual(info['rows'],[[2,2]])
        self.assertTrue(info['region']['crosses_seam'])

    def test_address_preview_finds_changed_slots(self):
        prepared = self.operator_image()
        self.call('scan-wires',wiring())
        info = self.call('preview-writes',frame=prepared['frame'])
        self.assertEqual(info['affected'],2)
        self.assertEqual(info['address_changes']['R0'],{'draft':2,'live':1})

    def test_catalog_page_keys_are_database_order(self):
        self.mounted()
        manual = self.operator_image()
        first = self.call('frames',after=0,limit=1)
        second = self.call('frames',after=first['next'],limit=1)
        self.assertEqual(second['frames'][0]['frame'],manual['frame'])
        self.assertIsNone(second['next'])

    def test_late_revisions_change_evidence_without_reusing_frame(self):
        prepared = self.mounted()
        report = self.call('source-check',frame=prepared['frame'],blocks=[pixels('initial'),pixels('shifted')])
        self.assertFalse(report['source_matches'])
        self.assertTrue(report['complete'])

    def test_wire_frame_changes_only_the_right_cabinet(self):
        original = self.operator_image()
        self.call('scan-wires',wiring())
        mapped = self.call('wire-frame',frame=original['frame'],epoch=1)
        self.assertEqual([c['flux'] for c in mapped['cabinets']],[3,3])
        self.assertEqual([c['writes_changed'] for c in mapped['cabinets']],[0,2])
        self.assertEqual(mapped['cabinets'][1]['changes'][0],{'address':'R1','old':1,'new':2})
