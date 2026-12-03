"""Regression cases for the register and the two independent numeric review findings."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import unittest

import numpy as np

from phase_ledger import numeric_vector_equal, read_json, verify


class RegisterTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "evidence.txt").write_bytes(b"12")
        self.row = {"id":"TST-ONE","change_key":"ONE-CHANGE","phase":12,"stage":"x3",
                    "title":"Example","contributor":"Writer","reviewer":"Reader","decision":"accepted",
                    "scope":"Verified fixed example", "evidence":[{"file":"evidence.txt","bytes":2,
                    "sha256":hashlib.sha256(b"12").hexdigest()}]}

    def register(self, *rows):
        return {"schema_version":"1.0", "changes":list(rows)}

    def bad(self, row):
        with self.assertRaises((ValueError, OSError)):
            verify(self.register(row), self.root)

    def test_good_and_empty_future(self):
        result = verify(self.register(self.row), self.root)
        self.assertEqual(result["counts_by_phase"][12]["accepted"], 1)
        self.assertEqual(result["counts_by_phase"][16]["accepted"], 0)
        self.assertEqual(result["evidence_files"], 1)

    def test_repeated_id_and_key(self):
        for new_id, new_key in [("TST-ONE", "SECOND-CHANGE"), ("TST-TWO", "ONE-CHANGE")]:
            with self.subTest(id=new_id,key=new_key), self.assertRaises(ValueError):
                verify(self.register(self.row, dict(self.row,id=new_id,change_key=new_key)), self.root)

    def test_reject_integral_float_boolean_and_bad_hash(self):
        for update in ({"bytes":2.0},{"bytes":True},{"sha256":"0"*64}):
            row=deepcopy(self.row)
            row["evidence"][0].update(update)
            self.bad(row)

    def test_unknown_version(self):
        with self.assertRaises(ValueError):
            verify(dict(self.register(self.row),schema_version="2.0"), self.root)

    def test_reject_outside_root_and_absolute(self):
        for path in ["../sibling.txt","/absolute.txt","C:/drive.txt"]:
            row=deepcopy(self.row)
            row["evidence"][0]["file"]=path
            self.bad(row)

    def test_repeated_json_keys(self):
        p=self.root/"repeat.json"
        p.write_bytes(b'{"phase":12,"phase":13}')
        with self.assertRaises(ValueError):
            read_json(p)

    def test_extra_fields_and_missing_acceptor(self):
        self.bad(dict(self.row, reviewer=None))
        self.bad(dict(self.row, extra_field=True))

    def test_proposals_have_no_accepted_credit(self):
        result=verify(self.register(dict(self.row,decision="proposed",reviewer=None)), self.root)
        self.assertEqual(result["counts_by_phase"][12], {"accepted":0,"proposed":1,"held":0})

    def test_integers_remain_exact(self):
        self.assertFalse(numeric_vector_equal([2**53],[2**53+1]))
        self.assertFalse(numeric_vector_equal([float(2**53)],[np.int64(2**53+1)]))
        self.assertTrue(numeric_vector_equal([10**90,9.0],[10**90,9]))

    def test_caller_flags_preserved(self):
        sample=np.array([9.0,5.0])
        self.assertTrue(numeric_vector_equal(sample,sample))
        self.assertTrue(sample.flags.writeable)

    def test_time_values_are_distinct_from_json_numbers(self):
        for values in ([np.timedelta64(1, "ns")], np.array([1], dtype="timedelta64[ns]"),
                       [np.datetime64("2026-12-03")], [np.complex128(1)]):
            with self.subTest(vector=values), self.assertRaises(ValueError):
                numeric_vector_equal(values, [1])

    def test_floating_point_values_compare_as_exact_ratios(self):
        self.assertTrue(numeric_vector_equal([np.float32(1.5)], [1.5]))
        self.assertFalse(numeric_vector_equal([np.float32(0.1)], [0.1]))
        self.assertTrue(numeric_vector_equal([np.uint64(2**63 + 1)], [2**63 + 1]))

    def test_no_broadcast_or_nonfinite_values(self):
        self.assertFalse(numeric_vector_equal([1],[1,1]))
        for values in ([],[True],[float("nan")],[[1,2]]):
            with self.subTest(vector=values), self.assertRaises(ValueError):
                numeric_vector_equal(values,[1,2])


if __name__ == "__main__":
    unittest.main()
