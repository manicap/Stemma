from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    VerificationStatus,
)
from events.life_events import LIFE_EVENT_KINDS, get_life_event_kind
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.use_cases import create_person_life_event
from events.services import EventInput
from places.models import Place

from .models import Person
from .pdf_exports import build_person_pdf, get_person_pdf_export

NEW_CODES = (
    "baptism",
    "funeral",
    "education",
    "graduation",
    "military_service",
    "employment",
    "other",
)
ONCE = ("baptism", "funeral")
REPEATABLE = (
    "education",
    "graduation",
    "military_service",
    "employment",
    "other",
)
RANGE_CODES = ("education", "military_service", "employment", "other")
NO_RANGE_CODES = ("baptism", "funeral", "graduation")
UNSUPPORTED = ("marriage", "divorce", "relocation")


def url(code: str, action: str, *args: int) -> str:
    return reverse(f"people:{code.replace('_', '-')}-{action}", args=args)


class LifeEventTypesWebTests(TestCase):
    def setUp(self) -> None:
        self.person = Person.objects.create(
            first_name="Anna",
            last_name="Nováková",
            access_level=AccessLevel.PUBLIC,
        )
        self.editor = self.user("Editor", "types-editor")
        self.client.force_login(self.editor)

    @staticmethod
    def user(group: str, username: str):
        actor = get_user_model().objects.create_user(username=username)
        actor.groups.add(Group.objects.get(name=group))
        return actor

    @staticmethod
    def form_data(code: str, **overrides: object) -> dict[str, object]:
        kind = get_life_event_kind(code)
        values: dict[str, object] = {
            "date_precision": DatePrecision.YEAR,
            "date_qualifier": DateQualifier.NONE,
            "start_year": 1950,
            "start_month": "",
            "start_day": "",
            "original_date_text": "",
            "date_note": "",
            "place": "",
            "location_detail": "",
            "title": "Titulek" if kind.title_required else "",
            "description": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        }
        values.update(overrides)
        return values

    def create(self, code: str, **overrides: object):
        return self.client.post(
            url(code, "create", self.person.pk),
            self.form_data(code, **overrides),
        )

    def make_event(self, code: str, person=None, **values: object) -> Event:
        kind = get_life_event_kind(code)
        event = Event.objects.create(
            event_type=EventType.objects.get(code=code),
            date_precision=DatePrecision.YEAR,
            start_year=1950,
            **values,
        )
        EventParticipant.objects.create(
            event=event,
            person=person or self.person,
            role=ParticipantRole.objects.get(code=kind.role_code),
        )
        return event

    def test_config_matches_decisions(self) -> None:
        self.assertEqual(
            {k.code for k in LIFE_EVENT_KINDS if not k.repeatable},
            {"birth", "death", *ONCE},
        )
        self.assertEqual(
            {k.code for k in LIFE_EVENT_KINDS if k.repeatable},
            {*REPEATABLE, "marriage", "divorce"},
        )
        for code in NEW_CODES:
            self.assertIsNotNone(get_life_event_kind(code))

    def test_create_and_edit_each_new_type(self) -> None:
        for code in NEW_CODES:
            with self.subTest(code=code):
                kind = get_life_event_kind(code)
                response = self.create(code, title="První")
                self.assertEqual(response.status_code, 302)
                event = Event.objects.get(
                    event_type__code=code,
                    participants__person=self.person,
                )
                self.assertEqual(
                    event.participants.get().role.code, kind.role_code
                )
                self.assertEqual(event.created_by, self.editor)

                edited = self.client.post(
                    url(code, "edit", self.person.pk, event.pk),
                    self.form_data(code, title="Upravený", start_year=1951),
                    HTTP_HX_REQUEST="true",
                )
                self.assertEqual(edited.status_code, 200)
                self.assertContains(edited, 'hx-swap-oob="outerHTML"')
                event.refresh_from_db()
                self.assertEqual(event.start_year, 1951)
                self.assertEqual(event.title, "Upravený")
                self.assertEqual(event.participants.count(), 1)

    def test_htmx_create_returns_card_and_push_url(self) -> None:
        response = self.client.post(
            url("education", "create", self.person.pk),
            self.form_data("education"),
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["HX-Push-Url"],
            reverse("people:events", args=(self.person.pk,)),
        )
        self.assertContains(response, "Upravit vzdělání")

    def test_once_per_person_second_event_is_rejected(self) -> None:
        for code in ONCE:
            with self.subTest(code=code):
                self.assertEqual(self.create(code).status_code, 302)
                response = self.client.get(
                    url(code, "create", self.person.pk)
                )
                self.assertEqual(response.status_code, 404)
                response = self.create(code)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(
                    Event.objects.filter(event_type__code=code).count(), 1
                )

    def test_once_per_person_use_case_rejects_duplicate(self) -> None:
        self.create("funeral")
        with self.assertRaises(PermissionDenied):
            create_person_life_event(
                person=self.person,
                event_type_code="funeral",
                data=EventInput(
                    event_type=EventType.objects.get(code="funeral"),
                    access_level=AccessLevel.PUBLIC,
                    date_precision=DatePrecision.UNKNOWN,
                ),
                actor=self.editor,
            )

    def test_repeatable_types_allow_second_event(self) -> None:
        for code in REPEATABLE:
            with self.subTest(code=code):
                self.assertEqual(
                    self.create(code, title="Jedna").status_code, 302
                )
                self.assertEqual(
                    self.create(code, title="Dvě").status_code, 302
                )
                self.assertEqual(
                    Event.objects.filter(event_type__code=code).count(), 2
                )

    def test_title_required_only_for_repeatable(self) -> None:
        for code in REPEATABLE:
            with self.subTest(code=code):
                response = self.create(code, title="")
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Formulář se nepodařilo uložit")
                self.assertFalse(
                    Event.objects.filter(event_type__code=code).exists()
                )
        for code in ONCE:
            with self.subTest(code=code):
                self.assertEqual(self.create(code, title="").status_code, 302)

    def test_title_label_follows_type(self) -> None:
        response = self.client.get(
            url("employment", "create", self.person.pk)
        )
        self.assertContains(response, "Zaměstnavatel nebo pozice")
        response = self.client.get(
            url("education", "create", self.person.pk)
        )
        self.assertContains(response, "Škola nebo obor")

    def range_data(self, code: str, **overrides: object):
        return self.form_data(
            code,
            date_precision=DatePrecision.RANGE,
            start_year=1940,
            end_year=1945,
            **overrides,
        )

    def test_range_is_saved_for_supporting_types(self) -> None:
        for code in RANGE_CODES:
            with self.subTest(code=code):
                response = self.client.post(
                    url(code, "create", self.person.pk),
                    self.range_data(code),
                )
                self.assertEqual(response.status_code, 302)
                event = Event.objects.get(event_type__code=code)
                self.assertEqual(event.date_precision, DatePrecision.RANGE)
                self.assertEqual(
                    (event.start_year, event.end_year), (1940, 1945)
                )
                card = self.client.get(
                    reverse("people:events", args=(self.person.pk,))
                )
                self.assertContains(card, "1940–1945")
                detail = self.client.get(
                    reverse(
                        "people:event-detail",
                        args=(self.person.pk, event.pk),
                    )
                )
                self.assertContains(detail, "1940–1945")

    def test_range_end_before_start_is_rejected(self) -> None:
        response = self.client.post(
            url("education", "create", self.person.pk),
            self.range_data("education") | {"end_year": 1930},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Event.objects.filter(event_type__code="education"))

    def test_range_is_not_offered_or_accepted_elsewhere(self) -> None:
        for code in NO_RANGE_CODES + ("birth", "death"):
            with self.subTest(code=code):
                page = self.client.get(url(code, "create", self.person.pk))
                self.assertNotContains(page, 'name="end_year"')
                self.assertNotContains(
                    page, f'value="{DatePrecision.RANGE}"'
                )
                response = self.client.post(
                    url(code, "create", self.person.pk),
                    self.range_data(code),
                )
                self.assertEqual(response.status_code, 200)
                self.assertFalse(
                    Event.objects.filter(event_type__code=code).exists()
                )
        for code in RANGE_CODES:
            page = self.client.get(url(code, "create", self.person.pk))
            self.assertContains(page, 'name="end_year"')

    def test_end_fields_ignored_for_unsupported_type_year_precision(
        self,
    ) -> None:
        response = self.create("graduation", end_year=1999)
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(Event.objects.get().end_year)

    def test_leaving_range_clears_end(self) -> None:
        self.client.post(
            url("employment", "create", self.person.pk),
            self.range_data("employment"),
        )
        event = Event.objects.get()
        response = self.client.post(
            url("employment", "edit", self.person.pk, event.pk),
            self.form_data(
                "employment", end_year=1945, end_month="", end_day=""
            ),
        )
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertEqual(event.date_precision, DatePrecision.YEAR)
        self.assertIsNone(event.end_year)

    def test_unsupported_types_return_404_and_use_case_error(self) -> None:
        for code in UNSUPPORTED:
            with self.subTest(code=code):
                slug = code.replace("_", "-")
                for path in (
                    f"/osoby/{self.person.pk}/udalosti/{slug}/pridat/",
                    f"/osoby/{self.person.pk}/udalosti/{slug}/1/upravit/",
                ):
                    self.assertEqual(self.client.get(path).status_code, 404)
                with self.assertRaises(ValidationError):
                    create_person_life_event(
                        person=self.person,
                        event_type_code=code,
                        data=EventInput(
                            event_type=EventType.objects.get(code=code)
                        ),
                        actor=self.editor,
                    )

    def test_reader_and_anonymous_cannot_write(self) -> None:
        event = self.make_event("education", title="Škola")
        for code in NEW_CODES:
            reader_client = self.client_class()
            reader_client.force_login(self.user("Čtenář", f"r-{code}"))
            for client in (reader_client, self.client_class()):
                with self.subTest(code=code):
                    self.assertEqual(
                        client.post(
                            url(code, "create", self.person.pk),
                            self.form_data(code),
                        ).status_code,
                        403,
                    )
        for client in (self.client_class(),):
            self.assertEqual(
                client.post(
                    url("education", "edit", self.person.pk, event.pk),
                    self.form_data("education"),
                ).status_code,
                403,
            )
        self.assertEqual(Event.objects.count(), 1)

    def test_hidden_person_place_and_event_behave_like_birth(self) -> None:
        hidden_person = Person.objects.create(
            first_name="Skrytá",
            last_name="Osoba",
            access_level=AccessLevel.ADMIN_ONLY,
        )
        secret_place = Place.objects.create(
            name="Tajné",
            normalized_name="tajne",
            access_level=AccessLevel.ADMIN_ONLY,
        )
        hidden_event = self.make_event(
            "employment", title="Skryté", access_level=AccessLevel.ADMIN_ONLY
        )
        placed = self.make_event(
            "employment", title="S místem", place=secret_place
        )
        self.assertEqual(
            self.client.get(
                url("employment", "create", hidden_person.pk)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                url("employment", "edit", self.person.pk, hidden_event.pk)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                url("employment", "edit", self.person.pk, placed.pk)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                url("employment", "edit", self.person.pk, 99999)
            ).status_code,
            404,
        )

    def test_edit_through_other_type_slug_is_404(self) -> None:
        education = self.make_event("education", title="Škola")
        baptism = self.make_event("baptism")
        for code, event in (("employment", education), ("funeral", baptism)):
            self.assertEqual(
                self.client.get(
                    url(code, "edit", self.person.pk, event.pk)
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.post(
                    url(code, "edit", self.person.pk, event.pk),
                    self.form_data(code),
                ).status_code,
                404,
            )

    def test_funeral_and_baptism_do_not_change_derived_facts(self) -> None:
        self.make_event("baptism")
        self.make_event("funeral")
        response = self.client.get(
            reverse("people:detail", args=(self.person.pk,))
        )
        self.assertContains(response, "Neznámé")
        self.assertNotContains(response, "Zemřelá osoba")
        self.assertNotContains(response, "Zemřel")

    def test_card_buttons_follow_permissions_and_existence(self) -> None:
        card = reverse("people:events", args=(self.person.pk,))
        response = self.client.get(card)
        for code in NEW_CODES + ("birth", "death"):
            self.assertContains(response, url(code, "create", self.person.pk))
        self.assertContains(response, "Přidat vojenskou službu")
        self.assertContains(response, 'class="add-menu"')

        self.make_event("baptism")
        self.make_event("funeral")
        self.make_event("education", title="Škola")
        response = self.client.get(card)
        self.assertNotContains(
            response, url("baptism", "create", self.person.pk)
        )
        self.assertNotContains(
            response, url("funeral", "create", self.person.pk)
        )
        self.assertContains(
            response, url("education", "create", self.person.pk)
        )
        for event in Event.objects.all():
            code = event.event_type.code
            self.assertContains(
                response, url(code, "edit", self.person.pk, event.pk)
            )

        detail = self.client.get(
            reverse(
                "people:event-detail",
                args=(
                    self.person.pk,
                    Event.objects.get(event_type__code="funeral").pk,
                ),
            )
        )
        self.assertContains(
            detail,
            url(
                "funeral",
                "edit",
                self.person.pk,
                Event.objects.get(event_type__code="funeral").pk,
            ),
        )

        reader = self.client_class()
        reader.force_login(self.user("Čtenář", "card-reader"))
        response = reader.get(card)
        self.assertNotContains(response, 'class="add-menu"')
        self.assertNotContains(response, "/upravit/")

    def test_pdf_export_with_range_event(self) -> None:
        self.client.post(
            url("military_service", "create", self.person.pk),
            self.range_data("military_service", title="Pěší pluk"),
        )
        export = get_person_pdf_export(
            person_id=self.person.pk, actor=self.editor
        )
        pdf = build_person_pdf(export)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        text = "".join(
            page.extract_text() for page in PdfReader(BytesIO(pdf)).pages
        )
        self.assertIn("Pěší pluk", text)
        self.assertIn("1940", text)
        self.assertIn("1945", text)
