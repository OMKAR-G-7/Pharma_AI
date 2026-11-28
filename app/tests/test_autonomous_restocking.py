import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing, ExitStack
from unittest.mock import patch

import app.database.migrate_inventory_intelligence as migration
import app.database.migrate_inventory_automation as automation
import app.agents.inventory_forecasting_agent as forecasting
import app.agents.restocking_agent as restocking
import app.agents.autonomous_restocking_agent as autonomous
import app.services.restocking_service as execution


SYSTEM_ID = "SYSTEM_INVENTORY_AGENT"


def expect_error(function, exception_type):

    try:
        function()

    except exception_type:
        return

    raise AssertionError(
        f"Expected {exception_type.__name__}"
    )


def run_tests():

    with TemporaryDirectory() as directory:

        db_path = Path(directory) / "test.db"

        def connect():

            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")

            return conn

        def scalar(query, params=()):

            with closing(connect()) as conn:

                return conn.execute(
                    query, params
                ).fetchone()[0]

        def execute(query, params=()):

            with closing(connect()) as conn:

                with conn:

                    conn.execute(query, params)

        with closing(connect()) as conn:

            conn.executescript("""
                CREATE TABLE customers (
                    customer_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    phone TEXT NOT NULL,
                    address TEXT,
                    password_hash TEXT,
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
                    reason TEXT NOT NULL,

                    FOREIGN KEY (admin_id)
                        REFERENCES customers(customer_id),

                    FOREIGN KEY (product_id)
                        REFERENCES medicines(product_id)
                );

                INSERT INTO customers VALUES
                    (
                        'ADMIN_TEST',
                        'Test Admin',
                        'admin@test.invalid',
                        '1111111111',
                        NULL,
                        'test_hash',
                        'ADMIN'
                    ),
                    (
                        'CUSTOMER_TEST',
                        'Test Customer',
                        'customer@test.invalid',
                        '2222222222',
                        NULL,
                        'test_hash',
                        'CUSTOMER'
                    );

                INSERT INTO medicines VALUES
                    (1, 'DEMO Automatic Product', 1),
                    (2, 'DEMO Medium Confidence', 1),
                    (3, 'DEMO Real Inventory', 1),
                    (4, 'Non Demo Product', 1),
                    (5, 'DEMO Low Confidence', 1),
                    (6, 'DEMO Limit Test Product', 1);

                INSERT INTO inventory (
                    product_id,
                    stock_quantity,
                    inventory_source
                )
                VALUES
                    (1, 5, 'SIMULATED'),
                    (2, 5, 'SIMULATED'),
                    (3, 5, 'REAL'),
                    (4, 5, 'SIMULATED'),
                    (5, 5, 'SIMULATED'),
                    (6, 5, 'SIMULATED');
            """)

        with ExitStack() as stack:

            for module in (
                migration,
                automation,
                forecasting,
                restocking,
                autonomous,
                execution
            ):

                stack.enter_context(
                    patch.object(
                        module,
                        "get_connection",
                        connect
                    )
                )

            for module in (
                restocking,
                autonomous,
                execution
            ):

                stack.enter_context(
                    patch.object(
                        module,
                        "INVENTORY_MODE",
                        "DEMO"
                    )
                )

            for module in (
                autonomous,
                execution
            ):

                stack.enter_context(
                    patch.object(
                        module,
                        "INVENTORY_WORKER_ENABLED",
                        True
                    )
                )

                stack.enter_context(
                    patch.object(
                        module,
                        "AUTO_RESTOCK_ENABLED",
                        True
                    )
                )

            stack.enter_context(
                patch.object(
                    forecasting,
                    "get_inventory_demand",
                    return_value={
                        1: [2] * 60,
                        2: [2] * 30,
                        3: [2] * 60,
                        4: [2] * 60,
                        5: [2] * 3,
                        6: [2] * 60
                    }
                )
            )

            migration.migrate()
            automation.migrate()
            automation.migrate()

            assert scalar("""
                SELECT COUNT(*)
                FROM customers
                WHERE customer_id = ?
                  AND role = 'SYSTEM'
                  AND password_hash IS NULL
            """, (SYSTEM_ID,)) == 1

            print("PASS: Idempotent system-agent migration")

            forecast_agent = (
                forecasting.inventory_forecasting_agent
            )

            proposal_agent = restocking.restocking_agent

            auto_agent = (
                autonomous.autonomous_restocking_agent
            )

            forecast_agent.run_cycle()
            proposal_agent.run_cycle()

            proposal_id = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE product_id = 1
                  AND status = 'PENDING'
            """)

            expect_error(
                lambda: execution.apply_restock_proposal(
                    proposal_id,
                    SYSTEM_ID
                ),
                PermissionError
            )

            print("PASS: System agent cannot act as admin")

            expect_error(
                lambda: execution.apply_restock_proposal(
                    proposal_id,
                    "ADMIN_TEST",
                    automated=True
                ),
                PermissionError
            )

            print("PASS: Admin cannot impersonate system agent")

            with patch.object(
                execution,
                "AUTO_RESTOCK_ENABLED",
                False
            ):

                expect_error(
                    lambda: execution.apply_restock_proposal(
                        proposal_id,
                        SYSTEM_ID,
                        automated=True
                    ),
                    PermissionError
                )

            print("PASS: Disabled automation blocks execution")

            execute("""
                UPDATE customers
                SET password_hash = 'invalid'
                WHERE customer_id = ?
            """, (SYSTEM_ID,))

            expect_error(
                lambda: execution.apply_restock_proposal(
                    proposal_id,
                    SYSTEM_ID,
                    automated=True
                ),
                PermissionError
            )

            execute("""
                UPDATE customers
                SET password_hash = NULL
                WHERE customer_id = ?
            """, (SYSTEM_ID,))

            print("PASS: Invalid system identity rejected")

            # Temporarily limit automatic execution to one
            # replenishment in a rolling 24-hour period.

            with patch.object(
                execution,
                "MAX_AUTOMATIC_RESTOCKS_PER_DAY",
                1
            ):

                result = auto_agent.run_cycle()

                assert result["proposals_applied"] == 1
                assert result["units_replenished"] == 76

            print("PASS: Autonomous replenishment successful")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 1
            """) == 81

            print("PASS: Correct stock quantity")

            assert scalar("""
                SELECT COUNT(*)
                FROM inventory_adjustments
                WHERE admin_id = ?
                  AND reason LIKE '%AUTOMATIC%'
            """, (SYSTEM_ID,)) == 1

            print("PASS: System-agent audit recorded")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 2
            """) == 5

            print("PASS: Medium confidence requires admin")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 3
            """) == 5

            print("PASS: Real inventory protected")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 4
            """) == 5

            print("PASS: Non-demo product protected")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 5
            """) == 5

            print("PASS: Low confidence protected")

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 6
            """) == 5

            print("PASS: Daily restocking count limit")

            limit_proposal = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE product_id = 6
                  AND status = 'PENDING'
            """)

            with patch.object(
                execution,
                "MAX_AUTOMATIC_UNITS_PER_DAY",
                100
            ):

                expect_error(
                    lambda: execution.apply_restock_proposal(
                        limit_proposal,
                        SYSTEM_ID,
                        automated=True
                    ),
                    ValueError
                )

            assert scalar("""
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = 6
            """) == 5

            print("PASS: Daily unit limit enforced")

            result = execution.apply_restock_proposal(
                proposal_id,
                SYSTEM_ID,
                automated=True
            )

            assert result["decision"] == "ALREADY_APPLIED"

            print("PASS: Duplicate execution prevented")

            execute("""
                UPDATE inventory
                SET stock_quantity = 5
                WHERE product_id = 1
            """)

            forecast_agent.run_cycle()
            proposal_agent.run_cycle()

            new_proposal = scalar("""
                SELECT proposal_id
                FROM restock_proposals
                WHERE product_id = 1
                  AND status = 'PENDING'
            """)

            expect_error(
                lambda: execution.apply_restock_proposal(
                    new_proposal,
                    SYSTEM_ID,
                    automated=True
                ),
                ValueError
            )

            print("PASS: Product cooldown enforced")

            with patch.object(
                autonomous,
                "INVENTORY_MODE",
                "PRODUCTION"
            ):

                assert auto_agent.run_cycle()[
                    "decision"
                ] == "DISABLED"

            print("PASS: Production automation blocked")

            assert scalar(
                "PRAGMA integrity_check"
            ) == "ok"

            with closing(connect()) as conn:

                assert not conn.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()

            print("PASS: Database integrity preserved")

    print("\nALL 18 AUTONOMOUS RESTOCKING TESTS PASSED")


if __name__ == "__main__":
    run_tests()