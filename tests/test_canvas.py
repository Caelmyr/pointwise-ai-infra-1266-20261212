from muraldrive.canvas.contracts import Mismatch
from tests.fixtures import WallTest, layout


class TestCanvas(WallTest):
    def test_repeated_layout_keeps_same_digest(self):
        self.assertEqual(self.call('install',layout())['digest'],self.installed['digest'])

    def test_install_rejects_a_different_wall(self):
        with self.assertRaises(Mismatch):
            self.call('install',{**layout(),'wall':'other'})

    def test_left_right_share_no_address(self):
        with self.assertRaisesRegex(ValueError,'disjoint'):
            self.call('install',{**layout(),'right':['L0','R1']})

    def test_rational_footprint_is_not_rounded(self):
        view = self.call('footprint',x=2,y=0)
        self.assertEqual(view['x'],{'lo':16,'hi':24,'denominator':4})
        self.assertEqual(view['cabinet'],'right')

    def test_geometry_describes_real_seam_and_coverage(self):
        view = self.call('geometry')
        self.assertEqual(view['cell_width'],{'numerator':8,'denominator':4})
        self.assertEqual(self.installed['seam_pairs'],[(1,2)])

    def test_placement_detects_reversed_but_same_address_pool(self):
        layout_data = layout()
        report = self.call('placement',cabinets={'left':layout_data['left'],'right':layout_data['right'][::-1]})
        self.assertEqual(report['cabinets'][1],{'cabinet':'right','unexpected':[],'missing':[],'initial_order':False})

    def test_layout_diff_keeps_geometry_separate(self):
        result = self.call('layout-diff',{**layout(),'right':['R1','R0']})
        self.assertTrue(result['compatible_pixels'])
        self.assertEqual(list(result['changes']),['right'])

    def test_multiline_nondisible_camera_window_uses_exclusive_bounds(self):
        from muraldrive.canvas.service import overlap_window, parse
        spec = parse({'wall':'tall','camera':[7,3],'lamps':[4,2],'seam':2,'peak':15,
                      'left':['a','b','c','d'],'right':['e','f','g','h']})
        report = overlap_window(spec,{'x':1,'y':0,'width':2,'height':1})
        self.assertEqual(report['camera_bounds'],{'lo':[1,0],'hi':[6,2]})
        self.assertEqual(report['camera_pixel_count'],10)
        self.assertTrue(report['region']['crosses_seam'])
