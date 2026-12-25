
import streamlit as st
from supabase import create_client, Client


# ==========================================
# 1. إعداد الاتصال
# ==========================================

@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]

    return create_client(url, key)


# ==========================================
# 2. إنشاء العميل
# ==========================================

supabase = get_supabase()

# ==========================================
# 3. اختبار الاتصال
# ==========================================

def test_connection():
    try:
        result = supabase.table("conversations").select("id").limit(1).execute()
        return True, "Supabase connected successfully!"

    except Exception as e:
        return False, str(e)


# ==========================================
# 4. تسجيل الدخول
# ==========================================

def sign_in(email, password):
    try:
        response = supabase.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        supabase.auth.set_session(
            response.session.access_token,
            response.session.refresh_token
        )

        return True, response

    except Exception as e:
        return False, str(e)

# ==========================================
# 5. إنشاء محادثة جديدة
# ==========================================

def create_conversation(title="محادثة جديدة"):
    try:
        user = supabase.auth.get_user().user

        result = supabase.table("conversations").insert({
            "user_id": user.id,
            "title": title
        }).execute()

        return True, result.data[0]["id"]

    except Exception as e:
        return False, str(e)

def save_message(conversation_id, role, content):
    try:
        result = supabase.table("messages").insert({
            "conversation_id": conversation_id,
            "role": role,
            "content": content
        }).execute()

        return True, result.data

    except Exception as e:
        return False, str(e)


def get_conversations():
    try:
        user = supabase.auth.get_user().user

        result = (
            supabase.table("conversations")
            .select("*")
            .eq("user_id", user.id)
            .order("updated_at", desc=True)
            .execute()
        )

        return True, result.data

    except Exception as e:
        return False, str(e)

def get_messages(conversation_id):
    try:
        result = (
            supabase.table("messages")
            .select("*")
            .eq("conversation_id", conversation_id)
            .order("created_at")
            .execute()
        )

        return True, result.data

    except Exception as e:
        return False, str(e)

def update_conversation_title(conversation_id, title):
    try:
        supabase.table("conversations").update({
            "title": title,
            "updated_at": "now()"
        }).eq("id", conversation_id).execute()

        return True, "Title updated"

    except Exception as e:
        return False, str(e)

def restore_session(access_token, refresh_token):
    try:
        response = supabase.auth.set_session(
            access_token,
            refresh_token
        )

        return True, response

    except Exception as e:
        return False, str(e)


def delete_conversation(conversation_id):
    try:
        # حذف رسائل المحادثة أولاً
        supabase.table("messages").delete().eq(
            "conversation_id", conversation_id
        ).execute()

        # حذف المحادثة
        supabase.table("conversations").delete().eq(
            "id", conversation_id
        ).execute()

        return True, "Conversation deleted successfully"

    except Exception as e:
        return False, str(e)
