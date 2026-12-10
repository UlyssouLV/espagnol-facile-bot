import random
from collections import Counter

from ef_bot.answers import Field, correct_value, plan
from ef_bot.catalog import Exercise, categorize, parse_list, select

# Ligne réelle de liaison.php (raccourcie), avec un exercice déjà fait en 2e ligne.
LIST_HTML = """
<table>
<tr> <td><CENTER>1</CENTER></td>
<td><B><A HREF=/cgi2/myexam/voir2.php?id=34279 onMouseover="x">Compl&eacute;ment direct</A>
 <FONT COLOR=#3594A5>*COURS*</FONT COLOR></td>
<td><IMG SRC=//www.anglaisfacile.com/etoile.gif><IMG SRC=//www.anglaisfacile.com/etoile.gif></td>
<td>hidalgo</td> <td><FONT COLOR=BLUE>21 754</FONT COLOR></td>
<td><FONT COLOR=green>65.5% (13.1/20)</FONT COLOR></td>
<TD><A HREF=/correspondants/why.php>Club</A></TD></tr>
<tr> <td>2</td>
<td><B><A HREF=/cgi2/myexam/voir2.php?id=13808>Vocabulaire : couleurs (1)</A></td>
<td><IMG SRC=//www.anglaisfacile.com/etoile.gif></td>
<td>anonyme</td> <td>10 493</td> <td>88% (17.6/20)</td> <td>95%</td></tr>
</table>
"""


def test_parse_list_reads_rows():
    first, second = parse_list(LIST_HTML)
    assert (first.id, first.title, first.stars, first.is_lesson) == (34279, "Complément direct", 2, True)
    assert first.average == 65.5 and first.my_score is None
    assert (second.id, second.stars, second.my_score) == (13808, 1, 95.0)


def test_categorize():
    assert categorize("Impératif affirmatif - verbes 3ème groupe") == "Conjugaison"
    assert categorize("Dictée mots avec R") == "Dictée"
    assert categorize("Pronoms relatifs : que, quien") == "Grammaire"
    assert categorize("Biographie: Paco de Lucía") == "Compréhension"
    assert categorize("Vocabulaire : routine quotidienne") == "Vocabulaire"
    assert categorize("Visite chez le médecin") == "Divers"


def _ex(i, title, stars, my_score=None):
    return Exercise(i, title, stars, False, None, my_score)


def test_select_mixes_levels_and_categories_and_skips_done():
    titles = ["Vocabulaire : x", "Dictée y", "Pronoms z", "Verbes w", "Biographie v", "Divers u"]
    pool = [_ex(i, titles[i % 6], 1 + i % 3) for i in range(300)]
    pool.append(_ex(999, "Verbes déjà fait", 1, my_score=80))
    chosen = select(pool, 30, seed=1, exclude_ids={0, 1, 2}, exclude_words=("couleur",))
    assert len(chosen) == 30
    assert len({e.id for e in chosen}) == 30
    assert not {0, 1, 2, 999} & {e.id for e in chosen}
    assert set(Counter(e.stars for e in chosen).values()) == {10}
    assert max(Counter(e.category for e in chosen).values()) <= 6


def test_select_excludes_words_and_levels():
    pool = [_ex(1, "Vocabulaire : couleurs (1)", 1), _ex(2, "Les Couleurs", 2), _ex(3, "Verbes", 3)]
    assert [e.id for e in select(pool, 5, stars=(1, 2, 3), exclude_words=("couleur",))] == [3]
    assert select(pool, 5, stars=(1,)) == [pool[0]]


def test_correct_value_handles_alternatives_and_select_options():
    assert correct_value(Field("p1", "text", "quien§la que§la cual")) == "quien"
    sel = Field("p1", "select", "marrón ", ["amarillo", "marrón", ""])
    assert correct_value(sel) == "marrón"


def test_plan_respects_accuracy():
    fields = [Field(f"p{i}", "select", "a", ["a", "b", "c", ""]) for i in range(20)]
    values, n_wrong = plan(fields, 0.9, random.Random(0))
    assert n_wrong == 2
    assert sum(v != "a" for v in values.values()) == 2
    values, n_wrong = plan(fields, 1.0, random.Random(0))
    assert n_wrong == 0 and set(values.values()) == {"a"}
