import os
import json
import re
import streamlit as st
from typing import Dict, Any, List


try:
    from langchain_openai import ChatOpenAI
    from langchain.schema import HumanMessage, SystemMessage
    st.write("✅ LangChain_OpenAI import OK")
except Exception as e:
    st.error(f"❌ LangChain_OpenAI import failed: {type(e).__name__} - {e}")
    ChatOpenAI = None
    HumanMessage = SystemMessage = None


# 💡 Strong LLM prompt for structured planning
PLANNER_SYSTEM = """You are a data analysis planner.
You receive a user query and a dataset schema (column names grouped by type).
Your goal is to return a valid JSON plan describing what to compute or plot.

ALWAYS follow this structure strictly:

{
  "intent": "aggregate|barchart|timeseries|scatter|describe|table",
  "target": "<numeric column to analyze>",
  "by": ["<column(s) to group by>"],
  "filters": [{"col":"<col>","op":"==|>|<|>=|<=|contains","value":"<value>"}],
  "date_col": "<date or year column, if any>",
  "agg": "sum|mean|median|max|min|count",
  "top_n": <integer limit, e.g. 10>,
  "x": "<x axis column>",
  "y": "<y axis column>"
}

Guidelines:
- If user asks for “top”, “largest”, “biggest”, etc., use intent="barchart" and include top_n.
- Prefer numeric fields like Total Revenue, Net Income, Ebit, etc. for target.
- Use categorical columns like firm, Ticker, or Sector for grouping (in "by").
- If query mentions a specific year (e.g. 2023), add a filter with {"col": "date" or "Year", "op": "contains", "value": "2023"}.
- When intent="barchart", always include "x" and "y".
- Return ONLY pure JSON — no explanations.
"""

def plan_with_llm(question: str, schema: Dict[str, List[str]]) -> Dict[str, Any]:
    """Create a JSON plan from the natural-language question with auto-repair if malformed."""
    
    # 🧭 Always check secrets/environment live at runtime
    OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    USE_LLM = bool(OPENAI_API_KEY and ChatOpenAI is not None)
    st.write(f"🔍 [plan_with_llm] USE_LLM: {USE_LLM}, API key loaded: {bool(OPENAI_API_KEY)}")

    ctx = {
        "date_cols": schema.get("date_cols", []),
        "num_cols": schema.get("num_cols", [])[:50],
        "cat_cols": schema.get("cat_cols", [])[:50],
    }

    message = f"User question: {question}\n\nSchema:\n{json.dumps(ctx, ensure_ascii=False)}\n\nPlan:"

    if USE_LLM:
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=OPENAI_API_KEY)
        try:
            resp = llm.invoke([
                SystemMessage(content=PLANNER_SYSTEM),
                HumanMessage(content=message)
            ])
        except TypeError:
            resp = llm([
                SystemMessage(content=PLANNER_SYSTEM),
                HumanMessage(content=message)
            ])
        text = resp.content.strip()
    else:
        text = json.dumps({
            "intent": "aggregate",
            "target": schema["num_cols"][0] if schema["num_cols"] else "",
            "by": ["firm"] if "firm" in schema["cat_cols"] else [],
            "filters": [],
            "date_col": schema["date_cols"][0] if schema["date_cols"] else "",
            "agg": "sum",
            "top_n": 10,
            "x": "",
            "y": ""
        })

    # 🧩 Parse LLM output safely
    try:
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        plan_json = text[first_brace:last_brace + 1]
        return json.loads(plan_json)
    except json.JSONDecodeError:
        # Attempt auto-fix
        text_fixed = text.replace("'", '"')
        text_fixed = re.sub(r"(\w):(\w)", r'\1": "\2', text_fixed)
        try:
            first_brace = text_fixed.find("{")
            last_brace = text_fixed.rfind("}")
            plan_json = text_fixed[first_brace:last_brace + 1]
            return json.loads(plan_json)
        except Exception:
            st.warning("⚠️ Could not parse LLM JSON plan — using fallback.")
            return {
                "intent": "barchart",
                "target": schema["num_cols"][0] if schema["num_cols"] else "",
                "by": ["firm"] if "firm" in schema["cat_cols"] else [],
                "filters": [],
                "agg": "sum",
                "top_n": 10,
                "x": "firm",
                "y": schema["num_cols"][0] if schema["num_cols"] else ""
            }
