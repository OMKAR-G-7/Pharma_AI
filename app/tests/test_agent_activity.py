import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app.database.migrate_agent_activity as migration
import app.services.agent_activity_service as activity

from app.services.agent_monitor import monitor_agent

from app.services.explainability_service import (
    explain_decision
)


def run_tests():

    with TemporaryDirectory() as directory:

        path = Path(directory) / "activity.db"

        def connect():

            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row

            return conn

        with patch.object(
            migration,
            "get_connection",
            connect
        ), patch.object(
            activity,
            "get_connection",
            connect
        ):

            migration.migrate()
            migration.migrate()

            print("PASS: Idempotent activity migration")

            assert activity.record_activity(
                agent_name="InventoryForecastingAgent",
                action="FORECAST_INVENTORY",
                status="SUCCESS",
                decision="COMPLETED",
                duration_ms=15,
                metadata={
                    "products_analyzed": 153
                }
            )

            print("PASS: Activity recorded")

            result = activity.get_agent_activity()

            assert result["total"] == 1

            print("PASS: Activity retrieved")

            assert (
                result["activities"][0]["metadata"]
                ["products_analyzed"] == 153
            )

            print("PASS: Metadata preserved")

            assert activity.record_activity(
                agent_name="SupervisorAgent",
                action="PROCESS_MESSAGE",
                status="SUCCESS",
                decision="COMPLETED",
                metadata={
                    "password": "secret",
                    "email": "private@example.invalid",
                    "message": "private conversation",
                    "payment_secret": "secret",
                    "success_count": 1
                }
            )

            result = activity.get_agent_activity(
                agent_name="SupervisorAgent"
            )

            assert result["activities"][0]["metadata"] == {
                "success_count": 1
            }

            print("PASS: Sensitive metadata excluded")

            assert activity.record_activity(
                agent_name="SupervisorAgent",
                action="PROCESS_MESSAGE",
                status="SUCCESS",
                decision="private user information"
            )

            result = activity.get_agent_activity(
                agent_name="SupervisorAgent"
            )

            assert (
                result["activities"][0]["decision"]
                == "UNKNOWN"
            )

            print("PASS: Arbitrary decision text excluded")

            assert not activity.record_activity(
                agent_name="INVALID",
                action="RUN_CYCLE",
                status="SUCCESS",
                decision="COMPLETED"
            )

            print("PASS: Invalid agent rejected")

            assert not activity.record_activity(
                agent_name="SupervisorAgent",
                action="PROCESS_MESSAGE",
                status="INVALID",
                decision="COMPLETED"
            )

            print("PASS: Invalid status rejected")

            assert activity.get_agent_activity(
                agent_name="InventoryForecastingAgent"
            )["total"] == 1

            print("PASS: Agent filtering")

            assert activity.get_agent_activity(
                status="SUCCESS"
            )["total"] == 3

            print("PASS: Status filtering")

            assert len(
                activity.get_agent_activity(
                    limit=1
                )["activities"]
            ) == 1

            print("PASS: Pagination")

            statistics = activity.get_agent_statistics()

            assert (
                statistics["summary"]["total_executions"]
                == 3
            )

            assert (
                statistics["summary"]["active_agents"]
                == 2
            )

            print("PASS: Agent statistics")

            assert "inventory" in explain_decision(
                "RESTOCK_REQUIRED"
            ).lower()

            print("PASS: Known decision explanation")

            assert explain_decision("INVALID") == (
                "No verified decision explanation is available."
            )

            print("PASS: Unknown decision handled")

            @monitor_agent("RestockingAgent")
            def successful_agent():

                return {
                    "decision": "COMPLETED",
                    "proposals_created": 2
                }

            assert successful_agent() == {
                "decision": "COMPLETED",
                "proposals_created": 2
            }

            print("PASS: Agent result preserved")

            @monitor_agent("RestockingAgent")
            def failed_agent():

                raise RuntimeError("Private error details")

            try:

                failed_agent()

            except RuntimeError:

                pass

            else:

                raise AssertionError(
                    "Agent exception was suppressed."
                )

            result = activity.get_agent_activity(
                status="FAILED"
            )

            assert result["total"] == 1

            assert "Private error details" not in str(
                result
            )

            print("PASS: Failure recorded safely")

            with patch.object(
                activity,
                "get_connection",
                side_effect=RuntimeError(
                    "Database unavailable"
                )
            ):

                result = successful_agent()

                assert result["decision"] == "COMPLETED"

            print("PASS: Logging failure does not block agent")

            execution_id = (
                "12345678-1234-4234-8234-123456789abc"
            )

            arguments = {
                "agent_name": "ReminderAgent",
                "action": "RUN_CYCLE",
                "status": "SUCCESS",
                "decision": "COMPLETED",
                "execution_id": execution_id
            }

            assert activity.record_activity(**arguments)

            assert not activity.record_activity(**arguments)

            print("PASS: Duplicate activity prevented")

    print("\nALL 18 AGENT ACTIVITY TESTS PASSED")


if __name__ == "__main__":
    run_tests()