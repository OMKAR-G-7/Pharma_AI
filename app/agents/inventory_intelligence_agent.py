from threading import Lock

from app.agents.inventory_forecasting_agent import (
    inventory_forecasting_agent
)

from app.agents.restocking_agent import (
    restocking_agent
)
from app.services.agent_monitor import monitor_agent

class InventoryIntelligenceAgent:

    def __init__(self):

        self._lock = Lock()

    @monitor_agent(
        "InventoryIntelligenceAgent",
        "RUN_CYCLE"
    )
    def run_cycle(self):

        with self._lock:

            forecast_result = (
                inventory_forecasting_agent.run_cycle()
            )

            forecast_result.pop("forecasts", None)

            restock_result = restocking_agent.run_cycle()

            return {
                "agent": "InventoryIntelligenceAgent",
                "decision": "COMPLETED",
                "forecasting": forecast_result,
                "restocking": restock_result
            }


inventory_intelligence_agent = (
    InventoryIntelligenceAgent()
)