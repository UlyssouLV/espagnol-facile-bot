"""Enchaîne les exercices et garde la trace des résultats."""

from __future__ import annotations

import csv
import json
import random
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn

from . import browser
from .answers import plan
from .catalog import Exercise

RUNS_DIR = Path("runs")
HISTORY_FILE = RUNS_DIR / "history.json"
MAX_FAILURES_IN_A_ROW = 5


@dataclass
class Outcome:
    exercise: Exercise
    status: str  # "ok", "ignoré" ou "erreur"
    questions: int = 0
    percent: float | None = None
    out_of_20: float | None = None
    saved: bool = False
    detail: str = ""


def load_history() -> set[int]:
    if HISTORY_FILE.exists():
        return set(json.loads(HISTORY_FILE.read_text()))
    return set()


def _save_history(ids: set[int]) -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(sorted(ids)))


def _do_one(page: Page, ex: Exercise, accuracy: float, rng: random.Random) -> Outcome:
    page.goto(ex.url, wait_until="domcontentloaded")
    browser.dismiss_cookie_banner(page)
    fields = browser.read_fields(page)
    if not fields:
        # Par exemple les exercices où il faut remettre des lignes dans l'ordre.
        return Outcome(ex, "ignoré", detail="type d'exercice non pris en charge")
    values, _ = plan(fields, accuracy, rng)
    result = browser.fill_and_submit(page, values)
    if result is None:
        return Outcome(ex, "erreur", len(fields), detail="note introuvable sur la page de correction")
    return Outcome(ex, "ok", len(fields), result.percent, result.out_of_20, result.saved)


def run(
    page: Page,
    candidates: list[Exercise],
    target: int,
    accuracy: float,
    delay: tuple[float, float],
    console: Console,
) -> list[Outcome]:
    """Fait les exercices de `candidates` dans l'ordre jusqu'à en réussir `target`."""
    rng = random.Random()
    history = load_history()
    outcomes: list[Outcome] = []
    done = failures = 0

    with Progress(
        TextColumn("[bold]{task.completed}/{task.total}"),
        BarColumn(),
        TextColumn("{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("", total=target)
        for ex in candidates:
            if done >= target:
                break
            progress.update(task, description=f"[cyan]{ex.title[:50]}")
            try:
                outcome = _do_one(page, ex, accuracy, rng)
            except Exception as exc:  # noqa: BLE001 - un exercice raté ne doit pas tout arrêter
                outcome = Outcome(ex, "erreur", detail=str(exc).splitlines()[0][:120])
            outcomes.append(outcome)

            if outcome.status == "ok":
                done += 1
                failures = 0
                history.add(ex.id)
                _save_history(history)
                progress.console.print(
                    f"  [green]✓[/] {ex.title[:55]:<55} {outcome.percent:>5.0f} %  ({ex.stars}★ {ex.category})"
                )
                progress.update(task, completed=done)
            elif outcome.status == "ignoré":
                progress.console.print(f"  [yellow]–[/] {ex.title[:55]:<55} ignoré : {outcome.detail}")
                continue  # pas de pause : on n'a rien envoyé au site
            else:
                failures += 1
                progress.console.print(f"  [red]✗[/] {ex.title[:55]:<55} erreur : {outcome.detail}")
                if failures >= MAX_FAILURES_IN_A_ROW:
                    progress.console.print(
                        f"[red]{MAX_FAILURES_IN_A_ROW} erreurs d'affilée : arrêt. "
                        "Le site a peut-être changé, ou la connexion a été perdue."
                    )
                    break

            if done < target:
                time.sleep(rng.uniform(*delay))
    return outcomes


def write_report(outcomes: list[Outcome]) -> Path:
    RUNS_DIR.mkdir(exist_ok=True)
    path = RUNS_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["id", "titre", "étoiles", "catégorie", "statut", "questions", "note_%", "note_20",
             "enregistrée", "détail", "url"]
        )
        for o in outcomes:
            e = o.exercise
            writer.writerow(
                [e.id, e.title, e.stars, e.category, o.status, o.questions, o.percent, o.out_of_20,
                 "oui" if o.saved else "non", o.detail, e.url]
            )
    return path
