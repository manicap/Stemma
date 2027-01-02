"""Rozpoznání data z textu a zpět."""

from itertools import product

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .choices import DatePrecision as P
from .choices import DateQualifier as Q
from .date_text import (
    describe_partial_date,
    format_partial_date,
    parse_partial_date,
)
from .partial_dates import (
    PartialDateValue,
    derive_sort_dates,
    validate_partial_date,
)


def value(precision, qualifier=Q.NONE, start=(), end=()):
    start = (*start, None, None, None)[:3]
    end = (*end, None, None, None)[:3]
    return PartialDateValue(precision, qualifier, *start, *end)


class ParsePartialDateTests(SimpleTestCase):
    def assert_parses(self, expected, *texts):
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual(parse_partial_date(text), expected)

    def assert_rejected(self, code, *texts):
        for text in texts:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError) as caught:
                    parse_partial_date(text)
                self.assertEqual(caught.exception.error_list[0].code, code)

    def test_unknown(self):
        self.assert_parses(
            value(P.UNKNOWN), "", "   ", "neznámé", "NEZNAME", " Neznámé "
        )

    def test_year_month_and_day(self):
        self.assert_parses(
            value(P.YEAR, start=(1872,)), "1872", " 1872 ", "roku 1872"
        )
        self.assert_parses(
            value(P.MONTH, start=(1872, 3)),
            "3/1872",
            "3 / 1872",
            "3. 1872",
            "3.1872",
            "03/1872",
            "březen 1872",
            "BŘEZEN   1872",
            "brezen 1872",
            "března 1872",
            "března\u00a01872",
        )
        self.assert_parses(
            value(P.EXACT, start=(1872, 3, 12)),
            "12. 3. 1872",
            "12.3.1872",
            "12/3/1872",
            "12. března 1872",
            "12.března 1872",
            "12. BREZNA 1872",
            "1872-03-12",
        )

    def test_all_month_names(self):
        names = (
            "leden ledna únor února březen března duben dubna květen května "
            "červen června červenec července srpen srpna září září říjen "
            "října listopad listopadu prosinec prosince"
        ).split()
        for index, name in enumerate(names):
            self.assert_parses(
                value(P.MONTH, start=(1900, index // 2 + 1)), f"{name} 1900"
            )

    def test_qualifiers(self):
        self.assert_parses(
            value(P.YEAR, Q.APPROXIMATE, (1872,)),
            "asi 1872",
            "cca 1872",
            "cca. 1872",
            "kolem 1872",
            "kolem roku 1872",
            "okolo 1872",
            "přibližně 1872",
            "priblizne 1872",
            "~1872",
            "~ 1872",
        )
        self.assert_parses(
            value(P.YEAR, Q.BEFORE, (1872,)), "před 1872", "Pred 1872"
        )
        self.assert_parses(
            value(P.EXACT, Q.AFTER, (1872, 3, 12)), "po 12. 3. 1872"
        )

    def test_ranges(self):
        self.assert_parses(
            value(P.RANGE, start=(1924,), end=(1980,)),
            "1924–1980",
            "1924-1980",
            "1924 - 1980",
            "1924 — 1980",
            "1924 až 1980",
            "od 1924 do 1980",
            "od roku 1924 do roku 1980",
            "mezi 1924 a 1980",
        )
        self.assert_parses(
            value(P.RANGE, Q.APPROXIMATE, (1924,), (1980,)),
            "asi 1924–1980",
            "asi od 1924 do 1980",
        )
        self.assert_parses(
            value(P.RANGE, start=(1924, 3, 1), end=(1980, 5)),
            "1. 3. 1924 – 5/1980",
            "1924-03-01 - 5/1980",
            "od 1. března 1924 do května 1980",
        )
        self.assert_parses(
            value(P.RANGE, start=(1924, 3, 1), end=(1925, 4, 2)),
            "1924-03-01-1925-04-02",
        )

    def test_open_ranges(self):
        self.assert_parses(
            value(P.RANGE, start=(1990,)),
            "od 1990",
            "1990–",
            "1990 -",
            "od 1990 dosud",
            "1990–dosud",
        )
        self.assert_parses(
            value(P.RANGE, end=(1990,)), "do 1990", "–1990", "- 1990"
        )
        self.assert_parses(
            value(P.RANGE, Q.APPROXIMATE, (1990, 5)), "asi od 5/1990"
        )

    def test_ambiguous_is_rejected(self):
        self.assert_rejected(
            "date_short_year",
            "12. 3. 72",
            "72",
            "872",
            "3/72",
            "asi 72",
            "12. března 72",
            "od 72",
        )
        self.assert_rejected(
            "date_ambiguous", "1872-12", "1872–12", "1872 - 3", "asi 1872-12"
        )
        self.assert_rejected("date_short_range", "1872-75", "1872–75")
        self.assert_rejected(
            "date_question_mark", "1870?", "1870 ?", "? 1870", "asi 1870?"
        )

    def test_invalid_calendar_values(self):
        self.assert_rejected(
            "invalid_date", "31. 2. 1872", "29. 2. 1900", "0. 3. 1872"
        )
        self.assert_rejected(
            "invalid_month", "13/1872", "3. 13. 1872", "1872-13-01", "0/1872"
        )
        self.assert_rejected(
            "range_end_before_start", "1980–1924", "od 5/1924 do 3/1924"
        )
        self.assert_rejected("invalid_year", "0000")

    def test_qualifier_errors(self):
        self.assert_rejected(
            "date_range_qualifier",
            "před 1924–1980",
            "po 1924 - 1980",
            "před od 1924",
            "od 1924 do před 1980",
        )
        self.assert_rejected("date_two_qualifiers", "asi před 1872")
        self.assert_rejected(
            "date_inner_qualifier", "1924 - asi 1980", "od asi 1924"
        )

    def test_words_point_to_original_text(self):
        for text in (
            "počátek 19. století",
            "za války",
            "1872 nebo 1873",
            "1 872",
            "12 3 1872",
            "12.3/1872",
            "asi",
            "–",
            "od",
            "od 1990 do dosud",
            "1872 1873",
            "18722",
            "187²",
            "1924–1950–1980",
            "x" * 5000,
        ):
            with self.subTest(text=text[:20]):
                with self.assertRaises(ValidationError) as caught:
                    parse_partial_date(text)
                self.assertIn("Původní zápis", caught.exception.messages[0])


class FormatPartialDateTests(SimpleTestCase):
    def test_display_forms(self):
        cases = (
            ("12. 3. 1872", value(P.EXACT, start=(1872, 3, 12))),
            ("3/1872", value(P.MONTH, start=(1872, 3))),
            ("1872", value(P.YEAR, start=(1872,))),
            ("asi 1872", value(P.YEAR, Q.APPROXIMATE, (1872,))),
            ("před 1872", value(P.YEAR, Q.BEFORE, (1872,))),
            ("po 1872", value(P.YEAR, Q.AFTER, (1872,))),
            ("1924–1980", value(P.RANGE, start=(1924,), end=(1980,))),
            ("od 1990", value(P.RANGE, start=(1990,))),
            ("do 1990", value(P.RANGE, end=(1990,))),
            ("asi od 1990", value(P.RANGE, Q.APPROXIMATE, (1990,))),
            ("", value(P.UNKNOWN)),
        )
        for text, item in cases:
            with self.subTest(text=text):
                self.assertEqual(format_partial_date(item), text)

    def test_every_valid_combination_round_trips(self):
        """Předvyplněný text se musí rozpoznat na stejnou hodnotu."""

        points = [
            (None, None, None),
            (1, None, None),
            (987, 1, None),
            (1872, None, None),
            (1872, 3, None),
            (1872, 12, None),
            (1872, 2, 29),
            (1872, 12, 31),
            (9999, 12, 31),
        ]
        seen = set()
        for precision, qualifier, start, end in product(
            P.values, Q.values, points, points
        ):
            item = PartialDateValue(precision, qualifier, *start, *end)
            try:
                validate_partial_date(item)
            except ValidationError:
                continue
            seen.add((precision, qualifier))
            with self.subTest(item=item):
                self.assertEqual(
                    parse_partial_date(format_partial_date(item)), item
                )
        self.assertEqual(
            seen,
            {
                *product((P.EXACT, P.MONTH, P.YEAR), Q.values),
                (P.RANGE, Q.NONE),
                (P.RANGE, Q.APPROXIMATE),
                (P.UNKNOWN, Q.NONE),
            },
        )

    def test_description(self):
        cases = {
            "12. 3. 1872": "12. března 1872",
            "3/1872": "březen 1872",
            "cca 1870": "přibližně 1870",
            "od 1990": "od roku 1990, konec neuveden",
            "do 5/1990": "do května 1990, začátek neuveden",
            "1924–1980": "od roku 1924 do roku 1980",
            "asi 3/1924–1980": "přibližně od března 1924 do roku 1980",
            "před 1872": "před rokem 1872",
            "po 12. 3. 1872": "po datu 12. března 1872",
            "neznámé": "datum neuvedeno",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(
                    describe_partial_date(parse_partial_date(text)), expected
                )


class OpenRangeValidationTests(SimpleTestCase):
    def test_one_boundary_is_enough(self):
        for item in (
            value(P.RANGE, start=(1990,)),
            value(P.RANGE, end=(1990, 5)),
        ):
            validate_partial_date(item)

    def test_missing_boundary_stays_unknown(self):
        start, end = derive_sort_dates(value(P.RANGE, start=(1990,)))
        self.assertEqual((start.isoformat(), end), ("1990-01-01", None))
        start, end = derive_sort_dates(value(P.RANGE, end=(1990,)))
        self.assertEqual((start, end.isoformat()), (None, "1990-12-31"))
