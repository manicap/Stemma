import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.models import Event, EventParticipant, EventType, ParticipantRole

from .identity import person_identity_label, person_identity_suffix
from .models import Person, Relationship, RelationshipType
from .services import archive_relationship

NO_DATE = "(bez data narození)"


class PersonIdentityTests(TestCase):
    def setUp(self) -> None:
        self.host = self.person("Marie", "Nová")
        self.n1 = self.person("Josef", "Dvořák")
        self.n2 = self.person("Josef", "Dvořák")
        self.rel1 = self.rel(self.n1)
        self.rel2 = self.rel(self.n2)
        self.editor = self.user("Editor", "idn-editor")
        self.client.force_login(self.editor)

    @staticmethod
    def person(first, last, **values) -> Person:
        values.setdefault("access_level", AccessLevel.PUBLIC)
        return Person.objects.create(
            first_name=first, last_name=last, **values
        )

    @staticmethod
    def user(group, username):
        actor = get_user_model().objects.create_user(username=username)
        actor.groups.add(Group.objects.get(name=group))
        return actor

    def rel(self, other) -> Relationship:
        return Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code="partner"),
            person_a=self.host,
            person_b=other,
            date_precision=DatePrecision.UNKNOWN,
            date_qualifier=DateQualifier.NONE,
            access_level=AccessLevel.PUBLIC,
        )

    @staticmethod
    def birth(person, year, access=AccessLevel.PUBLIC) -> None:
        event = Event.objects.create(
            event_type=EventType.objects.get(code="birth"),
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=year,
            access_level=access,
        )
        EventParticipant.objects.create(
            event=event,
            person=person,
            role=ParticipantRole.objects.get(code="born_person"),
        )

    def assert_card_person(self, html: str, name: str, years: str) -> None:
        """Na kartě je jméno odkaz a roky života jsou na řádku pod ním."""

        self.assertRegex(
            html,
            rf'{re.escape(name)}</a>\s*<p class="family-label">'
            rf"{re.escape(years)}</p>",
        )

    def pages(self, client=None) -> dict[str, str]:
        """HTML všech šesti míst pro obě vazby jmenovců."""

        client = client or self.client
        get = lambda url: client.get(url).content.decode()  # noqa: E731
        h = self.host.pk
        return {
            "picker": get(
                reverse("people:relationship-create-partner", args=(h,))
            ),
            "card": get(reverse("people:relationships", args=(h,))),
            "edit": get(
                reverse("people:relationship-edit", args=(h, self.rel1.pk))
            ),
            "archive_confirm": get(
                reverse("people:relationship-archive", args=(h, self.rel1.pk))
            ),
        }

    def archived_pages(self) -> dict[str, str]:
        h = self.host.pk
        archive_relationship(relationship=self.rel1, archived_by=self.editor)
        archive_relationship(relationship=self.rel2, archived_by=self.editor)
        return {
            "archive_list": self.client.get(
                reverse("people:relationship-archive-list", args=(h,))
            ).content.decode(),
            "restore_confirm": self.client.get(
                reverse("people:relationship-restore", args=(h, self.rel1.pk))
            ).content.decode(),
        }

    # --- pure function ---------------------------------------------------

    def test_suffix_formats(self) -> None:
        class Facts:
            def __init__(self, roman, birth):
                self.roman_suffix, self.birth_text = roman, birth

        self.assertEqual(person_identity_suffix(Facts(None, None)), "")
        self.assertEqual(
            person_identity_suffix(Facts(None, "1900")), " (nar. 1900)"
        )
        self.assertEqual(
            person_identity_suffix(Facts("I.", "asi 1921")),
            " I. (nar. asi 1921)",
        )
        self.assertEqual(
            person_identity_suffix(Facts("II.", None)), f" II. {NO_DATE}"
        )
        self.assertEqual(person_identity_suffix(None), "")
        self.assertEqual(
            person_identity_label("Dvořák Josef", Facts("I.", "1921")),
            "Dvořák Josef I. (nar. 1921)",
        )

    # --- six places ------------------------------------------------------

    def test_namesakes_without_birth_distinguishable_everywhere(self) -> None:
        pages = {**self.pages(), **self.archived_pages()}
        self.assertEqual(len(pages), 6)
        for name in ("edit", "archive_confirm"):
            self.assertIn(f"Josef Dvořák I. {NO_DATE}", pages[name])
        # archiv: obě vazby jmenovců
        for name in ("archive_list",):
            html = pages[name]
            self.assertIn(f"Josef Dvořák I. {NO_DATE}", html)
            self.assertIn(f"Josef Dvořák II. {NO_DATE}", html)
        self.assertIn(f"Josef Dvořák I. {NO_DATE}", pages["restore_confirm"])
        self.assertIn(f"Dvořák Josef II. {NO_DATE}", pages["picker"])
        self.assert_card_person(pages["card"], "Josef Dvořák II.", NO_DATE)

    def test_birth_orders_by_age_and_removes_text_when_visible(self) -> None:
        self.birth(self.n2, 1921)
        self.birth(self.n1, 1950)
        pages = {**self.pages(), **self.archived_pages()}
        for name, html in pages.items():
            with self.subTest(place=name):
                self.assertNotIn(NO_DATE, html)
        self.assertIn("Dvořák Josef I. (nar. 1921)", pages["picker"])
        self.assertIn("Dvořák Josef II. (nar. 1950)", pages["picker"])
        self.assert_card_person(pages["card"], "Josef Dvořák II.", "* 1950")
        self.assertIn("Josef Dvořák II. (nar. 1950)", pages["edit"])
        self.assertIn(
            "Josef Dvořák II. (nar. 1950)", pages["archive_confirm"]
        )
        self.assertIn("Josef Dvořák I. (nar. 1921)", pages["archive_list"])
        self.assertIn(
            "Josef Dvořák II. (nar. 1950)", pages["restore_confirm"]
        )

    def test_one_birth_other_has_no_date_text(self) -> None:
        self.birth(self.n1, 1921)
        html = self.pages()["card"]
        self.assert_card_person(html, "Josef Dvořák I.", "* 1921")
        self.assert_card_person(html, "Josef Dvořák II.", NO_DATE)
        self.assertEqual(html.count(NO_DATE), 1)

    def test_person_without_namesake_or_birth_shows_name_only(self) -> None:
        solo = self.person("Unikátní", "Osoba")
        self.rel(solo)
        html = self.pages()["card"]
        self.assertIn("Unikátní Osoba</strong>", html)

    def test_hidden_birth_year_never_rendered(self) -> None:
        self.birth(self.n1, 1921)
        self.birth(self.n2, 1950, access=AccessLevel.RESTRICTED)
        reader = self.client_class()
        reader.force_login(self.user("Čtenář", "idn-reader"))
        card = reader.get(
            reverse("people:relationships", args=(self.host.pk,))
        ).content.decode()
        self.assertNotIn("1950", card)
        self.assert_card_person(card, "Josef Dvořák I.", "* 1921")
        self.assert_card_person(card, "Josef Dvořák II.", NO_DATE)
        # výběr protistrany pro uživatele s právem zápisu, bez restricted
        adder = get_user_model().objects.create_user(username="idn-adder")
        adder.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="people",
                codename="add_relationship",
            )
        )
        other = self.client_class()
        other.force_login(adder)
        picker = other.get(
            reverse(
                "people:relationship-create-partner", args=(self.host.pk,)
            )
        ).content.decode()
        self.assertNotIn("1950", picker)
        self.assertIn(f"Dvořák Josef II. {NO_DATE}", picker)

    def test_hidden_counterpart_not_shown(self) -> None:
        hidden = self.person(
            "Skrytý", "Partner", access_level=AccessLevel.ADMIN_ONLY
        )
        self.rel(hidden)
        card = self.pages()["card"]
        self.assertNotIn("Skrytý", card)

    def test_event_detail_participants_use_identity(self) -> None:
        event = Event.objects.create(
            event_type=EventType.objects.get(code="other"), title="Sraz"
        )
        for person in (self.n1, self.n2):
            EventParticipant.objects.create(
                event=event,
                person=person,
                role=ParticipantRole.objects.get(code="other"),
            )
        response = self.client.get(
            reverse("people:event-detail", args=(self.n1.pk, event.pk))
        )
        html = response.content.decode()
        self.assertIn(f"Dvořák Josef I. {NO_DATE}", html)
        self.assertIn(f"Dvořák Josef II. {NO_DATE}", html)

    # --- queries ---------------------------------------------------------

    def card_queries(self) -> int:
        url = reverse("people:relationships", args=(self.host.pk,))
        with CaptureQueriesContext(connection) as context:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(context)

    def test_card_query_count_does_not_grow_with_relationships(self) -> None:
        self.card_queries()  # zahřátí cache (ContentType apod.)
        baseline = self.card_queries()
        for index in range(5):
            self.rel(self.person(f"Další{index}", "Osoba"))
        self.assertEqual(self.card_queries(), baseline)
