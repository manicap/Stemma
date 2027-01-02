"""Jednotný identifikační text osoby (římské pořadí a rok narození).

Údaje pocházejí výhradně z actor-aware odvozených faktů, takže skrytý rok
narození se do textu nikdy nedostane.
"""

import re

__all__ = ("person_identity_label", "person_identity_suffix")

NO_BIRTH_DATE_TEXT = "(bez data narození)"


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
    birth_text = facts.birth_text
    years = (
        re.findall(r"\d+", birth_text.split("–")[0]) if birth_text else []
    )
    if years:
        qualifier = re.match(r"(?:(?:asi|před|po|od|do) )+", birth_text)
        prefix = qualifier.group() if qualifier else ""
        parts.append(f"(nar. {prefix}{years[-1]})")
    elif roman:
        parts.append(NO_BIRTH_DATE_TEXT)
    return f" {' '.join(parts)}" if parts else ""


def person_identity_label(name: str, facts) -> str:
    return f"{name}{person_identity_suffix(facts)}"
