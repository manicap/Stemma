"""Jednotný identifikační text osoby (římské pořadí a rok narození).

Údaje pocházejí výhradně z actor-aware odvozených faktů, takže skrytý rok
narození se do textu nikdy nedostane.
"""

import re

__all__ = (
    "life_years_text",
    "person_identity_label",
    "person_identity_suffix",
)

NO_BIRTH_DATE_TEXT = "(bez data narození)"


def _year_text(text: str | None) -> str:
    """Rok z textu data i s upřesněním: „asi 12. 3. 1872“ → „asi 1872“."""

    years = re.findall(r"\d+", text.split("–")[0]) if text else []
    if not years:
        return ""
    qualifier = re.match(r"(?:(?:asi|před|po|od|do) )+", text)
    return f"{qualifier.group() if qualifier else ''}{years[-1]}"


def life_years_text(facts) -> str:
    """Roky života: „1900–1980“, „* 1952“, „† 1980“ nebo prázdný text.

    Jmenovec bez viditelného narození má i tady „(bez data narození)“.
    """

    if facts is None:
        return ""
    birth = _year_text(facts.birth_text)
    death = _year_text(facts.death_text)
    if birth and death:
        return f"{birth}–{death}"
    if birth:
        return f"* {birth}"
    parts = [NO_BIRTH_DATE_TEXT] if facts.roman_suffix else []
    if death:
        parts.append(f"† {death}")
    return " ".join(parts)


def person_identity_suffix(facts) -> str:
    """Vrať text za jménem: „ II. (nar. 1950)“, případně prázdný řetězec.

    Jmenovec (osoba s římským pořadím) bez viditelného roku narození dostane
    „(bez data narození)“, protože pořadí pak nevypovídá o věku; text je
    stejný pro skrytý i chybějící rok.
    """

    if facts is None:
        return ""
    roman = facts.roman_suffix
    parts = [roman] if roman else []
    birth_year = _year_text(facts.birth_text)
    if birth_year:
        parts.append(f"(nar. {birth_year})")
    elif roman:
        parts.append(NO_BIRTH_DATE_TEXT)
    return f" {' '.join(parts)}" if parts else ""


def person_identity_label(name: str, facts) -> str:
    return f"{name}{person_identity_suffix(facts)}"
