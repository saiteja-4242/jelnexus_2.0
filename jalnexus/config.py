from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "jalnexus.db"
DEMO_CREDS_PATH = BASE_DIR / ".streamlit" / "demo_credentials.json"

APP_NAME = "JalNexus"
APP_TAGLINE = "Connecting Available Water Resources to the People Who Need Them Most."
TIME_FORMAT = "%d-%m-%Y %H:%M"
ISO_DATE_FORMAT = "%Y-%m-%d"

STATUS_OPTIONS = ["Pending", "In Progress", "Resolved", "Verified"]
OFFICER_STATUS_OPTIONS = ["Pending", "In Progress", "Resolved"]
URGENCY_OPTIONS = ["Normal", "High", "Critical"]
PROPOSAL_STATUS_OPTIONS = ["Pending Approval", "Approved", "Rejected"]

ISSUE_OPTIONS = [
    "Water Shortage",
    "No Water Supply",
    "Low Water Pressure",
    "Pipeline Leakage",
    "Water Quality Concern",
]

ROLE_LABELS = {
    "citizen": "Citizen",
    "authority": "Authority Officer",
    "admin": "Higher Authority",
}

DEFAULT_SOURCES = [
    {
        "Name": "Demo Reservoir A",
        "Location": "Kukatpally",
        "Available Litres": 80000,
        "Max Supply Litres": 50000,
        "Quality Verified": True,
        "Distance KM": 5.0,
    },
    {
        "Name": "Demo Tank B",
        "Location": "Miyapur",
        "Available Litres": 60000,
        "Max Supply Litres": 40000,
        "Quality Verified": True,
        "Distance KM": 8.0,
    },
    {
        "Name": "Demo Source C",
        "Location": "Gachibowli",
        "Available Litres": 50000,
        "Max Supply Litres": 30000,
        "Quality Verified": False,
        "Distance KM": 3.0,
    },
]

DEMO_NOTICE_SHORT = (
    "Prototype mode using local SQLite storage and clearly labelled demo water-source data. "
    "Not connected to live municipal APIs, GPS, SMS gateways, or laboratory sensors."
)
