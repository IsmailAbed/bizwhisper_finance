import sys, os

# 🚀 Force Streamlit to recognize the project root as a package
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
PARENT_DIR = os.path.abspath(os.path.join(PROJECT_ROOT, ".."))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

print("🧭 Added to sys.path:", PARENT_DIR)


import traceback
import streamlit as st

# 🧭 Ensure parent (project root) is in sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

print("🧭 Added to sys.path:", PROJECT_ROOT)

# ---- Imports from core ----
from bizwhisper_finance.core.utils import robust_read_csv
from bizwhisper_finance.core.schema_detector import detect_schema
from bizwhisper_finance.core.planner import plan_with_llm
from bizwhisper_finance.core.executor import execute_plan

# ---- Streamlit UI setup ----
st.set_page_config(page_title="💎 BizWhisper Finance", page_icon="📊", layout="wide")
st.title("💎 BizWhisper Finance — Modular AI Analyst")

# ---- Load API key ----
OPENAI_API_KEY = ""

# 1️⃣ Read from Streamlit secrets if available
if "OPENAI_API_KEY" in st.secrets:
    OPENAI_API_KEY = st.secrets["OPENAI_API_KEY"]
else:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# 2️⃣ Define USE_LLM flag based on whether key exists
USE_LLM = bool(OPENAI_API_KEY)

# 3️⃣ Display diagnostic info
st.write("🔍 USE_LLM:", USE_LLM, "API key loaded:", bool(OPENAI_API_KEY))

# 4️⃣ Fallback warning
if not OPENAI_API_KEY:
    st.warning("⚠️ No OpenAI API key detected — AI planner will use heuristic mode.")


# ---- Sidebar: CSV Upload ----
st.sidebar.header("📂 Upload CSV")
uploaded = st.sidebar.file_uploader("Upload your financial CSV", type=["csv"])
st.sidebar.caption("Tip: Works best with exports from Excel, BI, or accounting tools.")

if "df" not in st.session_state:
    st.session_state.df = None
if "schema" not in st.session_state:
    st.session_state.schema = None
if "history" not in st.session_state:
    st.session_state.history = []

# ---- Load & Analyze Data ----
if uploaded:
    df = robust_read_csv(uploaded)
    df = df.drop(columns=[c for c in df.columns if c.lower().startswith("unnamed")], errors="ignore")
    st.session_state.df = df
    st.session_state.schema = detect_schema(df)
    st.success("✅ Data Loaded")

    with st.expander("🧭 Schema Detected"):
        st.json(st.session_state.schema)

    with st.expander("👀 Preview Data (first 100 rows)"):
        st.dataframe(df.head(100), use_container_width=True)

# ---- Chat Interaction ----
if st.session_state.df is not None:
    st.subheader("💬 Ask questions about your data")
    q = st.chat_input("e.g., 'Top 10 firms by Total Revenue in 2023'")

    if q:
        try:
            plan = plan_with_llm(q, st.session_state.schema)
            result = execute_plan(st.session_state.df, plan, st.session_state.schema)

            st.session_state.history.append({"q": q, "plan": plan, "result": result})

        except Exception as e:
            tb = traceback.format_exc(limit=2)
            st.session_state.history.append({
                "q": q,
                "plan": {"error": str(e)},
                "result": {"text": f"Error:\n{tb}", "chart": None}
            })

# ---- Render Chat ----
for item in st.session_state.history:
    with st.chat_message("user"):
        st.markdown(item["q"])
    with st.chat_message("assistant"):
        with st.expander("🧩 Plan (debug)"):
            st.json(item["plan"])
        st.markdown(item["result"]["text"])
        if item["result"]["chart"] is not None:
         st.plotly_chart(
         item["result"]["chart"],
         use_container_width=True,
         key=f"chart_{hash(item['q'])}"
    )

# ---- Utilities ----
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("🧹 Clear Chat"):
        st.session_state.history = []
        st.rerun()
with col2:
    if st.button("🧼 Reset Data"):
        st.session_state.df = None
        st.session_state.schema = None
        st.session_state.history = []
        st.rerun()
with col3:
    if st.session_state.history:
        txt = []
        for h in st.session_state.history:
            txt.append(f"Q: {h['q']}\nPlan: {h['plan']}\n\n{h['result']['text']}\n")
        st.download_button(
            "💾 Download insights",
            data="\n---\n".join(txt),
            file_name="bizwhisper_finance_insights.txt",
            mime="text/plain",
        )
