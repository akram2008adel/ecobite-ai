"""Local, anonymous menu suggestions and Monday-based summaries."""

import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pandas as pd

from .data import clean_name

STATES = ["New", "Reviewing", "Planned", "Archived"]


def monday(day):
    return day - timedelta(days=day.weekday())


class Board:
    def __init__(self, path):
        path.parent.mkdir(exist_ok=True, parents=True)
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL,
                item TEXT NOT NULL, note TEXT NOT NULL, status TEXT NOT NULL
                CHECK(status IN ('New','Reviewing','Planned','Archived')))""")

    def submit(self, item, note="", day=None):
        item = clean_name(item)
        note = " ".join(note.split())
        if (
            len(note) > 200
            or not note.isprintable()
            or note.startswith(("=", "-", "+", "@", "＝", "＋", "－", "＠"))
        ):
            raise ValueError(
                "Use up to 200 printable characters without a leading formula sign."
            )
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(
                "INSERT INTO suggestions(created,item,note,status) VALUES(?,?,?,?)",
                ((day or date.today()).isoformat(), item, note, "New"),
            ).lastrowid

    def update(self, key, status):
        if status not in STATES:
            raise ValueError("Invalid status.")
        with closing(sqlite3.connect(self.path)) as db, db:
            if not db.execute(
                "UPDATE suggestions SET status=? WHERE id=?", (status, int(key))
            ).rowcount:
                raise ValueError("Unknown suggestion.")

    def week(self, day):
        start = monday(day)
        with closing(sqlite3.connect(self.path)) as db:
            return pd.read_sql_query(
                """SELECT * FROM suggestions WHERE created>=? AND created<?
                 ORDER BY created DESC, id DESC""",
                db,
                params=(start.isoformat(), (start + timedelta(days=7)).isoformat()),
            )


def summary(rows):
    if rows.empty:
        return pd.DataFrame(columns=["Dish", "Requests"])
    return (
        rows.groupby(rows.item.str.casefold())
        .agg(Dish=("item", "first"), Requests=("id", "size"))
        .sort_values("Requests", ascending=False)
        .reset_index(drop=True)
    )
