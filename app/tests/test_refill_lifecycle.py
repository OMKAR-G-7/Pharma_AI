import sqlite3

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.services import refill_persistence_service as persistence
from app.services import refill_reminder_service as reminders

from app.agents import reminder_agent as reminder_module

from app.database.migrate_advanced_intelligence import (
    migrate
)


def run_tests():

    with TemporaryDirectory() as directory:

        database_path = Path(directory) / "refill_test.db"

        def connect():

            conn = sqlite3.connect(database_path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")

            return conn

        conn = connect()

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

            INSERT INTO customers VALUES
                ('TEST_CUSTOMER_A', 'CUSTOMER'),
                ('TEST_CUSTOMER_B', 'CUSTOMER');

            INSERT INTO medicines VALUES
                (1, 'Fictional Test Product', 1);
        """)

        conn.commit()
        conn.close()

        today = date.today()

        prediction = {
            "product_id": 1,
            "product_name": "Fictional Test Product",
            "last_purchase_date": (
                today - timedelta(days=30)
            ).isoformat(),
            "predicted_refill_date": today.isoformat(),
            "average_interval_days": 30.0,
            "observation_count": 6,
            "confidence_level": "HIGH",
            "prediction_method": "MEDIAN_PURCHASE_INTERVAL"
        }

        analysis = {
            "decision": "PREDICTIONS_AVAILABLE",
            "products_analyzed": 1,
            "prediction_count": 1,
            "predictions": [prediction]
        }

        customer = "TEST_CUSTOMER_A"
        other_customer = "TEST_CUSTOMER_B"

        with (

            patch(
                "app.services.agent_monitor.record_activity",
                return_value=True
            ),

            patch(
                "app.database.migrate_advanced_intelligence.get_connection",
                connect
            ),
            patch.object(
                persistence,
                "get_connection",
                connect
            ),
            patch.object(
                reminders,
                "get_connection",
                connect
            ),
            patch.object(
                reminder_module,
                "get_connection",
                connect
            ),
            patch.object(
                persistence.refill_agent,
                "analyze_customer",
                return_value=analysis
            )
        ):

            migrate()

            # TEST 1

            preferences = reminders.get_reminder_preferences(
                customer
            )

            assert preferences["reminders_enabled"] is False

            print("PASS: Reminders disabled by default")

            # TEST 2

            result = persistence.refresh_customer_predictions(
                customer
            )

            assert result[
                "predictions_inserted_or_reactivated"
            ] == 1

            assert len(
                persistence.get_saved_predictions(customer)
            ) == 1

            print("PASS: Successful prediction persistence")

            # TEST 3

            persistence.refresh_customer_predictions(customer)

            assert len(
                persistence.get_saved_predictions(customer)
            ) == 1

            print("PASS: Duplicate prediction prevented")

            # TEST 4

            reminders.schedule_customer_reminders(customer)
            reminders.activate_due_reminders()

            assert reminders.get_customer_reminders(customer) == []

            print("PASS: No reminders without consent")

            # TEST 5

            reminders.update_reminder_preferences(
                customer,
                True,
                3
            )

            result = reminder_module.reminder_agent.run_cycle()

            assert result["errors"] == 0
            assert result["customers_analyzed"] == 1

            available = reminders.get_customer_reminders(
                customer
            )

            assert len(available) == 1

            reminder_id = available[0]["reminder_id"]

            print("PASS: Proactive reminder agent cycle")

            # TEST 6

            reminder_module.reminder_agent.run_cycle()

            assert len(
                reminders.get_customer_reminders(customer)
            ) == 1

            print("PASS: Duplicate reminder prevented")

            # TEST 7

            assert persistence.get_saved_predictions(
                other_customer
            ) == []

            assert reminders.get_customer_reminders(
                other_customer
            ) == []

            assert not reminders.dismiss_reminder(
                other_customer,
                reminder_id
            )

            print("PASS: Customer isolation")

            # TEST 8

            reminders.update_reminder_preferences(
                customer,
                False
            )

            assert reminders.get_customer_reminders(
                customer
            ) == []

            print("PASS: Opt-out removes available reminders")

            # TEST 9

            reminders.update_reminder_preferences(
                customer,
                True
            )

            reminders.schedule_customer_reminders(customer)
            reminders.activate_due_reminders()

            assert len(
                reminders.get_customer_reminders(customer)
            ) == 1

            print("PASS: Reminder restored after opt-in")

            # TEST 10

            assert reminders.dismiss_reminder(
                customer,
                reminder_id
            )

            reminders.schedule_customer_reminders(customer)
            reminders.activate_due_reminders()

            assert reminders.get_customer_reminders(
                customer
            ) == []

            print("PASS: Dismissed reminder stays dismissed")

            # TEST 11

            analysis["predictions"] = []
            analysis["prediction_count"] = 0
            analysis["decision"] = "INSUFFICIENT_DATA"

            result = persistence.refresh_customer_predictions(
                customer
            )

            assert result["predictions_superseded"] == 1

            assert persistence.get_saved_predictions(
                customer
            ) == []

            print("PASS: Invalidated prediction superseded")

            # TEST 12

            analysis["predictions"] = [prediction]
            analysis["prediction_count"] = 1
            analysis["decision"] = "PREDICTIONS_AVAILABLE"

            result = persistence.refresh_customer_predictions(
                customer
            )

            assert result[
                "predictions_inserted_or_reactivated"
            ] == 1

            assert len(
                persistence.get_saved_predictions(customer)
            ) == 1

            print("PASS: Superseded prediction reactivated")

            # TEST 13

            conn = connect()

            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

            assert conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall() == []

            conn.close()

            print("PASS: Database integrity")

        print("\nALL 13 REFILL LIFECYCLE TESTS PASSED")


if __name__ == "__main__":
    run_tests()