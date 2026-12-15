from pathlib import Path

import pandas as pd
import pytest

from ecobite.data import load_sales
from ecobite.demo import synthetic


def test_reproduces_sample(sales):
    assert (
        synthetic().to_csv(index=False, lineterminator="\n").encode()
        == Path("data/synthetic_sales.csv").read_bytes()
    )
    assert len(sales) == 1008
    assert sales.date.nunique() == 168
    assert (sales.prepared >= sales.sold).all()


def test_normalize_sort_and_optional_prepared():
    raw = " DATE, ITEM ,sold\n\n" + "\n".join(
        f"{day:%Y-%m-%d},  Brown   rice ,0"
        for day in reversed(pd.date_range("2025-01-01", periods=70))
    )
    data = load_sales(raw.replace("Brown", "brown", 1).encode("utf-8-sig"))
    assert data.item.unique().tolist() == ["brown rice"]
    assert data.date.is_monotonic_increasing
    assert "prepared" not in data


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"\xff",
        b"a,b,c",
        b"1,2,3,4,5",
        b"2026-02-29,A,1,1",
        b"2026-02-02,A,3,1",
        b"2026-02-02,A,-1,1",
        b"2026-02-02,A,NaN,1",
        b"2026-02-02,A,1.5,2",
        b"2026-02-02,,1,1",
        b"2026-02-02,=evil,1,1",
        b'2026-02-02,"name,1,1',
        b"2026-02-02,<b>raw,1,1",
    ],
)
def test_reject_bad_input(bad):
    with pytest.raises(ValueError):
        load_sales(b"date,item,sold,prepared\n" + bad)


def test_detect_duplicate_day_or_gap(sales):
    for data, reason in [
        (sales.iloc[1:], "Missing"),
        (pd.concat([sales, sales.iloc[:1]]), "Duplicate"),
        (sales.head(120), "70"),
    ]:
        with pytest.raises(ValueError, match=reason):
            load_sales(data.to_csv(index=False).encode())


def test_size_limit():
    with pytest.raises(ValueError, match="3 MB"):
        load_sales(b"a" * 3_000_001)
