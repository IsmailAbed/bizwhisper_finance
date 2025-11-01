import pandas as pd
from typing import Dict, List

def detect_schema(df: pd.DataFrame) -> Dict[str, List[str]]:
    """Detect date, numeric, and categorical columns robustly for financial data."""
    dates, nums, cats = [], [], []

    for c in df.columns:
        s = df[c]

        s_clean = (
            s.astype(str)
            .str.strip()
            .str.replace(r"[^\d\.\-Ee,]", "", regex=True)
            .str.replace(",", "")
        )

        numeric_test = pd.to_numeric(s_clean, errors="coerce")
        numeric_fraction = numeric_test.notna().mean()

        if numeric_fraction > 0.4:
            df[c] = numeric_test
            nums.append(c)
            continue

        if any(k in c.lower() for k in ["date", "time", "year", "period"]):
            try:
                dt_try = pd.to_datetime(s, errors="coerce", infer_datetime_format=True)
                if dt_try.notna().sum() > 0.6 * len(s):
                    df[c] = dt_try
                    dates.append(c)
                    continue
            except Exception:
                pass

        cats.append(c)

    return {"date_cols": dates, "num_cols": nums, "cat_cols": cats}
