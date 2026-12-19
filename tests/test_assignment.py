import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for folder in ("books", "scores", "csv_import"):
    sys.path.insert(0, str(ROOT / folder))

import analyze_scores  # noqa: E402
import fetch_books  # noqa: E402
import import_users  # noqa: E402


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    yield connection
    connection.close()


# ---- books ----

def test_parse_books_handles_missing_fields():
    docs = [
        {"title": "Fluent Python", "author_name": ["Luciano Ramalho"], "first_publish_year": 2015},
        {"title": "Two Authors", "author_name": ["A", "B"]},
        {"title": "No Author", "first_publish_year": 1999},
        {"author_name": ["Nobody"]},  # no title: skipped
    ]
    assert fetch_books.parse_books(docs) == [
        ("Fluent Python", "Luciano Ramalho", 2015),
        ("Two Authors", "A, B", None),
        ("No Author", "Unknown", 1999),
    ]


def test_save_books_ignores_duplicates(conn):
    fetch_books.init_db(conn)
    books = [("Fluent Python", "Luciano Ramalho", 2015)]
    assert fetch_books.save_books(conn, books) == 1
    assert fetch_books.save_books(conn, books) == 0
    assert len(fetch_books.load_books(conn)) == 1


# ---- scores ----

def test_validate_drops_bad_records():
    records = [
        {"name": "Asha", "score": 90},
        {"name": "", "score": 80},
        {"name": "Bad", "score": "eighty"},
        {"name": "High", "score": 120},
        {"name": "Bool", "score": True},
    ]
    assert analyze_scores.validate(records) == [{"name": "Asha", "score": 90.0}]


def test_summarize_average():
    records = [{"name": n, "score": s} for n, s in [("a", 88), ("b", 92), ("c", 67), ("d", 75), ("e", 81)]]
    stats = analyze_scores.summarize(records)
    assert stats["average"] == pytest.approx(80.6)
    assert (stats["min"], stats["max"]) == (67, 92)


def test_plot_writes_png(tmp_path):
    out = tmp_path / "chart.png"
    analyze_scores.plot([{"name": "a", "score": 50.0}, {"name": "b", "score": 70.0}], 60.0, out)
    assert out.exists() and out.stat().st_size > 0


# ---- csv import ----

def test_clean_row():
    assert import_users.clean_row({"name": "  Asha   Rao ", "email": " ASHA@Example.com "}) == (
        "Asha Rao",
        "asha@example.com",
    )
    assert import_users.clean_row({"name": "", "email": "a@b.com"}) is None
    assert import_users.clean_row({"name": "X", "email": "not-an-email"}) is None


def test_import_sample_csv_twice(conn):
    csv_path = ROOT / "csv_import" / "users.csv"
    first = import_users.import_csv(csv_path, conn)
    assert first == {"read": 9, "inserted": 5, "duplicates": 1, "invalid": 3}

    second = import_users.import_csv(csv_path, conn)
    assert second["inserted"] == 0
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 5


def test_missing_column_is_reported(tmp_path, conn):
    bad = tmp_path / "bad.csv"
    bad.write_text("full_name,email\nAsha,asha@example.com\n", encoding="utf-8")
    with pytest.raises(ValueError, match="name"):
        import_users.import_csv(bad, conn)
