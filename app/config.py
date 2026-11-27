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