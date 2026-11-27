import pandas as pd
from pathlib import Path


# ==========================================
# FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"

PRODUCT_FILE = DATA_DIR / "products-export.xlsx"

HISTORY_FILE = DATA_DIR / "Consumer_Order_History.xlsx"


# ==========================================
# LOAD PRODUCT DATA
# ==========================================

def load_products():

    if not PRODUCT_FILE.exists():
        raise FileNotFoundError(PRODUCT_FILE)

    df = pd.read_excel(
        PRODUCT_FILE,
        sheet_name="Products"
    )

    df.columns = df.columns.str.strip().str.lower()

    df = df.fillna("")

    return df


# ==========================================
# LOAD CUSTOMER HISTORY
# ==========================================

def load_customer_history():

    df = pd.read_excel(
        HISTORY_FILE,
        sheet_name="Sheet1",
        header=4
    )

    # Normalize column names
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "", regex=False)
    )

    # Convert dates
    df["purchasedate"] = pd.to_datetime(
        df["purchasedate"],
        errors="coerce"
    )

    # Remove invalid records
    df = df.dropna(subset=["patientid"])

    df["patientid"] = df["patientid"].astype(str)

    return df


# ==========================================
# GET ALL MEDICINES
# ==========================================

def get_all_medicines():

    df = load_products()

    return df.to_dict(orient="records")


# ==========================================
# SEARCH MEDICINE
# ==========================================

def search_medicine(query):

    df = load_products()

    result = df[
        df["product name"].str.contains(
            query,
            case=False,
            na=False,
            regex=False
        )
    ]

    return result.to_dict(orient="records")


# ==========================================
# GET CUSTOMER HISTORY
# ==========================================

def get_customer_history(patient_id):

    df = load_customer_history()

    result = df[
        df["patientid"] == str(patient_id)
    ]

    return result.to_dict(orient="records")


# ==========================================
# GET ALL CUSTOMERS
# ==========================================

def get_all_customers():

    df = load_customer_history()

    return df["patientid"].unique().tolist()