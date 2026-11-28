import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from fctia.brain.model_integrity import verify_model

class ModelIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.revision="a"*40
        self.weights=self.root/"model.safetensors"
        self.weights.write_bytes(b"synthetic fixture, not real weights")
        self.manifest=self.root/"fctia-manifest.json"
        self.manifest.write_text(json.dumps({"revision":self.revision,"files":{
            self.weights.name:hashlib.sha256(self.weights.read_bytes()).hexdigest()}}))
    def test_valid(self):
        self.assertEqual(verify_model(self.root,self.revision)["verified_files"],1)
    def test_modified(self):
        self.weights.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            verify_model(self.root,self.revision)
    def test_missing(self):
        self.weights.unlink()
        with self.assertRaises(ValueError):
            verify_model(self.root,self.revision)
    def test_extra(self):
        (self.root/"unexpected.py").write_text("pass")
        with self.assertRaises(ValueError):
            verify_model(self.root,self.revision)
    def test_revision(self):
        with self.assertRaises(ValueError):
            verify_model(self.root,"b"*40)
    def test_symlink(self):
        (self.root/"alias").symlink_to(self.weights)
        with self.assertRaises(ValueError):
            verify_model(self.root,self.revision)
