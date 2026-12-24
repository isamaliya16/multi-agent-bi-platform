"""Every number in a report is produced here, never by a language model."""
import base64
import io
import re
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.core.text import clean

# Checked in this order, so that "revenue" wins over "total_amount".
VALUE_NAMES = (r"revenue", r"net.?sales|sales|turnover", r"total", r"amount", r"value")
NOT_VALUE = r"price|cost|unit|qty|quantity|count|discount|tax|refund|return|target|budget|rate|percent"
SLASH_DATE = r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{2,4}"


class AnalysisError(ValueError):
    pass


def load(kind: str, data: bytes, max_rows: int) -> pd.DataFrame:
    try:
        if kind == "csv":
            try:
                df = pd.read_csv(io.BytesIO(data), sep=None, engine="python", nrows=max_rows + 1, encoding="utf-8-sig")
            except UnicodeDecodeError:
                df = pd.read_csv(io.BytesIO(data), sep=None, engine="python", nrows=max_rows + 1, encoding="latin-1")
        elif kind == "xlsx":
            df = pd.read_excel(io.BytesIO(data), nrows=max_rows + 1)
        else:
            raise AnalysisError("Only CSV and XLSX files can be analysed as datasets")
    except AnalysisError:
        raise
    except Exception as exc:
        raise AnalysisError(f"Could not read the dataset: {type(exc).__name__}")
    if len(df) > max_rows:
        raise AnalysisError(f"Dataset has more than {max_rows} rows")
    if df.empty:
        raise AnalysisError("Dataset has no rows")
    df.columns = [clean(str(c)).strip() for c in df.columns]
    for column in df.columns[[not pd.api.types.is_numeric_dtype(t) for t in df.dtypes]]:
        df[column] = df[column].map(clean, na_action="ignore")
    return df


def day_order(series: pd.Series) -> tuple[bool, bool]:
    """For dates such as 03/04/2026 return (day comes first, the data cannot tell us)."""
    parts = series.dropna().astype("string").str.extract(SLASH_DATE).dropna().astype(int)
    if parts.empty:
        return True, False
    if (parts[0] > 12).any():
        return True, False
    if (parts[1] > 12).any():
        return False, False
    return True, True


def _as_dates(series: pd.Series) -> pd.Series | None:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    if pd.api.types.is_numeric_dtype(series):
        return None
    text = series.astype("string")
    iso = text.dropna().head(50).str.match(r"^\d{4}-\d{1,2}-\d{1,2}").mean() > 0.9
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(text, errors="coerce", format="ISO8601" if iso else "mixed",
                                dayfirst=not iso and day_order(text)[0])
    return parsed if parsed.notna().sum() >= 0.9 * max(series.notna().sum(), 1) else None


def _as_numbers(series: pd.Series) -> pd.Series | None:
    if pd.api.types.is_bool_dtype(series):
        return None
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    cleaned = series.astype("string").str.replace(r"[$₹€£\s]", "", regex=True)
    decimal_comma = cleaned.str.match(r"^-?(\d{1,3}(\.\d{3})*|\d+),\d{1,2}$").fillna(False).any()
    if decimal_comma and not cleaned.str.match(r"^-?[\d,]*\.\d{1,2}$").fillna(False).any():
        cleaned = cleaned.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)  # 1.234,50
    else:
        cleaned = cleaned.str.replace(",", "", regex=False)
    numbers = pd.to_numeric(cleaned, errors="coerce")
    return numbers.astype(float) if numbers.notna().sum() >= 0.9 * max(series.notna().sum(), 1) else None


def detect_columns(df: pd.DataFrame, overrides: dict | None = None) -> dict:
    overrides = {k: v for k, v in (overrides or {}).items() if v}
    for key, name in overrides.items():
        if name not in df.columns:
            raise AnalysisError(f"Column '{name}' ({key}) is not in the dataset")
    dates = [c for c in df.columns if re.search("date|month|day|time|period", c, re.I)] or list(df.columns)
    date = overrides.get("date_column") or next((c for c in dates if _as_dates(df[c]) is not None), None)
    numeric = [c for c in df.columns if c != date and _as_numbers(df[c]) is not None
               and not re.search(r"(^|_| )id$|code|zip|phone|year", c, re.I)]
    value = overrides.get("value_column") or next(
        (c for pattern in VALUE_NAMES for c in numeric
         if re.search(pattern, c, re.I) and not re.search(NOT_VALUE, c, re.I)), None)
    customer = next((c for c in df.columns if re.search("customer|client", c, re.I)), None)
    dimensions = [c for c in df.columns
                  if c not in {date, value, customer} and c not in numeric and 2 <= df[c].nunique() <= 50]
    return {"date": date, "value": value, "customer": customer, "dimensions": dimensions[:6], "numeric": numeric}


def profile(df: pd.DataFrame) -> dict:
    return {"rows": int(len(df)), "columns": [
        {"name": c, "type": str(df[c].dtype), "missing": int(df[c].isna().sum()), "unique": int(df[c].nunique())}
        for c in df.columns], "duplicate_rows": int(df.duplicated().sum())}


def _pct(new: float, old: float) -> float | None:
    return None if not old else round((new - old) / abs(old) * 100, 2)


def _label(period: pd.Period) -> str:
    return f"{period.year}-Q{period.quarter}" if period.freqstr.startswith("Q") else period.strftime("%b %Y")


def _chart(title: str, labels: list[str], values: list[float]) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=120)
    ax.bar(labels, values, color="#2f6fb0")
    ax.set_title(title, fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8, axis="x", rotation=45 if len(labels) > 6 else 0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    fig.tight_layout()
    out = io.BytesIO()
    fig.savefig(out, format="png")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def plain(value):
    """Checkpoints and JSON columns accept only built-in types, not NumPy ones."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value.item() if isinstance(value, np.generic) else value


def analyse(df: pd.DataFrame, period: str = "quarter", overrides: dict | None = None) -> dict:
    return plain(_analyse(df, period, overrides))


def _analyse(df: pd.DataFrame, period: str, overrides: dict | None) -> dict:
    """Return profile, metrics ({id: {value, label, unit}}), tables, charts and limitations."""
    cols = detect_columns(df, overrides)
    info = profile(df)
    metrics, tables, charts, limits = {}, [], [], []

    def add(key, value, label, unit=""):
        if value is not None and not (isinstance(value, float) and not np.isfinite(value)):
            metrics[key] = {"value": round(float(value), 2), "label": label, "unit": unit}

    add("data.rows", info["rows"], "Rows analysed")
    add("data.duplicate_rows", info["duplicate_rows"], "Exact duplicate rows")
    add("data.missing_cells", int(df.isna().sum().sum()), "Missing cells")
    if info["duplicate_rows"]:
        limits.append(f"{info['duplicate_rows']} exact duplicate rows are included in all totals; "
                      "check whether they are real repeat transactions.")
    result = {"columns": cols, "profile": info, "metrics": metrics, "tables": tables,
              "charts": charts, "series": [], "limitations": limits}
    value_col = cols["value"]
    if not value_col:
        limits.append("No revenue or sales column was recognised; set value_column in the workflow settings.")
        for c in cols["numeric"][:8]:
            s = _as_numbers(df[c])
            add(f"{c}.sum", s.sum(), f"Total {c}")
            add(f"{c}.mean", s.mean(), f"Average {c}")
        return result

    value = _as_numbers(df[value_col])
    if value.isna().any():
        limits.append(f"{int(value.isna().sum())} rows have no usable {value_col} and are left out of totals.")
    frame = df.assign(_v=value).dropna(subset=["_v"])
    add("revenue.total", frame["_v"].sum(), f"Total {value_col}")
    add("revenue.average", frame["_v"].mean(), f"Average {value_col} per row")
    if cols["customer"]:
        add("customers.count", frame[cols["customer"]].nunique(), "Distinct customers")
    for dim in cols["dimensions"]:
        grouped = frame.groupby(frame[dim].astype("string").fillna("(missing)"))["_v"].sum().sort_values(ascending=False)
        tables.append({"title": f"{value_col} by {dim}", "columns": [dim, value_col, "Share %"],
                       "rows": [[str(k), round(float(v), 2), round(float(v / grouped.sum() * 100), 1) if grouped.sum() else 0]
                                for k, v in grouped.head(10).items()]})

    if not cols["date"]:
        limits.append("No date column was recognised, so periods and trends were not compared.")
        return result
    if day_order(df[cols["date"]])[1]:
        limits.append(f"Dates in '{cols['date']}' could be read either way round; they were read as day/month/year.")
    dates = _as_dates(df[cols["date"]]).loc[frame.index]
    if dates.isna().any():
        limits.append(f"{int(dates.isna().sum())} rows have no usable date and are left out of period comparisons.")
    frame = frame.assign(_d=dates).dropna(subset=["_d"])
    if frame.empty:
        return result
    monthly = frame.groupby(frame["_d"].dt.to_period("M"))["_v"].sum()
    monthly = monthly.reindex(pd.period_range(monthly.index.min(), monthly.index.max(), freq="M"), fill_value=0)
    result["series"] = [{"period": str(p), "value": round(float(v), 2)} for p, v in monthly.items()]
    charts.append({"title": f"Monthly {value_col}",
                   "image": _chart(f"Monthly {value_col}", [p.strftime("%b %y") for p in monthly.index][-24:],
                                   [float(v) for v in monthly][-24:])})

    freq = "Q" if period == "quarter" else "M"
    frame = frame.assign(_p=frame["_d"].dt.to_period(freq))
    totals = frame.groupby("_p")["_v"].sum()
    periods = list(pd.period_range(totals.index.min(), totals.index.max(), freq=freq))
    # A half-finished period would look like a collapse, so compare only complete ones.
    tolerance = pd.Timedelta(days=3)
    if periods and frame["_d"].max() < periods[-1].end_time - tolerance:
        limits.append(f"{_label(periods[-1])} is incomplete (data ends {frame['_d'].max():%d %b %Y}) "
                      "and is excluded from the comparison.")
        periods = periods[:-1]
    if periods and frame["_d"].min() > periods[0].start_time + tolerance:
        periods = periods[1:]
    if len(periods) < 2:
        limits.append(f"Fewer than two complete {period}s of data, so no period comparison was made.")
        return result
    previous, current = periods[-2], periods[-1]
    result["compared"] = {"previous": _label(previous), "current": _label(current)}
    now_, before = frame[frame["_p"] == current], frame[frame["_p"] == previous]
    add("revenue.previous", before["_v"].sum(), f"{value_col} in {_label(previous)}")
    add("revenue.current", now_["_v"].sum(), f"{value_col} in {_label(current)}")
    add("revenue.change", now_["_v"].sum() - before["_v"].sum(), "Change between periods")
    add("revenue.change_pct", _pct(now_["_v"].sum(), before["_v"].sum()), "Change between periods", "%")
    add("orders.previous", len(before), f"Rows in {_label(previous)}")
    add("orders.current", len(now_), f"Rows in {_label(current)}")
    add("order_value.previous", before["_v"].mean(), f"Average row value in {_label(previous)}")
    add("order_value.current", now_["_v"].mean(), f"Average row value in {_label(current)}")
    if cols["customer"]:
        add("customers.previous", before[cols["customer"]].nunique(), f"Customers in {_label(previous)}")
        add("customers.current", now_[cols["customer"]].nunique(), f"Customers in {_label(current)}")

    for dim in cols["dimensions"]:
        a, b = (part.groupby(part[dim].astype("string").fillna("(missing)"))["_v"].sum() for part in (before, now_))
        diff = pd.DataFrame({"previous": a, "current": b}).fillna(0.0)
        diff["change"] = diff["current"] - diff["previous"]
        diff = diff.sort_values("change")
        tables.append({"title": f"Change by {dim}: {_label(previous)} to {_label(current)}",
                       "columns": [dim, _label(previous), _label(current), "Change", "Change %"],
                       "rows": [[str(i), round(float(r.previous), 2), round(float(r.current), 2),
                                 round(float(r.change), 2), _pct(r.current, r.previous)] for i, r in diff.head(10).iterrows()]})
        if len(diff) and diff["change"].iloc[0] < 0:
            worst, name = diff.iloc[0], str(diff.index[0])
            add(f"driver.{dim}.change", worst.change, f"Largest fall by {dim}: {name}")
            add(f"driver.{dim}.change_pct", _pct(worst.current, worst.previous), f"Change for {dim} {name}", "%")

    if len(monthly) >= 6:
        median = monthly.median()
        mad = (monthly - median).abs().median()
        if mad:
            score = 0.6745 * (monthly - median) / mad
            for p in score[score.abs() > 3.5].index:
                add(f"anomaly.{p}", monthly[p], f"Unusual month {p.strftime('%b %Y')}")
    return result
