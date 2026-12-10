"""Catalogue des exercices : lecture de la liste du site et choix d'une sélection variée."""

from __future__ import annotations

import random
import re
import unicodedata
from dataclasses import dataclass

from bs4 import BeautifulSoup

BASE_URL = "https://www.espagnolfacile.com"
TOP_LIST_URL = f"{BASE_URL}/cgi2/myexam/liaison.php?liaison=_top_"

CATEGORIES = ("Conjugaison", "Grammaire", "Compréhension", "Dictée", "Vocabulaire", "Divers")

# Mots-clés cherchés dans le titre (sans accents, en minuscules). L'ordre compte :
# la première catégorie qui correspond l'emporte.
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Dictée": ("dictee",),
    "Conjugaison": (
        "verbe", "imperatif", "subjonctif", "futur", "conditionnel", "present",
        "imparfait", "gerondif", "participe", "ser", "estar", "conjugaison", "infinitif",
        "passe compose", "passe simple",
    ),
    "Grammaire": (
        "pronom", "preposition", "article", "accent", "adjectif", "adverbe", "relatif",
        "quantificateur", "comparatif", "superlatif", "por", "para", "complement",
        "interjection", "negation", "possessif", "demonstratif", "pluriel", "feminin",
        "grammaire", "conjonction", "orthographe", "accentuation", "ecriture",
    ),
    "Compréhension": (
        "biographie", "texte", "lecture", "comprehension", "histoire", "lien internet",
        "ecoutez", "audio", "video", "chanson", "article de presse",
    ),
    "Vocabulaire": ("vocabulaire", "vocab", "lexique", "couleur", "animal", "animaux", "nombre"),
}


@dataclass(frozen=True)
class Exercise:
    id: int
    title: str
    stars: int  # difficulté affichée par le site : 1 à 3 étoiles
    is_lesson: bool  # marqué *COURS* dans la liste
    average: float | None  # moyenne des candidats, en %
    my_score: float | None  # note déjà obtenue (visible seulement une fois connecté)

    @property
    def url(self) -> str:
        return f"{BASE_URL}/cgi2/myexam/voir2.php?id={self.id}"

    @property
    def category(self) -> str:
        return categorize(self.title)


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _has_word(text: str, word: str) -> bool:
    """Le mot (ou le début de mot, pour accepter les pluriels) est-il dans le texte ?"""
    return re.search(rf"\b{re.escape(word)}(s|es|x)?\b", text) is not None


def categorize(title: str) -> str:
    t = _plain(title)
    for category, words in _KEYWORDS.items():
        if any(_has_word(t, w) for w in words):
            return category
    return "Divers"


def _percent(text: str) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", text)
    return float(m.group(1).replace(",", ".")) if m else None


def parse_list(html: str) -> list[Exercise]:
    """Lit une page de liste (liaison.php) et renvoie les exercices qu'elle contient."""
    soup = BeautifulSoup(html, "html.parser")
    seen: set[int] = set()
    exercises: list[Exercise] = []
    for link in soup.find_all("a", href=re.compile(r"voir2\.php\?id=\d+")):
        ex_id = int(re.search(r"id=(\d+)", link["href"]).group(1))
        row = link.find_parent("tr")
        if ex_id in seen or row is None:
            continue
        cells = row.find_all("td", recursive=False)
        if len(cells) < 6:
            continue
        seen.add(ex_id)
        exercises.append(
            Exercise(
                id=ex_id,
                title=link.get_text(" ", strip=True),
                stars=max(1, len(cells[2].find_all("img", src=re.compile("etoile")))),
                is_lesson="*COURS*" in cells[1].get_text(),
                average=_percent(cells[5].get_text()),
                my_score=_percent(cells[6].get_text()) if len(cells) > 6 else None,
            )
        )
    return exercises


def select(
    exercises: list[Exercise],
    count: int,
    stars: tuple[int, ...] = (1, 2, 3),
    exclude_ids: set[int] = frozenset(),
    exclude_words: tuple[str, ...] = (),
    seed: int | None = None,
) -> list[Exercise]:
    """Choisit `count` exercices variés, sans exercice déjà fait.

    Les niveaux demandés sont répartis à parts égales, et à chaque niveau on fait
    tourner les catégories, pour ne pas enchaîner 20 exercices de vocabulaire.
    La liste peut être plus courte que `count` s'il n'y a pas assez de candidats.
    """
    rng = random.Random(seed)
    banned = tuple(_plain(w).strip() for w in exclude_words if w.strip())
    pool = [
        e for e in exercises
        if e.stars in stars
        and e.id not in exclude_ids
        and e.my_score is None
        and not any(w in _plain(e.title) for w in banned)  # sous-chaîne : « couleur » exclut « couleurs »
    ]
    rng.shuffle(pool)

    # buckets[niveau][catégorie] = exercices restants
    buckets: dict[int, dict[str, list[Exercise]]] = {s: {c: [] for c in CATEGORIES} for s in stars}
    for e in pool:
        buckets[e.stars][e.category].append(e)

    # chaque niveau commence sa rotation à une catégorie différente
    cursors = {s: i for i, s in enumerate(stars)}
    chosen: list[Exercise] = []
    level_cycle = list(stars)
    i = 0
    while len(chosen) < count and any(any(b.values()) for b in buckets.values()):
        level = level_cycle[i % len(level_cycle)]
        i += 1
        cats = buckets[level]
        if not any(cats.values()):
            continue
        # catégorie suivante, dans l'ordre tournant, qui a encore des exercices
        for _ in range(len(CATEGORIES)):
            cat = CATEGORIES[cursors[level] % len(CATEGORIES)]
            cursors[level] += 1
            if cats[cat]:
                chosen.append(cats[cat].pop())
                break
    return chosen
