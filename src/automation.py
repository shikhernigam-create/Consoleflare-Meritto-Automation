
from src.processor import process_upload


def run_langchain_agent(
    uploaded_file,
    filename,
    client,
    spreadsheet_id,
    progress_callback=None
):
    """
    Deterministic LangChain tool workflow.

    Python handles matching and Google Sheets updates.
    LangChain exposes the operation as a tool.
    """

    file_bytes = uploaded_file.getvalue()

    try:
        from langchain_core.tools import tool

    except ImportError:
        # Fallback if LangChain is unavailable.
        return process_upload(
            file_bytes,
            filename,
            client,
            spreadsheet_id,
            progress_callback=progress_callback
        )

    result_holder = {}

    @tool
    def update_verified_merrito_leads() -> str:
        """Search worksheet tabs and update lead_status for verified matches."""

        result = process_upload(
            file_bytes,
            filename,
            client,
            spreadsheet_id,
            progress_callback=progress_callback
        )

        result_holder["result"] = result

        return str(result["summary"])

    update_verified_merrito_leads.invoke({})

    return result_holder["result"]
