from tests.fixtures import WallTest, pixels


class TestResample(WallTest):
    def test_projection_records_real_corner_samples(self):
        result = self.call('projection',blocks=[pixels('initial'),pixels('corrected')])
        self.assertEqual(result['output']['rows'],[[1,0,3,1]])
        self.assertEqual(result['output']['total'],5)

    def test_peak_and_distributions_are_exact(self):
        result = self.call('brightness',levels=[1,2,1,1])
        self.assertEqual(result['mean'],'5/4')
        self.assertEqual(result['distribution'],{'1':3,'2':1})

    def test_brightness_rejects_bool_pixels(self):
        with self.assertRaises(ValueError):
            self.call('brightness',levels=[1,True,1,1])

    def test_capture_histogram_exposes_unused_camera_pixels(self):
        result = self.call('sample-usage',blocks=[pixels('initial')],step=1)
        self.assertEqual(result['discarded_pixels'],4)
        self.assertEqual(result['used'],{0:1,1:2,2:1})

    def test_contrast_is_reported_rowwise(self):
        result = self.call('seam',levels=[1,2,1,1])
        self.assertEqual(result['rows'],[{'row':0,'left':2,'right':1,'difference':1}])
        self.assertEqual(result['matched'],0)

    def test_equal_total_does_not_erase_projection_changes(self):
        old = [pixels('initial'),pixels('corrected')]
        new = [pixels('initial'),pixels('shifted')]
        diff = self.call('projection-diff',before=old,after=new)
        self.assertEqual(diff['source_flux_delta'],0)
        self.assertGreater(diff['changed_in_output'],0)

    def test_overlay_preserves_each_cabinets_error_budget(self):
        result = self.call('overlay',reference=[1,2,2,1],check=[1,2,1,2],tolerance=0)
        self.assertEqual([panel['within'] for panel in result['panels']],[2,0])
        self.assertEqual([panel['error'] for panel in result['panels']],[0,2])

    def test_equal_run_contains_both_cabinets(self):
        grouped = self.call('brightness-runs',levels=[1,2,2,1])
        self.assertEqual(grouped['count'],3)
        self.assertEqual(grouped['rows'][0]['spans'][1],{'start':1,'end':3,'level':2,'cabinet':'both'})
        losses = self.call('edge-loss',levels=[1,2,2,1])
        self.assertEqual(losses['seam'],{'column':2,'abs_sum':0,'largest':0,'signed_sum':0})

    def test_retention_groups_each_cabinet(self):
        report = self.call('retained-levels',before=[1,2,2,1],after=[1,2,1,2])
        self.assertEqual(report['changes']['right'],{'lowered':1,'raised':1})
        self.assertEqual(report['changes']['left'],{'unchanged':2})
        self.assertEqual(report['floor_total'],5)
