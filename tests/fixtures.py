import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from muraldrive.workbench import invoke


SAMPLES = Path(__file__).resolve().parents[1]/'examples'


def layout():
    return json.loads((SAMPLES/'layout.json').read_text())


def wiring():
    return json.loads((SAMPLES/'harness-scan.json').read_text())


def pixels(name):
    return [json.loads(row) for row in (SAMPLES/f'{name}.jsonl').read_text().splitlines()]


class WallTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name)/'wall.sqlite'
        self.installed = self.call('install',layout())

    def call(self, operation, payload=None, **params):
        return invoke(self.db,operation,params if payload is None else payload)

    def mounted(self):
        return self.call('compile',blocks=[pixels('initial'),pixels('corrected')])

    def operator_image(self):
        return self.call('import-frame',evidence='test-camera',levels=[1,2,2,1])

    def show(self, image, attempt='bright'):
        return self.call('light',frame=image['frame'],attempt=attempt)
