import importlib.util
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

PATH = Path(__file__).with_name('verify_package.py')


class PackageTests(unittest.TestCase):
    def verifier(self):
        self.assertTrue(PATH.is_file(), 'portable integrity verifier is missing')
        spec = importlib.util.spec_from_file_location('verify_package', PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def fixture(self, root):
        (root / 'data').mkdir()
        (root / 'data' / 'one.js').write_bytes(b'hello')
        (root / '完整性清单.json').write_text(json.dumps({'files':[
            {'path':'data/one.js','bytes':5,'sha256':hashlib.sha256(b'hello').hexdigest()}
        ]}), encoding='utf-8')

    def test_changed_data_is_reported(self):
        module = self.verifier()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            self.assertEqual(module.verify(root), [])
            (root / 'data' / 'one.js').write_bytes(b'changed')
            self.assertTrue(module.verify(root))

    def test_missing_asset_is_reported(self):
        module = self.verifier()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / 'data' / 'one.js').rename(root / 'data' / 'moved.js')
            self.assertTrue(module.verify(root))

    def test_manifest_traversal_is_rejected(self):
        module = self.verifier()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '完整性清单.json').write_text(json.dumps({'files':[
                {'path':'../private.txt','bytes':0,'sha256':'0'*64}
            ]}),encoding='utf-8')
            self.assertTrue(module.verify(root))


if __name__ == '__main__':
    unittest.main()
