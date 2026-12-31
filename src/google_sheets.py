
import os
import json
import streamlit as st
import gspread

from google.oauth2.service_account import Credentials


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def get_client():
    """Connect using Streamlit Secrets or a local service account file."""

    credentials = None

    # Streamlit Cloud / local Streamlit Secrets
    try:
        if "gcp_service_account" in st.secrets:
            service_account_info = dict(
                st.secrets["gcp_service_account"]
            )

            credentials = Credentials.from_service_account_info(
                service_account_info,
                scopes=SCOPES
            )

        elif "google_service_account_json" in st.secrets:
            service_account_info = json.loads(
                st.secrets["google_service_account_json"]
            )

            credentials = Credentials.from_service_account_info(
                service_account_info,
                scopes=SCOPES
            )

    except Exception as e:
        raise RuntimeError(
            "Could not load Google service account credentials from Secrets."
        ) from e

    # Local development fallback
    if credentials is None:
        creds_path = os.getenv(
            "GOOGLE_SERVICE_ACCOUNT_FILE",
            "service_account.json"
        )

        if not os.path.exists(creds_path):
            raise FileNotFoundError(
                "Google service account credentials were not found. "
                "Configure Streamlit Secrets or add service_account.json "
                "for local development."
            )

        credentials = Credentials.from_service_account_file(
            creds_path,
            scopes=SCOPES
        )

    return gspread.authorize(credentials)


def list_spreadsheets_tabs(client, spreadsheet_id):
    spreadsheet = client.open_by_key(spreadsheet_id)

    return [
        worksheet.title
        for worksheet in spreadsheet.worksheets()
    ]
