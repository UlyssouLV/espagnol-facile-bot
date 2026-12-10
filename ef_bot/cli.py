"""Assistant interactif : pose les questions, se connecte, choisit les exercices et les lance."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import webbrowser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import questionary
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import browser, catalog, runner

console = Console()


@dataclass
class Settings:
    use_account: bool
    login_mode: str  # "session", "identifiants", "manuel" ou "aucun"
    username: str
    password: str
    count: int
    stars: tuple[int, ...]
    exclude_words: tuple[str, ...]
    accuracy: float
    headless: bool
    delay: tuple[float, float]


def _ask(question):
    """Pose une question ; Ctrl+C quitte proprement.

    Quand le navigateur est ouvert, Playwright occupe la boucle asyncio du fil principal
    et questionary ne peut pas y démarrer la sienne : on pose alors la question dans un
    fil à part.
    """
    try:
        asyncio.get_running_loop()
        loop_busy = True
    except RuntimeError:
        loop_busy = False
    if loop_busy:
        with ThreadPoolExecutor(max_workers=1) as pool:
            answer = pool.submit(question.ask).result()
    else:
        answer = question.ask()
    if answer is None:
        console.print("\nAnnulé.")
        sys.exit(1)
    return answer


def _int_between(lo: int, hi: int):
    return lambda v: (v.isdigit() and lo <= int(v) <= hi) or f"Un nombre entre {lo} et {hi}."


def _parse_delay(text: str) -> tuple[float, float] | None:
    try:
        lo, hi = (float(x) for x in text.replace(" ", "").split("-"))
    except ValueError:
        return None
    return (lo, hi) if 0 <= lo <= hi else None


def ask_settings() -> Settings:
    console.print(
        Panel.fit(
            "[bold]Espagnol Facile — exercices automatiques[/]\n\n"
            "Le programme choisit des exercices variés sur espagnolfacile.com,\n"
            "lit la correction cachée dans la page et envoie les réponses.\n\n"
            "[dim]Les conditions d'utilisation du site n'autorisent que l'accès par son interface :\n"
            "à utiliser avec modération, à tes risques pour ton compte.[/]",
            border_style="yellow",
        )
    )

    has_account = _ask(questionary.select(
        "As-tu un compte Espagnol Facile ?",
        choices=[
            questionary.Choice("Oui", "oui"),
            questionary.Choice("Non, je veux en créer un (ouvre la page d'inscription)", "creer"),
            questionary.Choice("Non, continuer sans compte (les notes ne seront pas enregistrées)", "non"),
        ],
    ))
    if has_account == "creer":
        webbrowser.open(browser.SIGNUP_URL)
        _ask(questionary.press_any_key_to_continue(
            "Crée ton compte dans le navigateur, puis appuie sur une touche pour continuer…"))
        has_account = "oui"

    login_mode, username, password = "aucun", "", ""
    if has_account == "oui":
        choices = []
        if browser.SESSION_FILE.exists():
            choices.append(questionary.Choice("Réutiliser la session enregistrée la dernière fois", "session"))
        choices += [
            questionary.Choice("Saisir mon identifiant et mon mot de passe ici", "identifiants"),
            questionary.Choice("Me connecter moi-même dans la fenêtre du navigateur", "manuel"),
        ]
        login_mode = _ask(questionary.select("Es-tu déjà connecté ? Comment veux-tu te connecter ?", choices=choices))
        if login_mode == "identifiants":
            username = _ask(questionary.text(
                "Nom d'utilisateur ou e-mail :", default=os.getenv("EF_USERNAME", "")))
            env_pass = os.getenv("EF_PASSWORD", "")
            password = env_pass if env_pass and _ask(questionary.confirm(
                "Utiliser le mot de passe du fichier .env ?", default=True)) else _ask(
                questionary.password("Mot de passe (non enregistré) :"))

    count = int(_ask(questionary.text(
        "Combien d'exercices faire ?", default="50", validate=_int_between(1, 300))))

    stars = _ask(questionary.checkbox(
        "Quels niveaux de difficulté ? (espace pour cocher)",
        choices=[
            questionary.Choice("★ facile", 1, checked=True),
            questionary.Choice("★★ moyen", 2, checked=True),
            questionary.Choice("★★★ difficile", 3, checked=True),
        ],
        validate=lambda c: bool(c) or "Coche au moins un niveau.",
    ))

    exclude = _ask(questionary.text(
        "Mots à exclure des titres, séparés par des virgules (vide = aucun) :", default="couleur"))

    accuracy = int(_ask(questionary.text(
        "Pourcentage de bonnes réponses visé ? (100 = tout juste)", default="100",
        validate=_int_between(0, 100))))

    show = _ask(questionary.confirm("Afficher le navigateur pendant l'exécution ?", default=True))

    delay = _parse_delay(_ask(questionary.text(
        "Pause entre deux exercices, en secondes (min-max) :", default="4-9",
        validate=lambda v: _parse_delay(v) is not None or "Format attendu : 4-9")))

    return Settings(
        use_account=has_account == "oui",
        login_mode=login_mode,
        username=username,
        password=password,
        count=count,
        stars=tuple(sorted(stars)),
        exclude_words=tuple(w.strip() for w in exclude.split(",") if w.strip()),
        accuracy=accuracy / 100,
        headless=not show and login_mode != "manuel",
        delay=delay,
    )


def show_plan(chosen: list[catalog.Exercise]) -> None:
    table = Table(title=f"{len(chosen)} exercices prévus", show_lines=False)
    table.add_column("#", justify="right")
    table.add_column("Titre")
    table.add_column("Niveau")
    table.add_column("Catégorie")
    table.add_column("Moyenne", justify="right")
    for i, e in enumerate(chosen, 1):
        table.add_row(str(i), e.title[:60], "★" * e.stars, e.category,
                      f"{e.average:.0f} %" if e.average is not None else "")
    console.print(table)
    cats = Counter(e.category for e in chosen)
    console.print("Répartition : " + ", ".join(f"{c} {n}" for c, n in cats.most_common()))


def show_summary(outcomes: list[runner.Outcome], report) -> None:
    ok = [o for o in outcomes if o.status == "ok"]
    console.print()
    if ok:
        avg = sum(o.percent for o in ok) / len(ok)
        saved = sum(o.saved for o in ok)
        console.print(f"[bold green]{len(ok)} exercices faits[/], moyenne {avg:.1f} %, "
                      f"{saved} notes enregistrées dans le compte.")
    skipped = sum(o.status == "ignoré" for o in outcomes)
    errors = sum(o.status == "erreur" for o in outcomes)
    if skipped or errors:
        console.print(f"{skipped} ignorés, {errors} en erreur.")
    console.print(f"Détail : [cyan]{report}[/]")


def connect(page, context, s: Settings) -> bool:
    """Connecte la session selon le mode choisi. Renvoie True si l'on est connecté."""
    if s.login_mode == "aucun":
        return False
    if s.login_mode == "session" and browser.is_logged_in(page):
        console.print("[green]Session enregistrée valide.[/]")
        return True
    if s.login_mode == "session":
        if s.headless:
            console.print("[red]La session enregistrée a expiré.[/] Relance en affichant le navigateur.")
            return False
        console.print("[yellow]La session enregistrée a expiré.[/] Connecte-toi dans la fenêtre.")
        s.login_mode = "manuel"

    if s.login_mode == "identifiants":
        with console.status("Connexion…"):
            browser.login_with_credentials(page, s.username, s.password)
    else:
        page.goto(browser.LOGIN_URL)
        browser.dismiss_cookie_banner(page)
        _ask(questionary.press_any_key_to_continue(
            "Connecte-toi dans la fenêtre du navigateur, puis appuie sur une touche ici…"))

    if browser.is_logged_in(page):
        browser.save_session(context)
        console.print("[green]Connecté. Session enregistrée pour la prochaine fois.[/]")
        return True
    console.print("[red]La connexion a échoué.[/]")
    return False


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ef-bot", description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="montrer les exercices choisis sans rien envoyer au site")
    args = parser.parse_args(argv)

    load_dotenv()
    s = ask_settings()

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=s.headless)
        state = str(browser.SESSION_FILE) if s.login_mode == "session" else None
        context = b.new_context(storage_state=state, locale="fr-FR")
        page = context.new_page()
        try:
            logged_in = connect(page, context, s)
            if s.use_account and not logged_in and not _ask(questionary.confirm(
                    "Continuer sans être connecté (les notes ne seront pas enregistrées) ?", default=False)):
                return

            with console.status("Lecture du catalogue d'exercices…"):
                exercises = catalog.parse_list(browser.fetch_html(context, catalog.TOP_LIST_URL))
            console.print(f"{len(exercises)} exercices trouvés dans le catalogue.")

            exclude_ids = runner.load_history()
            # On en prend le double : certains exercices seront ignorés (type non pris en charge).
            candidates = catalog.select(exercises, s.count * 2, s.stars, exclude_ids, s.exclude_words)
            if len(candidates) < s.count:
                console.print(f"[yellow]Seulement {len(candidates)} exercices correspondent aux critères.[/]")
            show_plan(candidates[: s.count])

            if args.dry_run:
                console.print("[dim]--dry-run : rien n'a été envoyé.[/]")
                return
            if not _ask(questionary.confirm("Lancer ?", default=True)):
                return

            outcomes = runner.run(page, candidates, s.count, s.accuracy, s.delay, console)
            show_summary(outcomes, runner.write_report(outcomes))
        finally:
            context.close()
            b.close()


if __name__ == "__main__":
    main()
