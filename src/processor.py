
import re
import pandas as pd
from io import BytesIO

# Merrito upload columns
UPLOAD_NAME = "Registered Name"
UPLOAD_EMAIL = "Registered Email"
UPLOAD_PHONE = "Registered Mobile"
UPLOAD_STATUS = "Lead Stage"

# Google Sheet column names
SHEET_NAME_ALIASES = ["Full name", "full_name", "Name", "Registered Name"]
SHEET_EMAIL_ALIASES = ["Email", "email", "Registered Email"]
SHEET_PHONE_ALIASES = ["phone_number", "Phone Number", "Mobile", "Registered Mobile"]
SHEET_STATUS_ALIASES = ["lead_status", "Lead Status", "Lead_Status"]


def norm_text(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip()).casefold()


def norm_email(value):
    return norm_text(value)


def norm_phone(value):
    # Keep digits only and compare last 10 digits.
    digits = re.sub(r"\D", "", str(value or ""))
    return digits[-10:] if len(digits) >= 10 else digits


def canonical_header(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def find_col(headers, aliases):
    mapping = {canonical_header(h): h for h in headers}

    for alias in aliases:
        key = canonical_header(alias)
        if key in mapping:
            return mapping[key]

    return None


def read_upload(file_bytes, filename):
    name = filename.lower()

    if name.endswith(".csv"):
        df = pd.read_csv(BytesIO(file_bytes), dtype=str).fillna("")
    else:
        df = pd.read_excel(BytesIO(file_bytes), dtype=str).fillna("")

    df.columns = [str(c).strip() for c in df.columns]

    required = [
        UPLOAD_NAME,
        UPLOAD_EMAIL,
        UPLOAD_PHONE,
        UPLOAD_STATUS
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(
            "Missing required upload column(s): "
            + ", ".join(missing)
            + ". Column names must match the Merrito export headers."
        )

    return df


def get_worksheet_records(spreadsheet):
    records = []

    for ws in spreadsheet.worksheets():

        values = ws.get_all_values()

        if not values:
            continue

        headers = [str(x).strip() for x in values[0]]

        name_col = find_col(headers, SHEET_NAME_ALIASES)
        email_col = find_col(headers, SHEET_EMAIL_ALIASES)
        phone_col = find_col(headers, SHEET_PHONE_ALIASES)
        status_col = find_col(headers, SHEET_STATUS_ALIASES)

        # Ignore tabs without all required fields.
        if not all([name_col, email_col, phone_col, status_col]):
            continue

        idx = {h: i for i, h in enumerate(headers)}

        for row_num, row in enumerate(values[1:], start=2):

            def cell(col):
                i = idx[col]
                return row[i] if i < len(row) else ""

            records.append({
                "worksheet": ws,
                "worksheet_name": ws.title,
                "row_number": row_num,
                "name": cell(name_col),
                "email": cell(email_col),
                "phone": cell(phone_col),
                "status_col_index": idx[status_col] + 1,
                "current_status": cell(status_col),
            })

    return records


def identity_match(upload_row, record):

    up_name = norm_text(upload_row[UPLOAD_NAME])
    sh_name = norm_text(record["name"])

    if not up_name or not sh_name or up_name != sh_name:
        return False, "Name does not match"

    up_email = norm_email(upload_row[UPLOAD_EMAIL])
    sh_email = norm_email(record["email"])

    up_phone = norm_phone(upload_row[UPLOAD_PHONE])
    sh_phone = norm_phone(record["phone"])

    email_match = bool(
        up_email and sh_email and up_email == sh_email
    )

    phone_match = bool(
        up_phone and sh_phone and up_phone == sh_phone
    )

    # Name must match and at least one identifier must match.
    if email_match or phone_match:

        reason = (
            "Name + email and phone"
            if email_match and phone_match
            else "Name + email"
            if email_match
            else "Name + phone"
        )

        return True, reason

    return False, "Email/phone did not match"


def process_upload(
    file_bytes,
    filename,
    client,
    spreadsheet_id,
    progress_callback=None
):

    df = read_upload(file_bytes, filename)

    spreadsheet = client.open_by_key(spreadsheet_id)
    records = get_worksheet_records(spreadsheet)

    updated = []
    not_found = []
    ambiguous = []
    errors = []

    total_rows = len(df)

    # Initial progress update.
    if progress_callback:
        progress_callback(0, total_rows)

    for processed, (_, row) in enumerate(df.iterrows(), start=1):

        item = {
            "registered_name": str(row[UPLOAD_NAME]).strip(),
            "registered_email": str(row[UPLOAD_EMAIL]).strip(),
            "registered_mobile": str(row[UPLOAD_PHONE]).strip(),
            "lead_stage": str(row[UPLOAD_STATUS]).strip(),
        }

        if not item["lead_stage"]:

            errors.append({
                **item,
                "reason": "Lead Stage is blank; skipped"
            })

            if progress_callback:
                progress_callback(processed, total_rows)

            continue

        candidates = []
        rejected_by_identity = []

        up_email = norm_email(item["registered_email"])
        up_phone = norm_phone(item["registered_mobile"])

        for rec in records:

            email_hit = bool(
                up_email and norm_email(rec["email"]) == up_email
            )

            phone_hit = bool(
                up_phone and norm_phone(rec["phone"]) == up_phone
            )

            if email_hit or phone_hit:

                ok, reason = identity_match(row, rec)

                if ok:
                    candidates.append((rec, reason))
                else:
                    rejected_by_identity.append((rec, reason))

        # Deduplicate the same worksheet-row candidate.
        unique = {
            (r["worksheet_name"], r["row_number"]): (r, why)
            for r, why in candidates
        }

        candidates = list(unique.values())

        if len(candidates) == 0:

            if rejected_by_identity:

                ambiguous.append({
                    **item,
                    "reason": (
                        "Email/phone matched a record but name "
                        "did not verify. No update made."
                    )
                })

            else:

                not_found.append({
                    **item,
                    "reason": (
                        "No matching record found in any "
                        "eligible worksheet tab."
                    )
                })

            if progress_callback:
                progress_callback(processed, total_rows)

            continue

        if len(candidates) > 1:

            ambiguous.append({
                **item,
                "reason": (
                    "Multiple verified matches found across "
                    "worksheet tabs. No update made."
                ),
                "matching_tabs": ", ".join(
                    sorted({
                        r["worksheet_name"]
                        for r, _ in candidates
                    })
                )
            })

            if progress_callback:
                progress_callback(processed, total_rows)

            continue

        rec, match_reason = candidates[0]

        try:

            # The ONLY Google Sheets write operation.
            rec["worksheet"].update_cell(
                rec["row_number"],
                rec["status_col_index"],
                item["lead_stage"]
            )

            updated.append({
                **item,
                "worksheet": rec["worksheet_name"],
                "row_number": rec["row_number"],
                "previous_status": rec["current_status"],
                "new_status": item["lead_stage"],
                "matched_by": match_reason,
            })

            rec["current_status"] = item["lead_stage"]

        except Exception as e:

            errors.append({
                **item,
                "reason": str(e),
                "worksheet": rec["worksheet_name"]
            })

        # Update progress after this row has been handled.
        if progress_callback:
            progress_callback(processed, total_rows)

    return {
        "summary": {
            "processed": len(df),
            "updated": len(updated),
            "not_found": len(not_found),
            "ambiguous": len(ambiguous),
            "errors": len(errors),
        },

        "updated_records": updated,
        "not_found_records": not_found,
        "ambiguous_records": ambiguous,
        "errors": errors,
    }
