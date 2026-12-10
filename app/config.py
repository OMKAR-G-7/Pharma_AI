import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]

# Load environment variables from project root
load_dotenv(BASE_DIR / ".env")

# Inventory operating mode
INVENTORY_MODE = os.getenv(
    "INVENTORY_MODE",
    "PRODUCTION"
).strip().upper()

# Validate configuration
if INVENTORY_MODE not in ("DEMO", "PRODUCTION"):
    raise ValueError(
        "INVENTORY_MODE must be DEMO or PRODUCTION."
    )


# Order management configuration

ORDER_MANAGEMENT_MODE = os.getenv(
    "ORDER_MANAGEMENT_MODE",
    "MANUAL"
).strip().upper()

ORDER_STAGE_INTERVAL = int(
    os.getenv("ORDER_STAGE_INTERVAL", "30")
)

if ORDER_MANAGEMENT_MODE not in (
    "MANUAL",
    "AUTOMATIC_DEMO"
):
    raise ValueError("Invalid ORDER_MANAGEMENT_MODE.")

if ORDER_STAGE_INTERVAL < 10:
    raise ValueError(
        "ORDER_STAGE_INTERVAL must be at least 10 seconds."
    )

if (
    ORDER_MANAGEMENT_MODE == "AUTOMATIC_DEMO"
    and INVENTORY_MODE != "DEMO"
):
    raise ValueError(
        "Automatic simulated delivery requires DEMO mode."
    )


# Inventory intelligence automation

INVENTORY_WORKER_ENABLED = (
    os.getenv(
        "INVENTORY_WORKER_ENABLED",
        "false"
    ).strip().lower() == "true"
)

AUTO_RESTOCK_ENABLED = (
    os.getenv(
        "AUTO_RESTOCK_ENABLED",
        "false"
    ).strip().lower() == "true"
)

INVENTORY_WORKER_INTERVAL = int(
    os.getenv("INVENTORY_WORKER_INTERVAL", "300")
)

if INVENTORY_WORKER_INTERVAL < 60:
    raise ValueError(
        "Inventory worker interval must be at least 60 seconds."
    )

if (
    INVENTORY_WORKER_ENABLED or AUTO_RESTOCK_ENABLED
) and INVENTORY_MODE != "DEMO":

    raise ValueError(
        "Inventory automation requires DEMO mode."
    )

if AUTO_RESTOCK_ENABLED and not INVENTORY_WORKER_ENABLED:

    raise ValueError(
        "Automatic restocking requires the inventory worker."
    )