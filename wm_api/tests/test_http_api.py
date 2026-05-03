from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from app.seed_db import seed_from_xlsx


class TestHttpApi(unittest.TestCase):
    client: object

    @classmethod
    def setUpClass(cls) -> None:
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            raise unittest.SkipTest(
                "fastapi not installed; from repo root: source .venv/bin/activate && pip install -r requirements.txt"
            )
        from app.main import app

        repo_root = Path(__file__).resolve().parent.parent
        xlsx = repo_root / "customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx"
        if not xlsx.is_file():
            raise unittest.SkipTest(f"Missing workbook: {xlsx}")
        tmp = tempfile.TemporaryDirectory()
        cls._tmpdir = tmp
        db = Path(tmp.name) / "api.db"
        seed_from_xlsx(db, xlsx)
        os.environ["WM_API_DB"] = str(db)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_health(self) -> None:
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_get_order_with_items_and_customer(self) -> None:
        r = self.client.get("/api/oms/orders/ORD_0000001")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["order_id"], "ORD_0000001")
        self.assertTrue(body.get("customer"))
        self.assertIsInstance(body["items"], list)
        self.assertGreaterEqual(len(body["items"]), 1)

    def test_list_customer_orders(self) -> None:
        r = self.client.get("/api/oms/customers/CUST_000873/orders")
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json(), list)

    def test_cancel_conflict_when_shipped(self) -> None:
        r = self.client.post("/api/oms/orders/ORD_0000001/cancel")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"]["code"], "ORDER_ALREADY_SHIPPED")

    def test_cancel_ok_when_not_shipped(self) -> None:
        r = self.client.post("/api/oms/orders/ORD_0007747/cancel")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"].upper(), "CANCELLED")

    def test_cancel_idempotent(self) -> None:
        r = self.client.post("/api/oms/orders/ORD_0007747/cancel")
        self.assertEqual(r.status_code, 200)

    def test_shipment_with_events(self) -> None:
        r = self.client.get("/api/logistics/shipments/SHIP_OS7KJKA8")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["shipment_id"], "SHIP_OS7KJKA8")
        self.assertGreaterEqual(len(body["events"]), 1)

    def test_list_shipments_for_order(self) -> None:
        r = self.client.get("/api/logistics/orders/ORD_0000001/shipments")
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json(), list)

    def test_product_with_availability(self) -> None:
        r = self.client.get("/api/catalog/products/PROD_000000")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["product_id"], "PROD_000000")
        self.assertIn("availability", body)

    def test_list_products_filter(self) -> None:
        r = self.client.get("/api/catalog/products?q=pro")
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json(), list)

    def test_get_return(self) -> None:
        r = self.client.get("/api/returns/RET_C7ZQZK1I")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["return_id"], "RET_C7ZQZK1I")

    def test_create_return_and_list(self) -> None:
        r = self.client.post(
            "/api/returns/",
            json={"order_id": "ORD_0002254", "reason": "changed mind"},
        )
        self.assertEqual(r.status_code, 201)
        rid = r.json()["return_id"]
        g = self.client.get(f"/api/returns/{rid}")
        self.assertEqual(g.status_code, 200)
        lst = self.client.get("/api/returns/orders/ORD_0002254/returns")
        self.assertEqual(lst.status_code, 200)
        ids = [x["return_id"] for x in lst.json()]
        self.assertIn(rid, ids)

    def test_support_case_create_and_get(self) -> None:
        r = self.client.post(
            "/api/support/cases",
            json={"order_id": "ORD_0002254", "issue": "need human"},
        )
        self.assertEqual(r.status_code, 201)
        cid = r.json()["case_id"]
        g = self.client.get(f"/api/support/cases/{cid}")
        self.assertEqual(g.status_code, 200)
        self.assertEqual(g.json()["issue"], "need human")


if __name__ == "__main__":
    unittest.main()
