"""Run explicitly against a disposable PostgreSQL service only."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        host = os.environ["DSLR_TEST_HOST"]
        self.url = f"postgresql://postgres:testing@{host}/camera"
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.sql("CREATE TABLE photos (id integer PRIMARY KEY)")
        self.sql("INSERT INTO photos VALUES (1)")

    def sql(self, query):
        return subprocess.check_output(
            ["psql", "-XAt", "-vON_ERROR_STOP=1", self.url, "-c", query], text=True
        ).strip()

    def dslr(self, *args):
        result = subprocess.run(
            ["dslr", "--url", self.url, *args],
            cwd=self.directory,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        return result.stdout

    def test_snapshot_lifecycle(self):
        self.dslr("snapshot", "original")
        self.assertIn("original", self.dslr("list"))
        self.dslr("rename", "original", "renamed")
        listing = self.dslr("list")
        self.assertNotIn("original", listing)
        self.assertIn("renamed", listing)

        self.sql("INSERT INTO photos VALUES (2)")
        self.dslr("restore", "renamed")
        self.assertEqual(self.sql("SELECT id FROM photos"), "1")
        self.dslr("delete", "renamed")
        self.assertNotIn("renamed", self.dslr("list"))

    def test_export_import(self):
        self.dslr("snapshot", "archive")
        self.sql("DROP TABLE photos")
        self.dslr("export", "archive")
        (dump,) = self.directory.glob("*.dump")
        self.dslr("delete", "archive")
        self.dslr("import", dump.name, "imported")
        self.dslr("restore", "imported")
        self.assertEqual(self.sql("SELECT id FROM photos"), "1")
        self.dslr("delete", "imported")

    def tearDown(self):
        self.sql("DROP TABLE IF EXISTS photos")
