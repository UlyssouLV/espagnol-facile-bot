"""Tout ce qui touche au navigateur : connexion, bannière cookies, remplissage et envoi d'un exercice."""

from __future__ import annotations

import re
import weakref
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import BrowserContext, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .answers import Field
from .catalog import BASE_URL

LOGIN_URL = f"{BASE_URL}/login.php"
SIGNUP_URL = f"{BASE_URL}/correspondants/eclair.php"
# Exercice servant à vérifier la connexion : le site y affiche un message quand on n'est pas connecté.
CHECK_URL = f"{BASE_URL}/cgi2/myexam/voir2.php?id=13808"
NOT_LOGGED_TEXT = "Merci de vous connecter à votre compte pour sauvegarder"

SESSION_FILE = Path(".session/state.json")

_READ_FIELDS_JS = """
() => {
  const form = document.forms['form2'];
  if (!form) return null;
  const out = [];
  for (const hidden of form.querySelectorAll('input[type=hidden]')) {
    const m = hidden.name.match(/^r(\\d+)$/);
    if (!m) continue;
    const input = form.elements['p' + m[1]];
    if (!input || !input.tagName) continue;
    const kind = input.tagName === 'SELECT' ? 'select'
               : input.tagName === 'TEXTAREA' ? 'textarea' : 'text';
    out.push({
      name: input.name,
      kind,
      answer: hidden.value,
      options: kind === 'select' ? [...input.options].map(o => o.value) : [],
    });
  }
  return out;
}
"""

# On écrit directement la valeur : certains champs sont en lecture seule (phrases à
# reconstituer en cliquant sur des mots) ou limités en longueur.
_FILL_JS = """
(values) => {
  const form = document.forms['form2'];
  for (const [name, value] of Object.entries(values)) {
    const input = form.elements[name];
    input.value = value;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }
}
"""

_SCORE_RE = re.compile(r"Votre note\s*:\s*(\d+(?:[.,]\d+)?)\s*%\s*\((\d+(?:[.,]\d+)?)\s*/\s*20\)")


@dataclass
class Result:
    percent: float
    out_of_20: float
    saved: bool  # le site a-t-il enregistré la note dans le compte ?


_banner_done: "weakref.WeakSet[BrowserContext]" = weakref.WeakSet()
_BANNER_BUTTON = re.compile(r"continuer sans accepter|tout refuser|tout accepter", re.I)


def dismiss_cookie_banner(page: Page, wait_ms: int = 6000) -> None:
    """Ferme la bannière cookies (en refusant) la première fois qu'elle apparaît.

    Elle s'affiche quelques secondes après le chargement et bloque les clics tant
    qu'elle est ouverte. Une fois fermée, le choix est gardé en cookie : on ne la
    cherche plus pour ce navigateur.
    """
    if page.context in _banner_done:
        return
    button = page.get_by_role("button", name=_BANNER_BUTTON)
    refuse = page.get_by_role("button", name=re.compile("continuer sans accepter|tout refuser", re.I))
    try:
        button.first.wait_for(state="visible", timeout=wait_ms)
    except PlaywrightTimeout:
        return  # pas de bannière (déjà acceptée, ou le site l'a retirée)
    (refuse.first if refuse.count() else button.first).click(timeout=3000)
    _banner_done.add(page.context)


def is_logged_in(page: Page) -> bool:
    page.goto(CHECK_URL, wait_until="domcontentloaded")
    dismiss_cookie_banner(page)
    return NOT_LOGGED_TEXT not in page.inner_text("body")


def login_with_credentials(page: Page, username: str, password: str) -> None:
    page.goto(LOGIN_URL, wait_until="domcontentloaded")
    dismiss_cookie_banner(page)
    page.fill("#name", username)
    page.fill("#password", password)
    page.check("input[name=reco]")  # « Connexion automatique » : garde la session 30 jours
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.click("form[name=form1] input[type=submit]")


def save_session(context: BrowserContext) -> None:
    SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    context.storage_state(path=str(SESSION_FILE))


def fetch_html(context: BrowserContext, url: str) -> str:
    """Télécharge une page avec les cookies de la session (le site est encodé en Windows-1252)."""
    body = context.request.get(url).body()
    return body.decode("cp1252", errors="replace")


def read_fields(page: Page) -> list[Field]:
    raw = page.evaluate(_READ_FIELDS_JS) or []
    return [Field(**f) for f in raw]


def fill_and_submit(page: Page, values: dict[str, str]) -> Result | None:
    page.evaluate(_FILL_JS, values)
    submit = page.locator("form[name=form2] input[type=submit][value^='CORRECTION']").first
    with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
        submit.click()
    text = page.inner_text("body")
    m = _SCORE_RE.search(text)
    if not m:
        return None
    return Result(
        percent=float(m.group(1).replace(",", ".")),
        out_of_20=float(m.group(2).replace(",", ".")),
        saved="Connectez-vous à votre compte pour ajouter ce résultat" not in text,
    )
