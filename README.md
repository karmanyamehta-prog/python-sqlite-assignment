# Python + SQLite Assignment

Three small Python programs that move data between an API, CSV files and a SQLite database:

| Task | Script | What it does |
|---|---|---|
| 1. API data retrieval and storage | `books/fetch_books.py` | Fetches books from the Open Library API, stores title, author and publication year in SQLite, and prints them from the database |
| 2. Data processing and visualization | `scores/analyze_scores.py` | Fetches student test scores as JSON, calculates the class average and saves a bar chart |
| 3. CSV import to a database | `csv_import/import_users.py` | Reads users (name, email) from a CSV file, validates them and inserts them into SQLite |

Only the standard library (`sqlite3`, `csv`, `json`, `argparse`, `logging`) plus `requests` and `matplotlib` are used.

## Setup

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Run every command from the repository root.

## 1. Books API → SQLite

```bash
python books/fetch_books.py
python books/fetch_books.py --query "data science" --limit 30 --db books.db
```

**API:** [Open Library search](https://openlibrary.org/dev/docs/api/search), which is free and needs no API key. Each result has `title`, `author_name` (a list) and `first_publish_year`.

**Schema**

```sql
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY,
    title            TEXT    NOT NULL,
    author           TEXT    NOT NULL,
    publication_year INTEGER,
    UNIQUE (title, author)
);
```

**Sample output**

```
INFO: Fetched 20 books for 'python programming'
INFO: Stored 20 new books (0 skipped as duplicates)
Year   Title                                              Author
------------------------------------------------------------------------------------------
1996   Programming Python                                 Mark Lutz
1999   Learning Python                                    Mark Lutz, David Ascher
2003   Python programming                                 John M. Zelle
2006   Core Python programming                            Wesley Chun
...
20 books in the database.
```

**Design notes**

- The table is printed from a `SELECT` on the database, not from the API response, so the output shows what was actually stored.
- `UNIQUE (title, author)` with `INSERT OR IGNORE` makes the script safe to re-run: a second run stores 0 new books.
- Multiple authors are joined with ", "; a missing author becomes "Unknown"; a missing year is stored as `NULL` and listed last.
- Network errors and non-200 responses are caught and reported, and the script exits with status 1.
- All SQL uses `?` placeholders, never string formatting.

## 2. Student scores → average → bar chart

```bash
python scores/analyze_scores.py                  # fetch from the default URL
python scores/analyze_scores.py --url <json-url> # any endpoint that returns the same JSON
python scores/analyze_scores.py --local          # read scores/scores.json without a request
```

**Data source:** there is no public API for student test scores, so `scores/scores.json` acts as the API. The script requests it over HTTP through GitHub's raw file URL. If the request fails (for example, when offline), it logs a warning and reads the local copy instead. To serve it yourself:

```bash
python -m http.server 8000 --directory scores
python scores/analyze_scores.py --url http://localhost:8000/scores.json
```

Each record looks like `{"name": "Aarav", "subject": "Math", "score": 88}`.

**Sample output**

```
Students:      10
Average score: 79.10
Median score:  80.0
Highest:       95
Lowest:        58

Chart saved to output/scores_chart.png
```

![Bar chart of student scores with the class average](output/scores_chart.png)

**Design notes**

- Records without a name, with a non-numeric score, or with a score outside 0–100 are skipped with a warning instead of crashing the script.
- Bars are sorted by score and share one colour; only the average line is highlighted, and the title states the result.
- matplotlib's `Agg` backend writes the PNG without needing a display, so the script also runs on a server.

## 3. CSV → SQLite

```bash
python csv_import/import_users.py
python csv_import/import_users.py --csv path/to/users.csv --db users.db
```

The sample `csv_import/users.csv` contains some bad rows on purpose: an invalid email, a missing name, a missing email and a duplicate.

**Schema**

```sql
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**Sample output**

```
WARNING: Line 5 rejected (missing name or invalid email): {'name': 'Neha Gupta', 'email': 'neha@example'}
WARNING: Line 6 rejected (missing name or invalid email): {'name': '', 'email': 'blank.name@example.com'}
WARNING: Line 10 rejected (missing name or invalid email): {'name': 'Kavya Iyer', 'email': ''}

Rows read:          9
Inserted:           5
Skipped duplicates: 1
Rejected (invalid): 3

ID   Name                 Email
-------------------------------------------------------
1    Ananya Sharma        ananya.sharma@example.com
2    Vikram Rao           vikram.rao@example.com
3    Priya Nair           priya.nair@example.com
4    Arjun Mehta          arjun.mehta@example.com
5    Rahul Verma          rahul.verma@example.com
```

**Design notes**

- The header is checked first; a file without `name` and `email` columns is rejected with a clear message.
- Names have extra whitespace collapsed; emails are trimmed, lowercased and checked with a simple pattern.
- `email` is `UNIQUE COLLATE NOCASE`, so `ARJUN.MEHTA@example.com` and `arjun.mehta@example.com` count as the same user, and re-running the import adds nothing.
- All valid rows are inserted with `executemany` in a single transaction: either the whole batch is stored or none of it is.
- The file is opened with `utf-8-sig`, so CSVs exported from Excel (which start with a byte-order mark) are read correctly.

## Tests

```bash
python -m pytest -q
```

The tests use an in-memory SQLite database (`:memory:`) and cover parsing API records, duplicate handling, score validation, the average calculation, chart output and the CSV import, including a missing-column file.

## Project structure

```
├── books/fetch_books.py
├── scores/
│   ├── scores.json
│   └── analyze_scores.py
├── csv_import/
│   ├── users.csv
│   └── import_users.py
├── tests/test_assignment.py
├── output/scores_chart.png
└── requirements.txt
```

## Possible improvements

- Fetch more than one page of books from the API.
- Store the scores in SQLite as well and compute the average with `SELECT AVG(score)`.
- Add a GitHub Actions workflow to run the tests on every push.
