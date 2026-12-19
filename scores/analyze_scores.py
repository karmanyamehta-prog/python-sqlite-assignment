"""Fetch student test scores, calculate the class average and plot a bar chart.

The scores are served as JSON over HTTP (by default the scores.json file in this
repository, read through GitHub's raw file URL). If the request fails, the local
copy of the file is used so the script still works offline.

Usage:
    python scores/analyze_scores.py
    python scores/analyze_scores.py --url http://localhost:8000/scores.json
    python scores/analyze_scores.py --local
"""

import argparse
import json
import logging
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # render to a file; no display needed
import matplotlib.pyplot as plt
import requests

DEFAULT_URL = (
    "https://raw.githubusercontent.com/karmanyamehta-prog/"
    "python-sqlite-assignment/main/scores/scores.json"
)
LOCAL_FILE = Path(__file__).with_name("scores.json")
DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "output" / "scores_chart.png"

log = logging.getLogger("scores")


def fetch_scores(url: str) -> list[dict]:
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def load_local_scores(path: Path = LOCAL_FILE) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_scores(url: str, use_local: bool) -> list[dict]:
    if use_local:
        return load_local_scores()
    try:
        return fetch_scores(url)
    except (requests.RequestException, ValueError) as exc:
        log.warning("API request failed (%s); using the local scores.json instead", exc)
        return load_local_scores()


def validate(records: list[dict]) -> list[dict]:
    """Keep records that have a name and a numeric score from 0 to 100."""
    valid = []
    for i, rec in enumerate(records, start=1):
        name = str(rec.get("name", "")).strip()
        score = rec.get("score")
        if not name or isinstance(score, bool) or not isinstance(score, (int, float)):
            log.warning("Skipping record %d: missing name or non-numeric score: %r", i, rec)
            continue
        if not 0 <= score <= 100:
            log.warning("Skipping record %d: score %s is outside 0-100", i, score)
            continue
        valid.append({"name": name, "score": float(score)})
    return valid


def summarize(records: list[dict]) -> dict:
    scores = [r["score"] for r in records]
    return {
        "count": len(scores),
        "average": statistics.mean(scores),
        "median": statistics.median(scores),
        "min": min(scores),
        "max": max(scores),
    }


def plot(records: list[dict], average: float, out_path: Path) -> None:
    records = sorted(records, key=lambda r: r["score"], reverse=True)
    names = [r["name"] for r in records]
    scores = [r["score"] for r in records]
    below = sum(score < average for score in scores)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.bar(names, scores, color="#4C72B0", width=0.6)
    ax.bar_label(bars, fmt="%.0f", padding=3, fontsize=9)
    ax.axhline(average, color="#C44E52", linestyle="--", linewidth=1.5,
               label=f"Class average: {average:.1f}")

    ax.set_title(f"Class average is {average:.1f}; {below} of {len(scores)} students scored below it",
                 loc="left", fontsize=12)
    ax.set_xlabel("Student")
    ax.set_ylabel("Score (0-100)")
    ax.set_ylim(0, 105)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper right")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Average student scores and plot them.")
    parser.add_argument("--url", default=DEFAULT_URL, help="URL that returns the scores as JSON")
    parser.add_argument("--local", action="store_true", help="skip the request and read scores.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT, help="where to save the chart")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    records = validate(get_scores(args.url, args.local))
    if not records:
        log.error("No valid scores to analyse.")
        raise SystemExit(1)

    stats = summarize(records)
    print(f"Students:      {stats['count']}")
    print(f"Average score: {stats['average']:.2f}")
    print(f"Median score:  {stats['median']:.1f}")
    print(f"Highest:       {stats['max']:.0f}")
    print(f"Lowest:        {stats['min']:.0f}")

    plot(records, stats["average"], args.out)
    print(f"\nChart saved to {args.out}")


if __name__ == "__main__":
    main()
