from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.repositories import oms as oms_repo
from app.repositories import returns as returns_repo
from app.repositories import support as support_repo
from app.seed_db import seed_from_xlsx


class TestSqliteRules(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    conn: sqlite3.Connection

    @classmethod
    def setUpClass(cls) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        xlsx = repo_root / "customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx"
        if not xlsx.is_file():
            raise unittest.SkipTest(f"Missing workbook: {xlsx}")
        cls._tmpdir = tempfile.TemporaryDirectory()
        db = Path(cls._tmpdir.name) / "rules.db"
        seed_from_xlsx(db, xlsx)
        cls.conn = sqlite3.connect(db)
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()
        cls._tmpdir.cleanup()

    def test_order_shipped_when_shipment_has_ship_date(self) -> None:
        self.assertTrue(oms_repo.order_is_shipped(self.conn, "ORD_0000001"))

    def test_order_not_shipped_when_no_shipment_row(self) -> None:
        self.assertFalse(oms_repo.order_is_shipped(self.conn, "ORD_0007747"))

    def test_cancel_updates_status(self) -> None:
        oid = "ORD_0007747"
        self.assertFalse(oms_repo.order_is_shipped(self.conn, oid))
        oms_repo.set_order_status(self.conn, oid, "CANCELLED")
        self.conn.commit()
        row = oms_repo.get_order(self.conn, oid)
        self.assertIsNotNone(row)
        self.assertEqual((row["status"] or "").upper(), "CANCELLED")

    def test_insert_return_and_support(self) -> None:
        returns_repo.insert_return(
            self.conn, "RET-TEST1", "ORD_0007747", "wrong item", "requested"
        )
        support_repo.insert_case(self.conn, "CASE-TEST1", "ORD_0007747", "escalate", "open")
        self.conn.commit()
        r = returns_repo.get_return(self.conn, "RET-TEST1")
        self.assertIsNotNone(r)
        self.assertEqual(r["order_id"], "ORD_0007747")
        c = support_repo.get_case(self.conn, "CASE-TEST1")
        self.assertIsNotNone(c)
        self.assertEqual(c["issue"], "escalate")


if __name__ == "__main__":
    unittest.main()
