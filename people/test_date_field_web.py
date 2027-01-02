"""Jedno pole data ve všech formulářích a otevřená období."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from common.choices import DatePrecision, DateQualifier
from events.family_facts import _is_provably_after
from events.models import Event, EventParticipant, EventType
from events.selectors import get_visible_person_events
from places.models import Residence, ResidenceType

from .derived_selectors import get_visible_person_presentations
from .event_labels import event_year_text
from .family_test_base import FamilyTestCase
from .identity import person_identity_suffix
from .models import NameType, PersonName, Relationship

OLD_FIELDS = (
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "end_year",
    "end_month",
    "end_day",
)


class DateFieldFormTests(FamilyTestCase):
    def residence_data(self, **values):
        return {
            "residence_type": ResidenceType.objects.filter(is_active=True)[
                0
            ].pk,
            "address_text": "Krátká 5",
            "access_level": "public",
            "verification_status": "unconfirmed",
        } | values

    def link_data(self, **values):
        return {
            "counterpart": self.jan.pk,
            "note": "n",
            "access_level": "public",
            "verification_status": "unconfirmed",
        } | values

    def test_every_form_has_one_date_field(self) -> None:
        for name in (
            "birth-create",
            "marriage-create",
            "employment-create",
            "residence-create",
            "relationship-create-partner",
            "relationship-create-sibling",
            "name-create",
        ):
            url = self.url(name, self.anna)
            with self.subTest(name=name):
                self.assert_fields(
                    url, "date_text", "original_date_text", "date_note"
                )
                page = self.client.get(url)
                for old in OLD_FIELDS:
                    self.assertNotContains(page, f'name="{old}"')
                self.assertContains(page, 'hx-sync="this:replace"')
                self.assertContains(page, 'id="id_date_text-preview"')
                self.assertContains(page, '<details class="form-more">')

    def test_edit_prefills_text_that_saves_the_same_value(self) -> None:
        event = self.event(
            "birth",
            (self.anna, "born_person"),
            date_precision=DatePrecision.EXACT,
            date_qualifier=DateQualifier.BEFORE,
            start_year=1872,
            start_month=3,
            start_day=12,
        )
        url = self.url("birth-edit", self.anna, event)
        self.assertContains(
            self.client.get(url), 'value="před 12. 3. 1872"'
        )
        self.client.post(
            url, self.event_data(date_text="před 12. 3. 1872", title="x")
        )
        event.refresh_from_db()
        self.assertEqual(
            (event.date_qualifier, event.start_day, event.title),
            (DateQualifier.BEFORE, 12, "x"),
        )

    def test_invalid_text_stays_in_the_field(self) -> None:
        response = self.client.post(
            self.url("birth-create", self.anna),
            self.event_data(date_text="12. 3. 72"),
        )
        self.assertContains(response, 'value="12. 3. 72"')
        self.assertContains(response, "Rok zapište čtyřmi číslicemi")
        self.assertContains(response, 'id="id_date_text-errors"')
        self.assertFalse(Event.objects.exists())

    def test_range_message_names_the_type(self) -> None:
        for code, label in (("birth", "Narození"), ("baptism", "Křest")):
            response = self.client.post(
                self.url(f"{code}-create", self.anna),
                self.event_data(date_text="1872–1875"),
            )
            self.assertContains(
                response,
                f"{label} nemůže být období. Zadejte například „asi 1872“, "
                "slovní zápis patří do Původního zápisu.",
            )

    def test_more_section_opens_with_value_or_error(self) -> None:
        event = self.event(
            "birth",
            (self.anna, "born_person"),
            original_date_text="o sv. Janu",
        )
        page = self.client.get(self.url("birth-edit", self.anna, event))
        self.assertContains(page, '<details class="form-more" open>')
        response = self.client.post(
            self.url("death-create", self.anna),
            self.event_data(original_date_text="x" * 300),
        )
        self.assertContains(response, '<details class="form-more" open>')

    def test_range_support_follows_type_chosen_now(self) -> None:
        """Rozhoduje odeslaný typ, ne typ uložený u vztahu."""

        link = self.relationship("step_parent", self.anna, self.jan)
        url = self.url("relationship-edit", self.anna, link)
        refused = self.client.post(
            url,
            self.link_data(
                relationship_type_code="biological_parent",
                date_text="od 1990",
            ),
        )
        self.assertContains(refused, "Tento typ vztahu nemůže být období")
        link.refresh_from_db()
        self.assertEqual(link.relationship_type.code, "step_parent")
        self.assertRedirects(
            self.client.post(
                url,
                self.link_data(
                    relationship_type_code="foster_parent",
                    date_text="od 1990",
                ),
            ),
            self.url("relationships", self.anna),
        )
        link.refresh_from_db()
        self.assertEqual(
            (link.start_year, link.end_year, link.sort_date_end),
            (1990, None, None),
        )

    def test_residence_and_name_keep_open_range(self) -> None:
        self.client.post(
            self.url("residence-create", self.anna),
            self.residence_data(date_text="do 1990"),
        )
        residence = Residence.objects.get()
        self.assertEqual((residence.start_year, residence.end_year), (None, 1990))
        self.assertIn("do 1990", self.card("residences", self.anna))
        self.client.post(
            self.url("name-create", self.anna),
            {
                "name_type": NameType.objects.filter(is_active=True)[0].pk,
                "value": "Anka",
                "date_text": "od 5/1990",
                "access_level": "public",
                "verification_status": "unconfirmed",
            },
        )
        self.assertEqual(PersonName.objects.get().start_month, 5)
        self.assertIn("od 5/1990", self.card("detail", self.anna))

    def test_structured_date_wins_over_original_text(self) -> None:
        """Oprava data nesmí nechat na kartě starý doslovný zápis."""

        event = self.event(
            "birth",
            (self.anna, "born_person"),
            year=1872,
            original_date_text="asi 1870",
        )
        card = self.card("events", self.anna)
        self.assertIn("1872", card)
        self.assertNotIn("asi 1870", card)
        detail = self.client.get(self.url("event-detail", self.anna, event))
        self.assertContains(detail, "Původní zápis v prameni: asi 1870")
        self.assertIn(
            "1872", self.pdf(self.anna, self.editor).events[0].lines
        )

        undated = self.event(
            "death",
            (self.anna, "deceased_person"),
            original_date_text="za války",
        )
        self.assertIn("za války", self.card("events", self.anna))
        detail = self.client.get(self.url("event-detail", self.anna, undated))
        self.assertContains(detail, "za války", count=1)


class OpenRangeTests(FamilyTestCase):
    def open_range(self, **values):
        return {"date_precision": DatePrecision.RANGE} | values

    def employment(self, **values):
        return self.event(
            "employment", (self.anna, "subject"), title="Práce", **values
        )

    def test_end_only_range_is_sorted_by_its_end(self) -> None:
        late = self.employment(**self.open_range(end_year=1990))
        early = self.employment(year=1950)
        after = self.employment(year=1995)
        unknown = self.employment()
        self.assertEqual(
            list(
                get_visible_person_events(person=self.anna, actor=self.editor)
            ),
            [unknown, early, late, after],
        )

    def test_same_open_range_is_a_duplicate(self) -> None:
        for values in (
            self.open_range(start_year=1990),
            self.open_range(end_year=1990),
        ):
            with self.subTest(values=values):
                text = (
                    "od 1990" if "start_year" in values else "do 1990"
                )
                first = self.relationship(
                    "partner", self.anna, self.jan, **values
                )
                with self.assertRaises(IntegrityError), transaction.atomic():
                    self.relationship("partner", self.anna, self.jan, **values)
                response = self.client.post(
                    self.url("relationship-create-partner", self.anna),
                    {
                        "counterpart": self.jan.pk,
                        "date_text": text,
                        "access_level": "public",
                        "verification_status": "unconfirmed",
                    },
                )
                self.assertContains(
                    response, "Stejná vazba se stejným časovým vymezením"
                )
                first.archived_at = timezone.now()
                first.save()
                response = self.client.post(
                    self.url("relationship-create-partner", self.anna),
                    {
                        "counterpart": self.jan.pk,
                        "date_text": text,
                        "access_level": "public",
                        "verification_status": "unconfirmed",
                    },
                )
                self.assertContains(response, "existuje v archivu")
        # Jiná období téže dvojice se navzájem nevylučují.
        self.relationship(
            "partner",
            self.anna,
            self.jan,
            **self.open_range(start_year=1990, end_year=1995),
        )
        self.relationship(
            "partner", self.anna, self.jan, **self.open_range(start_year=1991)
        )
        self.assertEqual(Relationship.objects.count(), 4)

    def test_missing_boundary_is_never_evidence(self) -> None:
        """Chybějící mez neurčuje věk ani pořadí událostí."""

        EventType.objects.filter(
            code__in=("birth", "death", "marriage", "divorce")
        ).update(supports_date_range=True)
        birth = self.event("birth", (self.anna, "born_person"), year=1900)
        death = self.event(
            "death",
            (self.anna, "deceased_person"),
            **self.open_range(start_year=1950, start_month=1, start_day=1),
        )

        def facts():
            return next(
                item.facts
                for item in get_visible_person_presentations(actor=self.editor)
                if item.person == self.anna
            )

        self.assertIsNone(facts().age)
        self.assertEqual(facts().death_text, "od 1. 1. 1950")
        EventParticipant.objects.filter(event__in=(birth, death)).delete()
        self.event(
            "birth",
            (self.anna, "born_person"),
            **self.open_range(end_year=1900),
        )
        self.assertIsNone(facts().age)
        self.assertEqual(person_identity_suffix(facts()), " (nar. do 1900)")

        divorce = self.divorce(year=1950)
        for values, text in (
            (self.open_range(end_year=1990), "do 1990"),
            (self.open_range(start_year=1960), "od 1960"),
        ):
            marriage = self.marriage(**values)
            self.assertFalse(_is_provably_after(marriage, divorce))
            self.assertEqual(event_year_text(marriage), text)

    def test_end_only_birth_orders_like_a_known_one(self) -> None:
        EventType.objects.filter(code="birth").update(supports_date_range=True)
        first = self.person("Karel", "Dub")
        second = self.person("Karel", "Dub")
        third = self.person("Karel", "Dub")
        self.event("birth", (third, "born_person"), year=1910)
        self.event(
            "birth",
            (second, "born_person"),
            **self.open_range(end_year=1900),
        )
        suffixes = {
            item.person.pk: item.facts.roman_suffix
            for item in get_visible_person_presentations(actor=self.editor)
        }
        self.assertEqual(
            [suffixes[p.pk] for p in (second, third, first)],
            ["I.", "II.", "III."],
        )
