
import streamlit as st
import pandas as pd
import os
import time
import hashlib

from dotenv import load_dotenv

from src.google_sheets import get_client, list_spreadsheets_tabs
from src.automation import run_langchain_agent

load_dotenv()

st.set_page_config(
    page_title="Merrito Lead Status Agent",
    page_icon="📊",
    layout="wide"
)

st.title("Merrito Lead Status Automation")

st.caption(
    "Update only the lead_status column across all tabs "
    "of a Google Spreadsheet."
)


# Initialize session state
defaults = {
    "result": None,
    "processed_file_hash": None,
    "processing_time": None,
    "tabs": []
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# Sidebar
with st.sidebar:

    st.subheader("Google Sheets connection")

    st.write("Uses a Google Cloud service account.")

    sheet_id = st.text_input(
        "Google Spreadsheet ID",
        value=os.getenv("GOOGLE_SHEET_ID", "")
    )

    st.caption("Paste the ID from the Google Sheets URL.")

    if st.button(
        "Test Google Sheets connection",
        use_container_width=True
    ):

        try:

            client = get_client()

            tabs = list_spreadsheets_tabs(client, sheet_id)

            st.session_state.tabs = tabs

            st.success(
                f"Connected. Found {len(tabs)} worksheet tab(s)."
            )

        except Exception as e:

            st.error(f"Connection failed: {e}")

    if st.session_state.tabs:

        st.write("Available worksheet tabs:")

        for tab in st.session_state.tabs:
            st.write(f"• {tab}")


st.markdown("""
**How it works**

1. Upload the Merrito Excel/CSV export.
2. The app matches each uploaded lead against every worksheet tab.
3. It updates **only** `lead_status` for safe, verified matches.
4. It reports not-found and ambiguous records without changing them.
""")


# File upload
uploaded = st.file_uploader(
    "Upload Merrito Excel or CSV",
    type=["xlsx", "xls", "csv"]
)

current_file_hash = None

if uploaded:

    file_bytes = uploaded.getvalue()

    current_file_hash = hashlib.sha256(file_bytes).hexdigest()

    # Clear previous results for a new file.
    if st.session_state.processed_file_hash != current_file_hash:

        st.session_state.result = None
        st.session_state.processing_time = None

    # Read file
    try:

        if uploaded.name.lower().endswith(".csv"):

            preview = pd.read_csv(
                uploaded,
                dtype=str
            ).fillna("")

        else:

            preview = pd.read_excel(
                uploaded,
                dtype=str
            ).fillna("")

        total_rows = len(preview)

        st.write("**Upload Preview**")

        # Dynamic height based on actual rows.
        preview_height = 38 + (total_rows * 35)

        # Maximum height for larger files.
        preview_height = min(preview_height, 450)

        st.dataframe(
            preview,
            use_container_width=True,
            height=preview_height,
            hide_index=True
        )

        st.caption(
            f"Total uploaded rows: {total_rows:,}"
        )

        uploaded.seek(0)

    except Exception as e:

        st.error(f"Could not read the uploaded file: {e}")

        preview = None
        total_rows = 0

    # Process button
    if st.button(
        "Process leads and update Google Sheet",
        type="primary",
        disabled=not bool(sheet_id) or preview is None,
        use_container_width=True
    ):

        start_time = time.perf_counter()

        progress_bar = st.progress(
            0,
            text="Preparing to process..."
        )

        status_text = st.empty()
        timer_text = st.empty()

        try:

            client = get_client()

            status_text.info(
                "Connecting to Google Sheets..."
            )

            uploaded.seek(0)

            status_text.info(
                f"Starting processing of {total_rows:,} rows..."
            )

            # Live progress callback.
            def update_progress(processed, total):

                percentage = (
                    int((processed / total) * 100)
                    if total > 0
                    else 100
                )

                progress_bar.progress(
                    percentage,
                    text=(
                        f"Processing: {processed:,} / "
                        f"{total:,} rows ({percentage}%)"
                    )
                )

                elapsed = time.perf_counter() - start_time

                status_text.info(
                    f"Rows processed: {processed:,} / {total:,}"
                )

                timer_text.caption(
                    f"Elapsed time: {elapsed:.1f} seconds"
                )

            # Run existing LangChain workflow.
            result = run_langchain_agent(
                uploaded,
                uploaded.name,
                client,
                sheet_id,
                progress_callback=update_progress
            )

            elapsed_time = time.perf_counter() - start_time

            # Save results.
            st.session_state.result = result

            st.session_state.processed_file_hash = current_file_hash

            st.session_state.processing_time = elapsed_time

            progress_bar.progress(
                100,
                text=f"Completed: {total_rows:,} / {total_rows:,} rows"
            )

            status_text.success(
                "Processing completed successfully!"
            )

            timer_text.success(
                f"Total processing time: {elapsed_time:.2f} seconds"
            )

        except Exception as e:

            elapsed_time = time.perf_counter() - start_time

            status_text.error(
                f"Processing failed: {e}"
            )

            timer_text.caption(
                f"Time before failure: {elapsed_time:.2f} seconds"
            )


# Display saved results
if (
    st.session_state.result is not None
    and st.session_state.processed_file_hash == current_file_hash
):

    result = st.session_state.result

    summary = result["summary"]

    st.divider()

    st.subheader("Processing Summary")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Rows",
        f'{summary["processed"]:,}'
    )

    c2.metric(
        "Updated",
        f'{summary["updated"]:,}'
    )

    c3.metric(
        "Not Found",
        f'{summary["not_found"]:,}'
    )

    c4.metric(
        "Needs Review",
        f'{summary["ambiguous"]:,}'
    )

    st.progress(100)

    st.caption(
        f'Rows processed: {summary["processed"]:,} / '
        f'{summary["processed"]:,}'
    )

    if st.session_state.processing_time is not None:

        st.info(
            f"Total processing time: "
            f"{st.session_state.processing_time:.2f} seconds"
        )

    st.info(
        "Only the lead_status cells of verified matches were changed. "
        "No rows or other columns were edited."
    )

    # Reports
    report_sections = [
        ("updated_records", "Updated records"),
        ("not_found_records", "Students not found"),
        ("ambiguous_records", "Needs manual review"),
        ("errors", "Errors")
    ]

    for key, label in report_sections:

        data = result.get(key, [])

        with st.expander(
            f"{label} ({len(data):,})",
            expanded=False
        ):

            if data:

                report_df = pd.DataFrame(data)

                st.dataframe(
                    report_df,
                    use_container_width=True,
                    height=min(
                        350,
                        38 + len(report_df) * 35
                    ),
                    hide_index=True
                )

                csv_data = report_df.to_csv(
                    index=False
                ).encode("utf-8-sig")

                st.download_button(
                    label=f"Download {label} CSV",
                    data=csv_data,
                    file_name=f"{key}.csv",
                    mime="text/csv",
                    key=f"download_{key}_{current_file_hash[:12]}"
                )

            else:

                st.write("None.")

    st.divider()

    if st.button("Clear Results"):

        st.session_state.result = None
        st.session_state.processed_file_hash = None
        st.session_state.processing_time = None

        st.rerun()


st.divider()

st.caption(
    "Safety rule: if identity cannot be verified confidently, "
    "the app does not update that lead."
)
