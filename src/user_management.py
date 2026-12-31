
import re
import streamlit as st

from supabase import create_client

from src.auth import hash_password, verify_password


def get_supabase_client():
    """Connect to Supabase using server-side Streamlit Secrets."""

    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["service_role_key"]

    except Exception as e:
        raise RuntimeError(
            "Supabase configuration is missing from Streamlit Secrets."
        ) from e

    if not url or not key:
        raise RuntimeError("Supabase URL or service role key is missing.")

    return create_client(url, key)


def normalize_user_id(user_id):
    return str(user_id).strip().lower()


def validate_user_id(user_id):
    user_id = normalize_user_id(user_id)

    if not re.fullmatch(r"[a-z0-9_.-]{3,40}", user_id):
        raise ValueError(
            "User ID must be 3-40 characters and contain only "
            "letters, numbers, dots, underscores or hyphens."
        )

    return user_id


def validate_password(password):
    if len(password) < 10:
        raise ValueError("Password must contain at least 10 characters.")

    if not any(c.isalpha() for c in password):
        raise ValueError("Password must contain at least one letter.")

    if not any(c.isdigit() for c in password):
        raise ValueError("Password must contain at least one number.")


def get_user(user_id):
    db = get_supabase_client()

    response = (
        db.table("app_users")
        .select("*")
        .eq("user_id", normalize_user_id(user_id))
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def ensure_initial_admin():

    from pathlib import Path
    import tomllib

    secrets_path = (
        Path(__file__).resolve().parent.parent
        / ".streamlit"
        / "secrets.toml"
    )

    print("Secrets file path:", secrets_path)
    print("File exists:", secrets_path.exists())

    with open(secrets_path, "rb") as file:
        config = tomllib.load(file)

    print("Available sections:", list(config.keys()))

    initial_id = validate_user_id(
        config["initial_admin"]["user_id"]
    )

    initial_password = config["initial_admin"]["password"]

    validate_password(initial_password)

    existing_user = get_user(initial_id)

    if existing_user:
        return

    db = get_supabase_client()

    db.table("app_users").insert({
        "user_id": initial_id,
        "password_hash": hash_password(initial_password),
        "role": "admin",
        "is_active": True
    }).execute()

def authenticate_user(user_id, password):
    user_id = normalize_user_id(user_id)

    user = get_user(user_id)

    if not user:
        return None

    if not user.get("is_active"):
        return None

    if not verify_password(password, user["password_hash"]):
        return None

    return {
        "user_id": user["user_id"],
        "role": user["role"]
    }


def create_user(user_id, password, role="user"):
    user_id = validate_user_id(user_id)
    validate_password(password)

    if role not in ("admin", "user"):
        raise ValueError("Invalid role.")

    if get_user(user_id):
        raise ValueError("This User ID already exists.")

    db = get_supabase_client()

    db.table("app_users").insert({
        "user_id": user_id,
        "password_hash": hash_password(password),
        "role": role,
        "is_active": True
    }).execute()


def list_users():
    db = get_supabase_client()

    response = (
        db.table("app_users")
        .select("user_id, role, is_active, created_at")
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def update_user_status(user_id, is_active, current_admin_id):
    user_id = normalize_user_id(user_id)
    current_admin_id = normalize_user_id(current_admin_id)

    target = get_user(user_id)

    if not target:
        raise ValueError("User not found.")

    if user_id == current_admin_id and not is_active:
        raise ValueError("You cannot deactivate your own account.")

    if target["role"] == "admin" and not is_active:
        admins = [
            u for u in list_users()
            if u["role"] == "admin" and u["is_active"]
        ]

        if len(admins) <= 1:
            raise ValueError("At least one active admin is required.")

    db = get_supabase_client()

    db.table("app_users").update({
        "is_active": is_active
    }).eq("user_id", user_id).execute()


def reset_user_password(user_id, new_password):
    user_id = normalize_user_id(user_id)
    validate_password(new_password)

    if not get_user(user_id):
        raise ValueError("User not found.")

    db = get_supabase_client()

    db.table("app_users").update({
        "password_hash": hash_password(new_password)
    }).eq("user_id", user_id).execute()


def delete_user(user_id, current_admin_id):
    user_id = normalize_user_id(user_id)
    current_admin_id = normalize_user_id(current_admin_id)

    target = get_user(user_id)

    if not target:
        raise ValueError("User not found.")

    if user_id == current_admin_id:
        raise ValueError("You cannot delete your own account.")

    if target["role"] == "admin":
        admins = [
            u for u in list_users()
            if u["role"] == "admin" and u["is_active"]
        ]

        if len(admins) <= 1:
            raise ValueError("At least one active admin is required.")

    db = get_supabase_client()

    db.table("app_users").delete().eq(
        "user_id", user_id
    ).execute()
