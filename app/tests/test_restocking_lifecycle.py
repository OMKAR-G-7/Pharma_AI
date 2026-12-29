import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from unittest.mock import patch

import app.database.migrate_inventory_intelligence as migration
import app.agents.inventory_forecasting_agent as forecasting
import app.agents.restocking_agent as restocking
import app.services.restocking_service as execution


def run_tests():

    with TemporaryDirectory() as directory:

        db_path = Path(directory) / "test.db"

        def connect():

            conn = sqlite3.connect(db_path)

            conn.row_factory = sqlite3.Row

            conn.execute("PRAGMA foreign_keys = ON")

            return conn

        with closing(connect()) as conn:

            conn.executescript("""
                CREATE TABLE customers (
                    customer_id TEXT PRIMARY KEY,
                    role TEXT NOT NULL
                );

                CREATE TABLE medicines (
                    product_id INTEGER PRIMARY KEY,
                    product_name TEXT NOT NULL,
                    is_active INTEGER NOT NULL
                );

                CREATE TABLE inventory (
                    product_id INTEGER PRIMARY KEY,
                    stock_quantity INTEGER NOT NULL,
                    inventory_source TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE inventory_adjustments (
                    adjustment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    admin_id TEXT NOT NULL,
                    adjustment_type TEXT NOT NULL,
                    previous_quantity INTEGER NOT NULL,
                    new_quantity INTEGER NOT NULL,
                    quantity_change INTEGER NOT NULL,
                    inventory_source TEXT NOT NULL,
                    reason TEXT NOT NULL
                );

                INSERT INTO customers VALUES
                    ('ADMIN_TEST', 'ADMIN'),
                    ('CUSTOMER_TEST', 'CUSTOMER');

                INSERT INTO medicines VALUES
                    (1, 'DEMO Test Product', 1),
                    (2, 'Real Test Product', 1),
                    (3, 'Low Confidence Product', 1);

                INSERT INTO inventory (
                    product_id,
                    stock_quantity,
                    inventory_source
                )
                VALUES
                    (1, 5, 'SIMULATED'),
                    (2, 5, 'REAL'),
                    (3, 5, 'SIMULATED');
            """)

        def scalar(query):

            with closing(connect()) as conn:

                return conn.execute(query).fetchone()[0]

        with (
            patch.object(migration, "get_connection", connect),
            patch.object(forecasting, "get_connection", connect),
            patch.object(restocking, "get_connection", connect),
            patch.object(execution, "get_connection", connect),
            patch.object(restocking, "INVENTORY_MODE", "DEMO"),
            patch.object(execution, "INVENTORY_MODE", "DEMO"),
            patch.object(
                forecasting,
                "get_inventory_demand",
                return_value={
                    1: [2] * 60,
                    2: [2] * 60,
                    3: [2] * 3
                }
            )
        ):

            migration.migrate()

            forecast_agent = (
                forecasting.inventory_forecasting_agent
            )

            restock_agent = restocking.restocking_agent

            forecast_agent.run_cycle()

            assert scalar(
                "SELECT COUNT(*) FROM inventory_forecasts"
            ) == 3

            print("PASS: Forecast persistence")

            result = restock_agent.run_cycle()

            assert result["proposals_created"] == 1

            print("PASS: Eligible proposal generated")

            assert scalar("""
                SELECT COUNT(*)
                FROM restock_proposals
                WHERE product_id = 2
            """) == 0

            print("PASS: Real inventory protected")

            assert scalar("""
                SELECT COUNT(*)
                FROM restock_proposals
                WHERE product_id = 3
            """) == 0

            print("PASS: Low confidence protected")

            result = restock_agent.run_cycle()

            assert result["proposals_created"] == 0
            assert result["duplicates_prevented"] == 1

            print("PASS: Duplicate proposal prevented")

            proposal_id = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE status = 'PENDING'
            """)

            try:

                execution.apply_restock_proposal(
                    proposal_id,
                    "CUSTOMER_TEST"
                )

            except PermissionError:

                print("PASS: Unauthorized approval rejected")

            else:

                raise AssertionError(
                    "Unauthorized approval accepted"
                )

            result = execution.apply_restock_proposal(
                proposal_id,
                "ADMIN_TEST"
            )

            assert result["decision"] == "APPLIED"
            assert result["previous_quantity"] == 5
            assert result["new_quantity"] == 81

            print("PASS: Simulated stock replenished")

            assert scalar("""
                SELECT COUNT(*)
                FROM inventory_adjustments
            """) == 1

            print("PASS: Adjustment audit recorded")

            result = execution.apply_restock_proposal(
                proposal_id,
                "ADMIN_TEST"
            )

            assert result["decision"] == "ALREADY_APPLIED"

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 1
            """) == 81

            print("PASS: Duplicate replenishment prevented")

            forecast_agent.run_cycle()

            assert restock_agent.run_cycle()[
                "proposals_created"
            ] == 0

            print("PASS: Replenished stock not reordered")

            with closing(connect()) as conn:

                with conn:

                    conn.execute("""
                        UPDATE inventory
                        SET stock_quantity = 5
                        WHERE product_id = 1
                    """)

            forecast_agent.run_cycle()

            restock_agent.run_cycle()

            proposal_id = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE status = 'PENDING'
            """)

            with closing(connect()) as conn:

                with conn:

                    conn.execute("""
                        UPDATE inventory
                        SET stock_quantity = 6
                        WHERE product_id = 1
                    """)

            try:

                execution.apply_restock_proposal(
                    proposal_id,
                    "ADMIN_TEST"
                )

            except ValueError:

                print("PASS: Changed stock blocks approval")

            else:

                raise AssertionError(
                    "Stale proposal was applied"
                )

            forecast_agent.run_cycle()

            restock_agent.run_cycle()

            assert scalar(f"""
                SELECT COUNT(*)
                FROM restock_proposals
                WHERE proposal_id = {proposal_id}
                  AND status = 'CANCELLED'
            """) == 1

            print("PASS: Stale proposal cancelled")

            new_id = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE status = 'PENDING'
            """)

            result = execution.reject_restock_proposal(
                new_id,
                "ADMIN_TEST"
            )

            assert result["decision"] == "REJECTED"

            print("PASS: Proposal rejection")

            assert restock_agent.run_cycle()[
                "proposals_created"
            ] == 0

            print("PASS: Rejection cooldown enforced")

            with patch.object(
                restocking,
                "INVENTORY_MODE",
                "PRODUCTION"
            ):

                assert restock_agent.run_cycle()[
                    "decision"
                ] == "DISABLED"

            print("PASS: Production automation disabled")

            assert scalar(
                "PRAGMA integrity_check"
            ) == "ok"

            print("PASS: Database integrity")

    print("\nALL 16 RESTOCKING LIFECYCLE TESTS PASSED")


if __name__ == "__main__":
    run_tests()