"""Choix des réponses à donner, à partir des champs lus dans la page. Aucune dépendance au navigateur."""

from __future__ import annotations

import random
import unicodedata
from dataclasses import dataclass, field

# Le site sépare les réponses acceptées par « § » : "quien§la que§la cual".
ALTERNATIVE_SEP = "§"


@dataclass
class Field:
    name: str  # p1, p2…
    kind: str  # "select", "text" ou "textarea"
    answer: str  # contenu du champ caché r1, r2…
    options: list[str] = field(default_factory=list)  # valeurs possibles d'un <select>


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).strip().lower()
    return " ".join(text.split())


def correct_value(f: Field) -> str:
    """La valeur à mettre dans le champ pour avoir juste."""
    alternatives = [a for a in f.answer.split(ALTERNATIVE_SEP) if a.strip()] or [f.answer]
    if f.kind != "select":
        return alternatives[0]
    by_norm = {_norm(o): o for o in f.options if o}
    for alt in alternatives:
        if alt in f.options:
            return alt
        if _norm(alt) in by_norm:
            return by_norm[_norm(alt)]
    return alternatives[0]


def wrong_value(f: Field, rng: random.Random) -> str:
    """Une valeur fausse : une autre option de la liste, ou un champ laissé vide."""
    if f.kind == "select":
        right = correct_value(f)
        others = [o for o in f.options if o and o != right]
        if others:
            return rng.choice(others)
    return ""


def plan(fields: list[Field], accuracy: float, rng: random.Random) -> tuple[dict[str, str], int]:
    """Renvoie {nom du champ: valeur} et le nombre de réponses volontairement fausses.

    `accuracy` va de 0 à 1. Avec 0.9 et 20 questions, 2 réponses seront fausses.
    """
    n_wrong = round(len(fields) * (1 - accuracy))
    wrong = set(rng.sample(range(len(fields)), n_wrong)) if fields else set()
    values = {
        f.name: wrong_value(f, rng) if i in wrong else correct_value(f)
        for i, f in enumerate(fields)
    }
    return values, n_wrong
