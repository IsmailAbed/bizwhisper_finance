import pandas as pd
import plotly.express as px
import streamlit as st
from typing import Dict, Any, List


def apply_filters(df: pd.DataFrame, filters: List[Dict[str, Any]]) -> pd.DataFrame:
    out = df.copy()
    for f in filters or []:
        col, op, val = f.get("col", ""), f.get("op", "=="), f.get("value", "")
        if col not in out.columns:
            continue
        s = out[col]
        try:
            # Handle year-based filtering for datetime columns
            if pd.api.types.is_datetime64_any_dtype(s):
                if op == "contains" and str(val).isdigit():
                    out = out[s.dt.year == int(val)]
                    continue

            # Regular comparisons
            if op == "==":
                out = out[s.astype(str) == str(val)]
            elif op == "contains":
                out = out[s.astype(str).str.contains(str(val), case=False, na=False)]
            elif op == ">":
                out = out[pd.to_numeric(s, errors="coerce") > float(val)]
            elif op == "<":
                out = out[pd.to_numeric(s, errors="coerce") < float(val)]
            elif op == ">=":
                out = out[pd.to_numeric(s, errors="coerce") >= float(val)]
            elif op == "<=":
                out = out[pd.to_numeric(s, errors="coerce") <= float(val)]
        except Exception:
            continue
    return out


def safe_aggregate(series: pd.Series, agg: str):
    if pd.api.types.is_datetime64_any_dtype(series):
        return None
    if not pd.api.types.is_numeric_dtype(series):
        try:
            series = pd.to_numeric(series.astype(str).str.replace(",", ""), errors="coerce")
        except Exception:
            return None

    agg_funcs = {
        "sum": series.sum,
        "mean": series.mean,
        "max": series.max,
        "min": series.min,
        "median": series.median,
        "count": series.count,
    }
    return agg_funcs.get(agg, lambda: None)()


def execute_plan(df: pd.DataFrame, plan: Dict[str, Any], schema: Dict[str, List[str]]):
    intent = plan.get("intent", "describe")
    target = plan.get("target", "")
    by = plan.get("by") or []
    agg = plan.get("agg", "sum")
    date_col = plan.get("date_col", "")
    x = plan.get("x", "")
    y = plan.get("y", "")
    top_n = int(plan.get("top_n") or 0)
    filters = plan.get("filters") or []

    dfx = apply_filters(df, filters)

    if not target and schema["num_cols"]:
        target = schema["num_cols"][0]
    if intent == "timeseries" and not date_col:
        date_col = schema["date_cols"][0] if schema["date_cols"] else ""

    # 🧠 Describe intent
    if intent == "describe":
        return {"text": dfx.describe(include="all").to_markdown(), "chart": None}

    # 📊 Aggregate or barchart (Top N)
    if intent in ("aggregate", "barchart"):
        if not by:
            by = ["firm"] if "firm" in dfx.columns else [schema["cat_cols"][0]]

        if target not in dfx.columns:
            st.warning(f"⚠️ Target '{target}' not found. Using first numeric column.")
            target = schema["num_cols"][0] if schema["num_cols"] else None

        if not target:
            return {"text": "No valid numeric column to aggregate.", "chart": None}

        g = (
            dfx.groupby(by, dropna=False)[target]
            .agg(agg)
            .reset_index()
            .sort_values(target, ascending=False)
        )

        if top_n > 0:
            g = g.head(top_n)

        # Format numbers for readability
        g_rounded = g.copy()
        for col in g_rounded.select_dtypes(include=["number"]).columns:
            g_rounded[col] = g_rounded[col].apply(lambda x: f"{x:,.0f}")

        fig = px.bar(
            g,
            x=by[0],
            y=target,
            title=f"Top {top_n} {by[0]} by {target} ({agg.title()})",
        )
        return {"text": g_rounded.head(20).to_markdown(index=False), "chart": fig}

    # 📈 Time series trend
    if intent == "timeseries" and date_col in dfx.columns:
        tmp = dfx.dropna(subset=[date_col, target])
        tmp["Year"] = pd.to_datetime(tmp[date_col], errors="coerce").dt.year
        g = tmp.groupby("Year", as_index=False)[target].agg(agg)

        # Format readable numbers
        g_rounded = g.copy()
        for col in g_rounded.select_dtypes(include=["number"]).columns:
            g_rounded[col] = g_rounded[col].apply(lambda x: f"{x:,.0f}")

        fig = px.line(g, x="Year", y=target, markers=True, title=f"{target} trend over time")
        return {"text": g_rounded.head(20).to_markdown(index=False), "chart": fig}

    # 🔹 Scatter correlation
    if intent == "scatter":
        if not (x and y) and len(schema["num_cols"]) >= 2:
            x, y = schema["num_cols"][:2]
        if x in dfx.columns and y in dfx.columns:
            fig = px.scatter(dfx, x=x, y=y, trendline="ols", title=f"Correlation: {x} vs {y}")
            g_rounded = dfx[[x, y]].dropna().head(10).copy()
            for col in g_rounded.select_dtypes(include=["number"]).columns:
                g_rounded[col] = g_rounded[col].apply(lambda x: f"{x:,.0f}")
            return {"text": g_rounded.to_markdown(index=False), "chart": fig}
        return {"text": "Not enough numeric columns for scatter.", "chart": None}

    # 📋 Table view
    if intent == "table":
        out = dfx.head(100)
        g_rounded = out.copy()
        for col in g_rounded.select_dtypes(include=["number"]).columns:
            g_rounded[col] = g_rounded[col].apply(lambda x: f"{x:,.0f}")
        return {"text": g_rounded.to_markdown(index=False), "chart": None}

    return {"text": "⚠️ No valid plan to execute.", "chart": None}
