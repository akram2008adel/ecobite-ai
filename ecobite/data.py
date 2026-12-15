"""Validate a small, complete daily panel before generating any features."""

import csv
import io
import re
from datetime import date

import pandas as pd


def clean_name(raw):
    label = " ".join(raw.split())
    if (
        not label
        or len(label) > 60
        or not label.isprintable()
        or label[0] in "=+-@＝＋－＠"
        or any(mark in label for mark in "<>")
    ):
        raise ValueError(
            "Use a printable dish name of up to 60 characters without markup or a leading formula sign."
        )
    return label


def load_sales(payload):
    if len(payload) > 3_000_000:
        raise ValueError("Upload a file under 3 MB.")
    try:
        reader = csv.reader(
            io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True
        )
        header = [field.strip().lower() for field in next(reader, [])]
        if header not in (
            ["date", "item", "sold"],
            ["date", "item", "sold", "prepared"],
        ):
            raise ValueError(
                "Use date,item,sold and optionally prepared, in that order."
            )
        records = []
        names = {}
        for fields in reader:
            if not any(field.strip() for field in fields):
                continue
            try:
                if len(records) >= 20 * 730:
                    raise ValueError("Too many rows. Use up to 20 items and 730 days.")
                if len(fields) != len(header):
                    raise ValueError("Column count differs from the header.")
                day, raw_name, *counts = [field.strip() for field in fields]
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
                    raise ValueError("Use YYYY-MM-DD.")
                try:
                    parsed = date.fromisoformat(day)
                except ValueError:
                    raise ValueError("Invalid calendar date.") from None
                if not 1900 <= parsed.year <= 2100:
                    raise ValueError("Use years from 1900 to 2100.")
                name = clean_name(raw_name)
                name = names.setdefault(name.casefold(), name)
                if not all(re.fullmatch(r"[0-9]{1,6}", value) for value in counts):
                    raise ValueError("Counts must be whole numbers from 0 to 999999.")
                values = list(map(int, counts))
                if len(values) == 2 and values[1] < values[0]:
                    raise ValueError("Prepared must cover sold portions.")
                records.append((parsed, name, *values))
            except ValueError as error:
                raise ValueError(f"Line {reader.line_num} · {error}") from error
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Please upload a valid UTF-8 CSV.") from exc
    if not records or len(names) > 20:
        raise ValueError("Supply 1 to 20 menu items.")
    frame = pd.DataFrame(records, columns=header)
    frame["date"] = pd.to_datetime(frame.date)
    if frame.duplicated(["date", "item"]).any():
        raise ValueError(
            "Duplicate item and date. Aggregate to one daily total per item."
        )
    days = (frame.date.max() - frame.date.min()).days + 1
    if not 70 <= days <= 730:
        raise ValueError("Use 70 to 730 consecutive calendar days.")
    if len(frame) != days * len(names):
        raise ValueError(
            "Missing daily rows. Include every item on every date. Record genuine zero sales explicitly."
        )
    return frame.sort_values(["date", "item"]).reset_index(drop=True)
