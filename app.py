import os
import json
from datetime import datetime
import streamlit as st

from utils.file_parser import extract_text_from_files
from utils.text_processing import preprocess_text
from utils.scoring import calculate_scores
from collections import Counter

SESSIONS_DIR = "sessions"

# -------------------------
# Helper functions
# -------------------------
def ensure_dirs():
    """
    Ensure the sessions directory exists.
    """
    os.makedirs(SESSIONS_DIR, exist_ok=True)

def create_session_dir():
    """
    Create a new session folder with timestamp name and return its path.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_name = f"session_{timestamp}"
    session_path = os.path.join(SESSIONS_DIR, session_name)
    os.makedirs(session_path, exist_ok=True)
    return session_name, session_path

def save_json(data, path):
    """
    Save a Python object as a UTF-8 JSON file.
    """
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_json(path):
    """
    Load JSON file and return Python object.
    """
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def list_sessions():
    """
    Return a sorted list of existing sessions (most recent first).
    """
    if not os.path.exists(SESSIONS_DIR):
        return []
    items = [d for d in os.listdir(SESSIONS_DIR) if os.path.isdir(os.path.join(SESSIONS_DIR, d))]
    items.sort(reverse=True)
    return items

# -------------------------
# Streamlit UI starts here
# -------------------------
st.set_page_config(page_title="سامانه غربالگری استارتاپ", layout="wide")
ensure_dirs()

# Inject RTL and right-align CSS (improved)
st.markdown(
    """
    <style>
    /* Entire app container right-to-left */
    .main .block-container {
        direction: rtl !important;
        text-align: right !important;
        font-family: "Vazirmatn", "Tahoma", "IRANSans", sans-serif;
    }

    /* Headings alignment */
    h1, h2, h3, h4, h5, h6 {
        text-align: right !important;
    }

    /* Paragraphs and labels */
    p, label, div[data-testid="stMarkdownContainer"] {
        text-align: right !important;
        direction: rtl !important;
    }

    /* Buttons alignment */
    button, .stButton > button {
        float: right !important;
        direction: rtl !important;
    }

    /* Input, text boxes, sliders, select boxes */
    .stTextInput > div > div > input,
    .stNumberInput input,
    .stSlider label,
    .stSelectbox label,
    .stSelectbox div[data-baseweb="select"] {
        direction: rtl !important;
        text-align: right !important;
    }

    /* Expander titles and contents */
    details, summary {
        direction: rtl !important;
        text-align: right !important;
    }

    /* Metric cards alignment */
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
        text-align: right !important;
        direction: rtl !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# Persian UI titles and explanations
st.title("سامانهٔ هوش‌مصنوعی غربالگری استارتاپ")
st.write(
    "فایل‌های استارتاپ را آپلود کن، معیارهای غربالگری را به‌صورت پویا تعریف کن، تحلیل را اجرا کن و نتیجه را ذخیره کن."
)

# Initialize dynamic criteria in session_state
if "criteria" not in st.session_state:
    # default criteria with default percentage values (0-100)
    st.session_state.criteria = {
        "قدرت تیم": 40,
        "نوآوری محصول": 30,
        "اندازه بازار": 20,
        "نیاز مالی (هرچه کمتر بهتر)": 10
    }

if "to_remove" not in st.session_state:
    st.session_state.to_remove = None

# Two columns: left for upload & criteria, right for session list & results
col1, col2 = st.columns([1, 1])

with col1:
    st.header("بررسی‌های ذخیره‌شده")
    sessions = list_sessions()
    selected_session = st.selectbox("انتخاب بررسی قبلی برای مشاهده:", ["(بررسی جدید)"] + sessions)
    if selected_session != "(بررسی جدید)":
        session_path = os.path.join(SESSIONS_DIR, selected_session)
        st.subheader(f"خلاصهٔ {selected_session}")

        # --------- startups_data.json summary: show only uploaded file / startup names ----------
        startups_path = os.path.join(session_path, "startups_data.json")
        st.markdown("**فایل‌های آپلود شده / استارتاپ‌ها:**")
        if os.path.exists(startups_path):
            try:
                startups_data = load_json(startups_path)
                # startups_data is expected to be dict {startup_name: extracted_text}
                names = list(startups_data.keys())
                if names:
                    for n in names:
                        st.write(f"- {n}")
                else:
                    st.write("- (هیچ استارتاپی در این بررسی ثبت نشده است)")
            except Exception as e:
                st.write(f"- خطا در خواندن startups_data.json: {e}")
        else:
            st.write("- فایل startups_data.json در این بررسی موجود نیست")

        st.markdown("---")

        # --------- criteria.json summary: show only criterion name and raw percentage ----------
        criteria_path = os.path.join(session_path, "criteria.json")
        st.markdown("**معیارها (درصد خام ۰-۱۰۰):**")
        if os.path.exists(criteria_path):
            try:
                criteria_data = load_json(criteria_path)
                # criteria_data expected to be dict {criterion_name: raw_percentage}
                if isinstance(criteria_data, dict) and criteria_data:
                    for k, v in criteria_data.items():
                        st.write(f"- {k}: {v}")
                else:
                    st.write("- فایل criteria.json خالی یا فرمت نامعتبر است")
            except Exception as e:
                st.write(f"- خطا در خواندن criteria.json: {e}")
        else:
            st.write("- فایل criteria.json در این بررسی موجود نیست")

        st.markdown("---")

        # --------- rankings.json summary: show only score + strengths/weaknesses ----------
        rankings_path = os.path.join(session_path, "rankings.json")
        st.markdown("**نتایج رنکینگ (امتیاز، نقاط قوت و نقاط ضعف):**")
        if os.path.exists(rankings_path):
            try:
                rankings_data = load_json(rankings_path)
                # rankings_data expected to be dict {startup_name: {"score":..., "strengths":[], "weaknesses":[]}}
                if isinstance(rankings_data, dict) and rankings_data:
                    for s_name, details in rankings_data.items():
                        score = details.get("score", None)
                        strengths = details.get("strengths", [])
                        weaknesses = details.get("weaknesses", [])
                        st.write(f"**{s_name}**")
                        st.write(f"- امتیاز: {score}")
                        if strengths:
                            st.write("- نقاط قوت:")
                            for it in strengths:
                                st.write(f"  - {it}")
                        if weaknesses:
                            st.write("- نقاط ضعف:")
                            for it in weaknesses:
                                st.write(f"  - {it}")
                        st.markdown("---")
                else:
                    st.write("- فایل rankings.json خالی یا فرمت نامعتبر است")
            except Exception as e:
                st.write(f"- خطا در خواندن rankings.json: {e}")
        else:
            st.write("- فایل rankings.json در این بررسی موجود نیست")

        st.markdown("---")

with col2:
    st.header("۱) آپلود فایل‌های استارتاپ")
    uploaded_files = st.file_uploader(
        "چند فایل PDF را آپلود کنید (هر فایل مربوط به یک استارتاپ یا pitch).",
        type=["pdf"],
        accept_multiple_files=True
    )

    st.markdown("---")
    st.header("۲) تعریف و تنظیم معیارهای غربالگری")
    st.write("معیارهای دلخواه را اضافه کنید و برای هر کدام وزن درصدی (۰–۱۰۰) تعیین کنید. سپس تحلیل را اجرا کنید.")

    # Add new criterion (Persian labels)
    with st.expander("افزودن معیار جدید"):
        new_name = st.text_input("نام معیار", value="", placeholder="مثلاً: 'تعداد کاربران فعال ماهانه'")
        new_default = st.number_input("درصد پیش‌فرض (۰-۱۰۰)", min_value=0, max_value=100, value=50, step=1)
        if st.button("افزودن معیار"):
            name = new_name.strip()
            if not name:
                st.error("لطفاً نام معیار را وارد کنید.")
            elif name in st.session_state.criteria:
                st.error("معیاری با این نام از قبل وجود دارد.")
            else:
                st.session_state.criteria[name] = int(new_default)
                st.success(f"معیار '{name}' افزوده شد.")

    # Remove existing criterion
    with st.expander("حذف معیار"):
        if st.session_state.criteria:
            remove_choice = st.selectbox("معیار جهت حذف", options=list(st.session_state.criteria.keys()))
            if st.button("حذف معیار انتخاب‌شده"):
                removed = st.session_state.criteria.pop(remove_choice, None)
                st.success(f"معیار '{remove_choice}' حذف شد.")
        else:
            st.write("معیاری برای حذف وجود ندارد.")

    st.markdown("### معیارهای فعلی")
    st.write("برای هر معیار درصد (۰–۱۰۰) را تنظیم کنید. این درصدها قبل از محاسبه نرمال‌سازی خواهند شد.")
    # Display sliders for each criterion
    for crit_name in list(st.session_state.criteria.keys()):
        # Use unique key for each slider so Streamlit keeps state
        key = f"slider__{crit_name}"
        current_val = st.session_state.criteria.get(crit_name, 0)
        val = st.slider(label=crit_name, min_value=0, max_value=100, value=int(current_val), key=key)
        st.session_state.criteria[crit_name] = int(val)

    st.markdown("---")
    st.header("۳) اجرای تحلیل")
    run_button = st.button("اجرای غربالگری و ذخیرهٔ بررسی")

# Perform processing when user clicks run
if run_button:
    if not uploaded_files:
        st.error("لطفاً حداقل یک فایل PDF آپلود کنید تا تحلیل انجام شود.")
    else:
        # Create session
        session_name, session_path = create_session_dir()
        # Save uploaded files to the session folder
        saved_files = []
        for uploaded in uploaded_files:
            save_path = os.path.join(session_path, uploaded.name)
            with open(save_path, "wb") as f:
                f.write(uploaded.getbuffer())
            saved_files.append(save_path)

        # Extract text from uploaded files (no intermediate messages shown)
        extracted_data = extract_text_from_files(saved_files)
        save_json(extracted_data, os.path.join(session_path, "startups_data.json"))

        # Preprocess extracted text
        processed_data = {}
        for name, raw_text in extracted_data.items():
            processed_data[name] = preprocess_text(raw_text)

        # Prepare criteria: convert 0-100 sliders to normalized weights summing to 1
        raw_percentages = {k: float(v) for k, v in st.session_state.criteria.items()}
        total_pct = sum(raw_percentages.values())
        if total_pct <= 0:
            n = max(1, len(raw_percentages))
            normalized = {k: 1.0 / n for k in raw_percentages.keys()}
        else:
            normalized = {k: (v / total_pct) for k, v in raw_percentages.items()}

        # Run scoring (this currently uses utils.scoring which simulates/model-agnostic logic)
        rankings = calculate_scores(processed_data, normalized)

        # -------------------------
        # NEW: Aggregate overall score and explainable summary for the whole batch
        # -------------------------
        all_scores = []
        all_strengths = []
        all_weaknesses = []
        for s_name, detail in rankings.items():
            sc = detail.get("score")
            if isinstance(sc, (int, float)):
                all_scores.append(float(sc))
            stg = detail.get("strengths", [])
            wks = detail.get("weaknesses", [])
            all_strengths.extend(stg)
            all_weaknesses.extend(wks)

        aggregate = {}
        if all_scores:
            overall_score = round(sum(all_scores) / len(all_scores), 2)
            aggregate["score"] = overall_score
        else:
            aggregate["score"] = None

        # pick top 3 most common strengths/weaknesses
        agg_str_counter = Counter(all_strengths)
        agg_wk_counter = Counter(all_weaknesses)
        aggregate["strengths"] = [item for item, _ in agg_str_counter.most_common(3)]
        aggregate["weaknesses"] = [item for item, _ in agg_wk_counter.most_common(3)]

        # Save criteria (raw percentages) and rankings
        # include aggregate inside the saved rankings JSON under key "__aggregate__"
        rankings_to_save = {"__aggregate__": aggregate}
        rankings_to_save.update(rankings)

        save_json(raw_percentages, os.path.join(session_path, "criteria.json"))
        save_json(rankings_to_save, os.path.join(session_path, "rankings.json"))

        # Display aggregate result first (Persian labels, RTL)
        st.header("نتیجهٔ کلی مجموعه فایل‌ها")
        st.metric(label="نرخ تطابق کل (٪)", value=aggregate.get("score", 0))
        if aggregate.get("strengths"):
            st.write("**نقاط قوت کلی:**")
            for s in aggregate.get("strengths", []):
                st.write(f"- {s}")
        if aggregate.get("weaknesses"):
            st.write("**نقاط ضعف کلی:**")
            for w in aggregate.get("weaknesses", []):
                st.write(f"- {w}")
        st.markdown("---")


        # Save criteria (raw percentages) and rankings
        save_json(raw_percentages, os.path.join(session_path, "criteria.json"))
        save_json(rankings, os.path.join(session_path, "rankings.json"))

        # Display results (Persian labels, RTL)
        st.header("نتایج غربالگری")
        for startup, result in rankings.items():
            st.subheader(startup)
            # Persian label for matching score
            st.metric(label="نرخ تطابق (٪)", value=result.get("score", 0))
            strengths = result.get("strengths", [])
            weaknesses = result.get("weaknesses", [])
            if strengths:
                st.write("**نقاط قوت:**")
                for s in strengths:
                    st.write(f"- {s}")
            if weaknesses:
                st.write("**نقاط ضعف:**")
                for w in weaknesses:
                    st.write(f"- {w}")
            st.markdown("---")

# End of UI
