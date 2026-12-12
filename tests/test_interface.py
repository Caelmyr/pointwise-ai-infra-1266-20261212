from muraldrive.api import dispatch
from muraldrive.canvas.contracts import Absent
from tests.fixtures import WallTest, pixels


class TestInterface(WallTest):
    def test_health_and_routes_are_transport_commands(self):
        self.assertTrue(dispatch(self.db,'GET','/healthz')['ok'])
        self.assertIn('/v1/light',dispatch(self.db,'GET','/routes')['POST'])

    def test_transport_only_accepts_remote_blocks(self):
        with self.assertRaisesRegex(ValueError,'microbatch'):
            dispatch(self.db,'POST','/v1/compile',{'files':['cam.jsonl'],'width':3})

    def test_unknown_post_command_reports_missing(self):
        with self.assertRaises(Absent):
            dispatch(self.db,'POST','/v1/unrelated',{})

    def test_remote_compilation_shared_with_operator_transaction(self):
        result = dispatch(self.db,'POST','/v1/compile',{'blocks':[pixels('initial'),pixels('corrected')]})
        self.assertEqual(result,self.mounted())
