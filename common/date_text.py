"""Převod mezi textem data a jeho strukturovanou hodnotou.

Modul nezná formuláře ani databázi. ``parse_partial_date`` nikdy nehádá:
co nerozpozná jednoznačně, odmítne s vysvětlením. ``format_partial_date`` je
jediný zápis data v aplikaci a jeho výsledek lze vždy rozpoznat zpět na
stejnou hodnotu.
"""

import re
import unicodedata

from django.core.exceptions import ValidationError

from .choices import DatePrecision, DateQualifier
from .partial_dates import PartialDateValue, validate_partial_date

__all__ = (
    "describe_partial_date",
    "format_partial_date",
    "format_record_date",
    "parse_partial_date",
    "partial_date_value",
)

_MONTHS = (
    ("leden", "ledna"),
    ("únor", "února"),
    ("březen", "března"),
    ("duben", "dubna"),
    ("květen", "května"),
    ("červen", "června"),
    ("červenec", "července"),
    ("srpen", "srpna"),
    ("září", "září"),
    ("říjen", "října"),
    ("listopad", "listopadu"),
    ("prosinec", "prosince"),
)
_QUALIFIER_TEXT = {
    DateQualifier.NONE: "",
    DateQualifier.APPROXIMATE: "asi ",
    DateQualifier.BEFORE: "před ",
    DateQualifier.AFTER: "po ",
}

_UNRECOGNIZED = (
    "Tomuto datu Stemma nerozumí. Zadejte například 1872, 3/1872, "
    "12. 3. 1872 nebo asi 1872. Slovní údaj napište do pole Původní zápis "
    "v prameni."
)
_SHORT_YEAR = "Rok zapište čtyřmi číslicemi, například 1872."
_SHORT_RANGE = (
    "Oba roky období zapište čtyřmi číslicemi, například 1872–1875."
)
_QUESTION_MARK = "Nejistý údaj zapište slovem, například asi 1870."
_RANGE_QUALIFIER = (
    "Slova před a po nelze použít u období. Zadejte například 1924–1980, "
    "od 1924 nebo do 1980."
)
_TWO_QUALIFIERS = (
    "Použijte jen jedno upřesnění, například asi 1872 nebo před 1872."
)
_INNER_APPROXIMATE = (
    "Přibližné období zapište s jedním slovem na začátku, například "
    "asi 1924–1980 nebo asi od 1924."
)


def _error(message: str, code: str) -> ValidationError:
    return ValidationError(message, code=code)


def _normalize(text: str) -> str:
    """Malá písmena bez diakritiky, jednotná pomlčka a jednoduché mezery."""

    decomposed = unicodedata.normalize("NFD", str(text or ""))
    plain = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    ).casefold()
    plain = re.sub("[\u2010-\u2015\u2212]", "-", plain)
    return " ".join(plain.split())


_MONTH_NUMBERS = {
    _normalize(name): number
    for number, names in enumerate(_MONTHS, start=1)
    for name in names
}
_MONTH = "|".join(sorted(_MONTH_NUMBERS, key=len, reverse=True))
# Nepovinné slovo „rok“ je jen výplň: „od roku 1990“, „kolem r. 1872“.
_YEAR_WORD = r"(?:(?:roku|roce|rokem|rok|r\.) ?)?"
_POINT_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        rf"{_YEAR_WORD}(?P<y>[0-9]{{2,4}})",
        r"(?P<m>[0-9]{1,2}) ?/ ?(?P<y>[0-9]{2,4})",
        r"(?P<m>[0-9]{1,2})\. ?(?P<y>[0-9]{2,4})",
        rf"(?P<name>{_MONTH}) (?P<y>[0-9]{{2,4}})",
        r"(?P<d>[0-9]{1,2})\. ?(?P<m>[0-9]{1,2})\. ?(?P<y>[0-9]{2,4})",
        r"(?P<d>[0-9]{1,2}) ?/ ?(?P<m>[0-9]{1,2}) ?/ ?(?P<y>[0-9]{2,4})",
        rf"(?P<d>[0-9]{{1,2}})\. ?(?P<name>{_MONTH}) (?P<y>[0-9]{{2,4}})",
        r"(?P<y>[0-9]{4})-(?P<m>[0-9]{2})-(?P<d>[0-9]{2})",
    )
)
_QUALIFIER_PATTERN = re.compile(
    r"(?:(?P<approximate>(?:asi|cca|kolem|okolo|priblizne)\b\.?|~)"
    r"|(?P<before>pred\b)|(?P<after>po\b)) ?"
)
_ISO_DATE = re.compile(r"(?<![0-9])[0-9]{4}-[0-9]{2}-[0-9]{2}(?![0-9])")
_APPROXIMATE_WORD = re.compile(r"(?:\b(?:asi|cca|kolem|okolo|priblizne)\b|~)")

_Point = tuple[int, int | None, int | None]


def _parse_point(text: str) -> _Point:
    """Jedno datum: rok, měsíc a rok, nebo den, měsíc a rok."""

    for pattern in _POINT_PATTERNS:
        match = pattern.fullmatch(text)
        if match is None:
            continue
        values = match.groupdict()
        if len(values["y"]) != 4:
            raise _error(_SHORT_YEAR, "date_short_year")
        month = values.get("m")
        if values.get("name"):
            month = _MONTH_NUMBERS[values["name"]]
        day = values.get("d")
        return (
            int(values["y"]),
            int(month) if month is not None else None,
            int(day) if day is not None else None,
        )
    raise _error(_UNRECOGNIZED, "date_unrecognized")


def _reject_ambiguous(text: str) -> None:
    """Zápisy, které mají víc možných významů."""

    if "?" in text:
        raise _error(_QUESTION_MARK, "date_question_mark")
    match = re.fullmatch(r"(?P<y>[0-9]{4}) ?- ?(?P<rest>[0-9]{1,3})", text)
    if match is None:
        return
    month = int(match["rest"])
    if 1 <= month <= 12:
        raise _error(
            f"Zápis může znamenat měsíc i období. Měsíc zadejte jako "
            f"{month}/{match['y']}, období s oběma celými roky, například "
            "1872–1912.",
            "date_ambiguous",
        )
    raise _error(_SHORT_RANGE, "date_short_range")


def _split_range(text: str) -> tuple[str, str] | None:
    """Začátek a konec období; prázdný text znamená neuvedený konec."""

    match = re.fullmatch(r"od (?P<start>.+?) do (?P<end>.+)", text)
    if match is None:
        match = re.fullmatch(r"mezi (?P<start>.+?) a (?P<end>.+)", text)
    if match is not None:
        return match["start"], match["end"]
    match = re.fullmatch(r"od (?P<start>.+?)(?: ?-? ?dosud)?", text)
    if match is not None:
        return match["start"], ""
    match = re.fullmatch(r"do (?P<end>.+)", text)
    if match is not None:
        return "", match["end"]
    match = re.fullmatch(r"(?P<start>.+?) az (?P<end>.+)", text)
    if match is not None:
        return match["start"], match["end"]
    # Spojovníky uvnitř 1872-03-12 období nedělí.
    masked = _ISO_DATE.sub(lambda item: "0" * len(item.group()), text)
    if masked.count("-") != 1:
        return None
    position = masked.index("-")
    start, end = text[:position].strip(), text[position + 1 :].strip()
    if not start and not end:
        return None
    return start, "" if start and end == "dosud" else end


def _validated(value: PartialDateValue) -> PartialDateValue:
    """Pravidla data drží ``validate_partial_date``; tady jen srozumitelně."""

    try:
        validate_partial_date(value)
    except ValidationError as error:
        codes = {
            item.code for items in error.error_dict.values() for item in items
        }
        if "range_end_before_start" in codes:
            raise _error(
                "Konec období je před začátkem. Zadejte nejdřív začátek, "
                "například 1924–1980.",
                "range_end_before_start",
            ) from error
        if "invalid_month" in codes:
            raise _error(
                "Takový měsíc neexistuje. Datum zadejte v pořadí den, měsíc, "
                "rok, například 12. 3. 1872.",
                "invalid_month",
            ) from error
        if "invalid_date" in codes:
            raise _error(
                "Takový den v zadaném měsíci neexistuje. Datum zadejte "
                "v pořadí den, měsíc, rok, například 12. 3. 1872.",
                "invalid_date",
            ) from error
        raise ValidationError(
            [item for items in error.error_dict.values() for item in items]
        ) from error
    return value


def parse_partial_date(text: str) -> PartialDateValue:
    """Rozpoznej datum, nebo vyvolej ``ValidationError`` s radou."""

    source = _normalize(text)
    if source in ("", "nezname"):
        return PartialDateValue(DatePrecision.UNKNOWN, DateQualifier.NONE)
    _reject_ambiguous(source)

    qualifier = DateQualifier.NONE
    match = _QUALIFIER_PATTERN.match(source)
    if match is not None:
        qualifier = {
            "approximate": DateQualifier.APPROXIMATE,
            "before": DateQualifier.BEFORE,
            "after": DateQualifier.AFTER,
        }[match.lastgroup]
        source = source[match.end() :]
        if _QUALIFIER_PATTERN.match(source):
            raise _error(_TWO_QUALIFIERS, "date_two_qualifiers")
        _reject_ambiguous(source)

    boundaries = _split_range(source)
    if boundaries is None:
        year, month, day = _parse_point(source)
        precision = (
            DatePrecision.EXACT
            if day is not None
            else DatePrecision.MONTH
            if month is not None
            else DatePrecision.YEAR
        )
        return _validated(
            PartialDateValue(
                precision,
                qualifier,
                start_year=year,
                start_month=month,
                start_day=day,
            )
        )

    if qualifier in (DateQualifier.BEFORE, DateQualifier.AFTER):
        raise _error(_RANGE_QUALIFIER, "date_range_qualifier")
    if any(_APPROXIMATE_WORD.search(item) for item in boundaries):
        raise _error(_INNER_APPROXIMATE, "date_inner_qualifier")
    if any(re.match(r"(?:pred|po)\b", item) for item in boundaries):
        raise _error(_RANGE_QUALIFIER, "date_range_qualifier")
    start, end = (
        _parse_point(item) if item else (None, None, None)
        for item in boundaries
    )
    return _validated(
        PartialDateValue(DatePrecision.RANGE, qualifier, *start, *end)
    )


def partial_date_value(record: object) -> PartialDateValue:
    """Strukturované datum záznamu s poli ``PartialDateModel``."""

    return PartialDateValue(
        *(getattr(record, name) for name in PartialDateValue.__slots__)
    )


def _format_point(
    year: int | None,
    month: int | None,
    day: int | None,
) -> str:
    if year is None:
        return ""
    if month is None:
        return f"{year:04d}"
    if day is None:
        return f"{month}/{year:04d}"
    return f"{day}. {month}. {year:04d}"


def format_partial_date(record: object) -> str:
    """Datum záznamu nebo ``PartialDateValue``; neznámé je prázdný text."""

    if record is None or record.date_precision == DatePrecision.UNKNOWN:
        return ""
    start = _format_point(
        record.start_year, record.start_month, record.start_day
    )
    text = start
    if record.date_precision == DatePrecision.RANGE:
        end = _format_point(record.end_year, record.end_month, record.end_day)
        if start and end:
            text = f"{start}–{end}"
        elif start:
            text = f"od {start}"
        elif end:
            text = f"do {end}"
    if not text:
        return ""
    return f"{_QUALIFIER_TEXT.get(record.date_qualifier, '')}{text}"


def format_record_date(record: object, unknown: str = "") -> str:
    """Datum pro zobrazení; původní zápis jen místo chybějícího data."""

    return (
        format_partial_date(record)
        or str(record.original_date_text or "").strip()
        or unknown
    )


def _describe_point(
    year: int,
    month: int | None,
    day: int | None,
    *,
    genitive: bool = False,
) -> str:
    if month is None:
        return f"roku {year}" if genitive else str(year)
    name = _MONTHS[month - 1][1 if genitive or day is not None else 0]
    return f"{day}. {name} {year}" if day is not None else f"{name} {year}"


def describe_partial_date(value: PartialDateValue) -> str:
    """Slovní potvrzení, jak Stemma zadanému datu rozuměla."""

    if value.date_precision == DatePrecision.UNKNOWN:
        return "datum neuvedeno"
    approximate = (
        "přibližně "
        if value.date_qualifier == DateQualifier.APPROXIMATE
        else ""
    )
    start = (value.start_year, value.start_month, value.start_day)
    end = (value.end_year, value.end_month, value.end_day)
    if value.date_precision == DatePrecision.RANGE:
        parts = []
        if value.start_year is not None:
            parts.append(f"od {_describe_point(*start, genitive=True)}")
        if value.end_year is not None:
            parts.append(f"do {_describe_point(*end, genitive=True)}")
        text = approximate + " ".join(parts)
        if value.end_year is None:
            return f"{text}, konec neuveden"
        if value.start_year is None:
            return f"{text}, začátek neuveden"
        return text
    text = _describe_point(*start)
    if value.date_qualifier in (DateQualifier.BEFORE, DateQualifier.AFTER):
        before = value.date_qualifier == DateQualifier.BEFORE
        unit = {
            DatePrecision.YEAR: ("rokem", "roce"),
            DatePrecision.MONTH: ("měsícem", "měsíci"),
            DatePrecision.EXACT: ("datem", "datu"),
        }[value.date_precision][0 if before else 1]
        return f"{'před' if before else 'po'} {unit} {text}"
    return approximate + text
