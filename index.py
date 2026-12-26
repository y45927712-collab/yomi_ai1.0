import time
import uuid
import streamlit as st
from google import genai
from streamlit_cookies_manager import EncryptedCookieManager
from google.genai import types
from database import (
    sign_in,
    restore_session,
    create_conversation,
    save_message,
    get_conversations,
    get_messages,
    update_conversation_title,
    delete_conversation
)
# =========================================================
# 1. إعداد الصفحة
# =========================================================

st.set_page_config(
    page_title="Yomi AI",
    page_icon="💬",
    layout="centered"
)

# ==========================================
# استعادة الجلسة وتسجيل الدخول
# ==========================================

# ==========================================
# إدارة الجلسة الدائمة
# ==========================================

cookies = EncryptedCookieManager(
    prefix="yomi-ai/",
    password=st.secrets["COOKIES_PASSWORD"]
)

if not cookies.ready():
    st.stop()
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
@st.cache_resource
def get_app_instance_id():
    return str(uuid.uuid4())

app_instance_id = get_app_instance_id()
# محاولة استعادة الجلسة
if not st.session_state.authenticated:
    access_token = cookies.get("access_token")
    refresh_token = cookies.get("refresh_token")

    if access_token and refresh_token:
        success, response = restore_session(
            access_token,
            refresh_token
        )

        if success:
            st.session_state.authenticated = True
        else:
            st.session_state.access_token = None
            st.session_state.refresh_token = None

# شاشة تسجيل الدخول
if not st.session_state.authenticated:
    st.title("Yomi AI Login")

    email = st.text_input("Email")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        success, response = sign_in(email, password)

        if success:
            st.session_state.authenticated = True

            st.session_state.access_token = response.session.access_token
            st.session_state.refresh_token = response.session.refresh_token

            cookies["access_token"] = response.session.access_token
            cookies["refresh_token"] = response.session.refresh_token
            cookies.save()

            st.success("Login successful!")
            st.rerun()
        else:
            st.error("Login failed. Check your credentials.")

    st.stop()


# ==========================================
# استعادة المحادثة النشطة
# ==========================================

if "active_conversation_id" not in st.session_state:

    saved_runtime_id = cookies.get("app_instance_id")
    saved_conversation_id = cookies.get("active_conversation_id")

    if saved_runtime_id == app_instance_id and saved_conversation_id:
        st.session_state.active_conversation_id = saved_conversation_id
    else:
        st.session_state.active_conversation_id = None

        # حذف المحادثة السابقة من الجلسة الحالية
        cookies["active_conversation_id"] = ""

    cookies["app_instance_id"] = app_instance_id
    cookies.save()


# ==========================================
# تحميل رسائل المحادثة
# ==========================================

if st.session_state.active_conversation_id is not None:

    if st.session_state.get("loaded_conversation_id") != st.session_state.active_conversation_id:

        success, messages = get_messages(
            st.session_state.active_conversation_id
        )

        if success:
            st.session_state.messages = [
                {
                    "role": msg["role"],
                    "content": msg["content"]
                }
                for msg in messages
            ]

            st.session_state.loaded_conversation_id = (
                st.session_state.active_conversation_id
            )

        else:
            st.error(f"تعذر تحميل الرسائل: {messages}")
            st.stop()

# =========================================================
# 2. التصميم
# =========================================================

st.markdown("""
<style>
.stApp {
    background-color: #0f020f;
}

h1 {
    color: #d633d6 !important;
    text-align: center;
}

.stChatMessage {
    border-radius: 15px;
}
/* Automatic text direction */
.stChatMessage p,
.stChatMessage li,
.stChatMessage h1,
.stChatMessage h2,
.stChatMessage h3,
.stChatMessage blockquote {
    direction: auto;
    unicode-bidi: plaintext;
    text-align: start;
    overflow-wrap: anywhere;
}

/* Arabic-friendly lists */
.stChatMessage ul,
.stChatMessage ol {
    direction: auto;
    text-align: start;
    padding-inline-start: 1.5rem;
}

/* Preserve code direction */
.stChatMessage pre,
.stChatMessage code {
    direction: ltr !important;
    text-align: left !important;
    unicode-bidi: isolate;
    overflow-x: auto;
}

/* Tables */
.stChatMessage table {
    direction: auto;
    unicode-bidi: plaintext;
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# 3. الاتصال بـ Gemini
# =========================================================
# =========================================================
# نظام إعادة المحاولة عند أخطاء Gemini المؤقتة
# =========================================================

def generate_with_retry(**kwargs):

    delays = [2, 4, 8]

    for attempt in range(4):
        try:
            return client.models.generate_content(**kwargs)

        except Exception as e:
            error_message = str(e)

            is_temporary = (
                "503" in error_message
                or "UNAVAILABLE" in error_message
                or "429" in error_message
                or "RESOURCE_EXHAUSTED" in error_message
            )

            if not is_temporary or attempt == 3:
                raise

            time.sleep(delays[attempt])
try:
    GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
    client = genai.Client(api_key=GEMINI_API_KEY)

except Exception as e:
    st.error(
        "❌ تعذر الاتصال بإعدادات Gemini.\n\n"
        f"التفاصيل: {e}"
    )
    st.stop()


# =========================================================
# 4. معلومات Yomi
# =========================================================
# =========================================================
# سجل المحادثات
# =========================================================

success, conversations = get_conversations()



if success:
    with st.sidebar:
        st.subheader("💬 المحادثات")
        if st.button("➕ محادثة جديدة", use_container_width=True):

            st.session_state.active_conversation_id = None
            st.session_state.loaded_conversation_id = None

            st.session_state.messages = [
                {
                    "role": "assistant",
                    "content": (
                        "Hi user! I am Yomi, your smart AI "
                        "powered by Google. Ask me any programming "
                        "or school question! 😊"
                    )
                }
            ]

            cookies["active_conversation_id"] = ""
            cookies.save()

            st.rerun()
        for conv in conversations:
            with st.expander(conv["title"]):

                if st.button(
                    "فتح المحادثة",
                    key=f"open_{conv['id']}"
                ):
                    st.session_state.active_conversation_id = conv["id"]
                    cookies["active_conversation_id"] = str(conv["id"])
                    cookies.save()
                    st.rerun()

                new_title = st.text_input(
                    "اسم المحادثة",
                    value=conv["title"],
                    key=f"title_{conv['id']}"
                )

                if st.button(
                    "💾 حفظ الاسم",
                    key=f"rename_{conv['id']}"
                ):
                    if new_title.strip():
                        success, result = update_conversation_title(
                            conv["id"],
                            new_title.strip()
                        )

                        if success:
                            st.rerun()
                        else:
                            st.error(f"تعذرت إعادة التسمية: {result}")
                    else:
                        st.warning("اسم المحادثة لا يمكن أن يكون فارغاً.")

                if st.button(
                    "🗑️ حذف المحادثة",
                    key=f"delete_{conv['id']}"
                ):
                    success, result = delete_conversation(conv["id"])

                    if success:
                        if st.session_state.active_conversation_id == conv["id"]:
                            st.session_state.active_conversation_id = None
                            st.session_state.messages = []
                            st.session_state.loaded_conversation_id = None

                            cookies["active_conversation_id"] = ""
                            cookies.save()

                        st.rerun()
                    else:
                        st.error(f"تعذر حذف المحادثة: {result}")
else:
    st.sidebar.error(f"تعذر تحميل المحادثات: {conversations}")

st.title("YOMI AI v1.0")

st.markdown(
    "<p style='text-align:center; color:#bbb;'>"
    "Powered by Google - Mapped to Yousif!"
    "</p>",
    unsafe_allow_html=True
)


# =========================================================
# 5. YOMI BRAIN LAB
# =========================================================

with st.sidebar:
    st.markdown("## 🧪 Yomi Brain Lab")

    self_review = st.toggle(
        "تشغيل المراجعة الذاتية",
        value=False
    )

    st.caption(
        "يراجع يومي إجابته قبل عرضها. "
        "يستهلك طلب Gemini إضافيًا."
    )


# =========================================================
# 6. ذاكرة المحادثة
# =========================================================

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Hi user! I am Yomi, your smart AI "
                "powered by Google. Ask me any programming "
                "or school question! 😊"
            )
        }
    ]


# =========================================================
# 7. عرض المحادثة السابقة
# =========================================================

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])



# =========================================================
# 8. استقبال رسالة المستخدم
# =========================================================

if prompt := st.chat_input(
    "اكتب رسالتك إلى Yomi...",
    accept_file="multiple",
    file_type=[
    "png", "jpg", "jpeg", "webp", "txt",
    "py", "js", "ts", "cs",
    "cpp", "h", "c",
    "html", "css", "json", "xml",
    "gd"
    ],
    max_upload_size=200,
    key="yomi_chat"
):

    user_input = prompt.text
    current_files = prompt.files

    # لا ننشئ محادثة إلا عند وجود رسالة أو ملف
    if user_input.strip() or current_files:

        # إنشاء محادثة عند أول رسالة فقط
        if st.session_state.active_conversation_id is None:

            title = (
                user_input.strip().replace("\n", " ")[:40]
                if user_input.strip()
                else "ملف جديد"
            )

            success, result = create_conversation(title)

            if success:
                st.session_state.active_conversation_id = result
                st.session_state.loaded_conversation_id = result

                cookies["active_conversation_id"] = str(result)
                cookies.save()
                

            else:
                st.error(f"تعذر إنشاء المحادثة: {result}")
                st.stop()

        # عرض رسالة المستخدم
        with st.chat_message("user"):
            if user_input:
                st.write(user_input)

            if current_files:
                for file in current_files:
                    st.caption(f"📎 {file.name}")

        # إضافة الرسالة إلى ذاكرة المحادثة
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        # تحديث عنوان المحادثة
        if user_input.strip():
            title = user_input.strip().replace("\n", " ")[:40]

            update_conversation_title(
                st.session_state.active_conversation_id,
                title
            )

        # حفظ رسالة المستخدم
        success, result = save_message(
            st.session_state.active_conversation_id,
            "user",
            user_input
        )

        if not success:
            st.error(f"تعذر حفظ رسالة المستخدم: {result}")

        answer = ""
    with st.chat_message("assistant"):

        with st.spinner("Yomi is thinking... 🧠"):

            try:
                # -----------------------------------------
                # تعليمات Yomi
                # -----------------------------------------

                system_instruction = """
You are Yomi, a smart and friendly AI assistant created
by a developer named Yousif.

Your job is to help with:
- Programming
- Python
- C#
- HTML
- CSS
- JavaScript
- Godot
- Unity
- Game development
- School questions
- General questions
- Anything else the user asks

Always be helpful, respectful and friendly.

When talking to Yousif, you can acknowledge that he is
the developer who created Yomi, but do not repeat this
in every single response.

Answer in the same language the user uses whenever possible.

For programming problems:
- Explain clearly.
- Give working code when needed.
- Do not unnecessarily change unrelated code.
- If the user asks for a complete function or script,
  provide the complete requested code.

If the user asks about the developer, who created you,
or wants to know more about Yousif, direct them to this link:
https://y45927712-collab.github.io/About-developer/

Do not claim to have abilities or information that you
do not actually have.
"""

                # -----------------------------------------
                # تجهيز المحادثة
                # -----------------------------------------

                conversation = []

                for index, message in enumerate(st.session_state.messages):
                    if message["role"] == "assistant" and message["content"].startswith("Hi user! I am Yomi"):
                        continue

                    role = "user" if message["role"] == "user" else "model"
                    parts = [types.Part(text=message["content"])]

                    # إرفاق الملفات برسالة المستخدم الحالية فقط
                    if message["role"] == "user" and index == len(st.session_state.messages) - 1:
                        if current_files:
                            for file in current_files:
                                file_bytes = file.getvalue()

                                if file.type.startswith("image/"):
                                    parts.append(
                                        types.Part(
                                            inline_data=types.Blob(
                                                mime_type=file.type,
                                                data=file_bytes
                                            )
                                        )
                                    )

                                elif (
                                    file.type.startswith("text/")
                                    or file.name.lower().endswith((
                                        ".py", ".js", ".ts", ".cs",
                                        ".cpp", ".h", ".c",
                                        ".html", ".css", ".json",
                                        ".xml", ".gd"
                                    ))
                                ):
                                    text_content = file_bytes.decode(
                                        "utf-8",
                                        errors="replace"
                                    )

                                    parts.append(
                                        types.Part(
                                            text=f"\n\n--- محتوى الملف: {file.name} ---\n{text_content}"
                                        )
                                    )

                    conversation.append(
                        types.Content(role=role, parts=parts)
                    )

                # -----------------------------------------
                # توليد الإجابة الأولى
                # -----------------------------------------

                response = generate_with_retry(
                    model="gemini-3.6-flash",
                    contents=conversation,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.7,
                        max_output_tokens=2048
                    )
                )

                answer = (
                    response.text
                    or "لم أتمكن من إنشاء إجابة."
                )

                # -----------------------------------------
                # Yomi Brain Lab: المراجعة الذاتية
                # -----------------------------------------

                if self_review and answer.strip():

                    try:
                        review_conversation = conversation + [
                            types.Content(
                                role="model",
                                parts=[
                                    types.Part(text=answer)
                                ]
                            ),
                            types.Content(
                                role="user",
                                parts=[
                                    types.Part(
                                        text="""
راجع الإجابة السابقة مراجعة دقيقة.

1. تحقق من أنها تجيب عن سؤال المستخدم.
2. اكتشف الأخطاء والتناقضات المحتملة.
3. صحح المعلومات أو الكود إذا لزم.
4. حافظ على لغة المستخدم.
5. لا تضف ادعاءات غير مؤكدة.
6. لا تدّعِ أنك شغّلت الكود أو اختبرته فعليًا.
7. أخرج الإجابة النهائية المحسّنة فقط.

إذا كانت الإجابة الأولى صحيحة ومناسبة،
فحافظ عليها دون تغييرات غير ضرورية.
"""
                                    )
                                ]
                            )
                        ]

                        review_response = (
                            generate_with_retry(
                                model="gemini-3.6-flash",
                                contents=review_conversation,
                                config=types.GenerateContentConfig(
                                    system_instruction=system_instruction,
                                    temperature=0.2,
                                    max_output_tokens=2048
                                )
                            )
                        )

                        if (
                            review_response.text
                            and review_response.text.strip()
                        ):
                            answer = review_response.text.strip()

                    except Exception as e:
                        st.warning("تعذرت المراجعة الذاتية هذه المرة؛ سأعرض الإجابة الأولى.")
                        st.code(f"{type(e).__name__}: {e}")

            except Exception as e:
                answer = (
                    "❌ حدث خطأ أثناء الاتصال بـ Gemini.\n\n"
                    f"تفاصيل الخطأ:\n`{str(e)}`"
                )

            # ---------------------------------------------
            # عرض الإجابة
            # ---------------------------------------------

            st.write(answer)


    # =====================================================
    # 9. حفظ رد Yomi
    # =====================================================

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer
    })

    success, result = save_message(
        st.session_state.active_conversation_id,
        "assistant",
        answer
    )

    if not success:
        st.error(f"تعذر حفظ رد Yomi: {result}")

    # تحديث القائمة الجانبية بعد اكتمال المحادثة
    st.rerun()
