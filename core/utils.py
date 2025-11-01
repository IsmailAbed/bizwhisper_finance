import io
import pandas as pd

def robust_read_csv(uploaded) -> pd.DataFrame:
    """Read CSV with robust encoding/sep fallback."""
    if uploaded is None:
        return pd.DataFrame()

    content = uploaded.read()

    # Try UTF-8
    for enc in ["utf-8", "utf-8-sig", "ISO-8859-1"]:
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=enc, low_memory=False)
            return df
        except Exception:
            continue

    # Try semicolon
    for enc in ["utf-8", "ISO-8859-1"]:
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=enc, sep=";", low_memory=False)
            return df
        except Exception:
            continue

    # Last resort
    return pd.read_csv(io.BytesIO(content), engine="python", on_bad_lines="skip")
