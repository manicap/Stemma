"""Karta osoby na jedné stránce: Rodina, Život, přílohy, O osobě a Zdraví."""

import re

from django.contrib.auth.models import Permission
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from common.choices import AccessLevel, DatePrecision, Gender
from health.models import HealthRecord, HealthRecordType
from materials.choices import FileStatus
from materials.models import (
    Attachment,
    AttachmentCategory,
    AttachmentRole,
    PersonAttachment,
)
from materials.services import get_or_create_owned_vault
from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Residence,
    ResidenceType,
)

from .family_test_base import HX, FamilyTestCase
from .models import Person


class PersonCardTests(FamilyTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.reader = self.user("Čtenář", "card-reader")

    # --- továrny a řezy stránky --------------------------------------------

    def residence(self, person=None, **values) -> Residence:
        residence = Residence(
            person=person or self.anna,
            residence_type=ResidenceType.objects.order_by("sort_order").first(),
            **{"access_level": AccessLevel.PUBLIC} | values,
        )
        residence.full_clean()
        residence.save()
        return residence

    def grave(self, person=None, **values) -> PersonGraveSite:
        return PersonGraveSite.objects.create(
            person=person or self.anna,
            role=PersonGraveSiteRole.objects.order_by("sort_order").first(),
            grave_site=GraveSite.objects.create(
                grave_site_type=GraveSiteType.objects.order_by(
                    "sort_order"
                ).first(),
                cemetery_name="Hřbitov Kolín",
                access_level=AccessLevel.PUBLIC,
            ),
            **{"access_level": AccessLevel.PUBLIC} | values,
        )

    def attachment(self, index: int, mime: str, **values) -> PersonAttachment:
        category, _created = AttachmentCategory.objects.get_or_create(
            code="card-test", defaults={"name": "Testovací"}
        )
        role, _created = AttachmentRole.objects.get_or_create(
            code="card-test", defaults={"name": "Testovací"}
        )
        return PersonAttachment.objects.create(
            person=self.anna,
            role=role,
            attachment=Attachment.objects.create(
                category=category,
                vault=get_or_create_owned_vault(owner=self.editor),
                storage_key=f"{index:064d}",
                original_filename=f"soubor-{index}",
                display_name=f"Soubor {index}",
                mime_type=mime,
                size_bytes=1,
                sha256=f"{index:064d}",
                file_status=FileStatus.AVAILABLE,
                access_level=AccessLevel.PUBLIC,
            ),
            **{"access_level": AccessLevel.PUBLIC} | values,
        )

    def html(self, client=None, query: str = "", person=None) -> str:
        response = (client or self.client).get(
            self.url("detail", person or self.anna) + query, **HX
        )
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    @staticmethod
    def section(html: str, heading: str) -> str:
        return html.split(f'id="{heading}"', 1)[1].split("</section>", 1)[0]

    def life(self, client=None, query: str = "") -> str:
        return self.section(self.html(client, query), "life-heading")

    def family(self, client=None, person=None) -> str:
        return self.section(
            self.html(client, person=person), "family-heading"
        )

    @staticmethod
    def titles(life: str) -> list[str]:
        return re.findall(r'<span class="life-when">([^<]*)</span>', life)

    # --- hlavička -----------------------------------------------------------

    def test_header_has_dates_places_and_permitted_actions(self) -> None:
        self.event(
            "birth",
            (self.anna, "born_person"),
            year=1900,
        )
        html = self.html().split("</header>")[0]
        self.assertIn("Narození:</span> 1900", html)
        self.assertIn("+ Přidat</summary>", html)
        self.assertIn(self.url("edit", self.anna), html)
        self.assertIn(self.url("pdf-export", self.anna), html)
        self.assertIn(self.url("archive", self.anna), html)
        # Druhé narození ani úmrtí navíc se nenabízí.
        self.assertNotIn(
            self.url("birth-create", self.anna), html
        )

        html = self.html(self.client_for(self.reader)).split("</header>")[0]
        self.assertNotIn("+ Přidat</summary>", html)
        self.assertNotIn(self.url("edit", self.anna), html)
        self.assertNotIn(self.url("archive", self.anna), html)
        self.assertIn(self.url("pdf-export", self.anna), html)

    # --- rodina -------------------------------------------------------------

    def test_family_groups_and_other_note(self) -> None:
        child = self.person("Eva", "Nováková", gender=Gender.FEMALE)
        self.relationship("biological_parent", self.petr, self.anna)
        self.relationship("biological_parent", self.anna, child)
        self.relationship("sibling", self.anna, self.jan)
        friend = self.person("Olga", "Dílenská")
        first, second = sorted((self.anna, friend), key=lambda p: p.pk)
        self.relationship("other", first, second, note="Kolegyně z dílny")
        family = self.family()
        parents, rest = family.split("právě prohlížíte")
        self.assertIn("Petr Svědek", parents)
        children, others = rest.split("Sourozenci a další vazby")
        self.assertIn("Eva Nováková", children)
        self.assertIn("Jan Novák", others)
        self.assertIn("Kolegyně z dílny", others)
        empty = "Pro tuto osobu nejsou dostupné žádné vztahy."
        self.assertNotIn(empty, family)
        self.assertIn(empty, self.family(person=self.person("Sám")))

    def test_parent_slots_only_for_writers_and_missing_gender(self) -> None:
        family = self.family()
        self.assertIn("+ Přidat otce", family)
        self.assertIn("+ Přidat matku", family)
        self.relationship("biological_parent", self.petr, self.anna)
        family = self.family()
        self.assertNotIn("+ Přidat otce", family)
        self.assertIn("+ Přidat matku", family)
        mother = self.person("Marie", "Svědková", gender=Gender.FEMALE)
        self.relationship("biological_parent", mother, self.anna)
        self.assertNotIn("+ Přidat matku", self.family())
        for actor in (None, self.reader):
            self.assertNotIn("+ Přidat", self.family(self.client_for(actor)))

    def test_hidden_parent_looks_exactly_like_no_parent(self) -> None:
        """Skrytá osoba i skrytá vazba nesmějí změnit ani jeden znak."""

        clients = [
            self.client,
            self.client_for(self.reader),
            self.client_for(),
        ]
        before = [self.html(client) for client in clients]
        Person.objects.filter(pk=self.hidden.pk).update(gender=Gender.FEMALE)
        self.relationship("biological_parent", self.hidden, self.anna)
        self.relationship(
            "biological_parent",
            self.petr,
            self.anna,
            access_level=AccessLevel.ADMIN_ONLY,
        )
        self.assertEqual([self.html(client) for client in clients], before)

    # --- život --------------------------------------------------------------

    def test_life_order_markers_and_kind_text(self) -> None:
        self.grave()
        self.event("other", (self.anna, "subject"), title="Bez data")
        self.residence(
            address_text="Husova 12",
            date_precision=DatePrecision.RANGE,
            end_year=1924,
        )
        self.event(
            "employment", (self.anna, "subject"), title="Dílna", year=1930
        )
        life = self.life()
        self.assertEqual(
            self.titles(life), ["do 1924", "1930", "Datum neuvedeno", "hrob"]
        )
        self.assertEqual(
            re.findall(r"life-marker is-(\w+)", life),
            ["residence", "event", "event", "grave"],
        )
        for text in ("Událost:", "Bydliště:", "Hrob:"):
            self.assertIn(f'<span class="visually-hidden">{text}', life)
        self.assertIn("Husova 12", life)
        self.assertIn("Hřbitov Kolín", life)

    def test_life_filters_work_as_plain_links(self) -> None:
        self.grave()
        self.residence(address_text="Husova 12")
        self.event("other", (self.anna, "subject"), title="Výlet")
        for value, shown in (
            ("udalosti", "Výlet"),
            ("bydliste", "Husova 12"),
            ("hroby", "Hřbitov Kolín"),
        ):
            with self.subTest(filter=value):
                self.assertIn(f"?zivot={value}", self.life())
                life = self.life(query=f"?zivot={value}")
                self.assertEqual(len(self.titles(life)), 1)
                self.assertIn(shown, life)
                self.assertEqual(life.count('aria-current="true"'), 1)
        self.assertEqual(len(self.titles(self.life(query="?zivot=x"))), 3)

    def test_life_limit_counts_only_visible(self) -> None:
        for year in range(1900, 1930):
            self.event("other", (self.anna, "subject"), title="A", year=year)
        self.event(
            "other",
            (self.anna, "subject"),
            title="Tajná",
            year=1899,
            access_level=AccessLevel.ADMIN_ONLY,
        )
        life = self.life()
        self.assertEqual(len(self.titles(life)), 30)
        self.assertNotIn("Zobrazit všech", life)
        self.event("other", (self.anna, "subject"), title="A", year=1950)
        life = self.life()
        self.assertEqual(len(self.titles(life)), 30)
        self.assertIn("Zobrazit všech 31", life)
        self.assertEqual(len(self.titles(self.life(query="?vse=1"))), 31)
        filtered = self.life(query="?zivot=udalosti")
        self.assertIn("?zivot=udalosti&amp;vse=1", filtered)

    def test_hidden_life_records_change_nothing(self) -> None:
        clients = [self.client, self.client_for(self.reader)]
        before = [self.html(client) for client in clients]
        self.residence(
            address_text="Tajná 1", access_level=AccessLevel.ADMIN_ONLY
        )
        self.grave(access_level=AccessLevel.ADMIN_ONLY)
        self.event(
            "birth",
            (self.anna, "born_person"),
            year=1901,
            access_level=AccessLevel.ADMIN_ONLY,
        )
        after = [self.html(client) for client in clients]
        self.assertEqual(after[1], before[1])
        self.assertEqual(after[0], before[0])

    def test_former_tab_addresses_open_their_section(self) -> None:
        for name, heading in (
            ("relationships", "family-heading"),
            ("events", "life-heading"),
            ("residences", "life-heading"),
            ("grave-sites", "life-heading"),
        ):
            for client in (self.client, self.client_for()):
                card = self.card(name, self.anna, client)
                self.assertIn(f'id="{heading}" tabindex="-1" autofocus', card)
                self.assertEqual(card.count(" autofocus"), 1)
        self.assertNotIn(" autofocus", self.card("detail", self.anna))

    # --- přílohy a zdraví ---------------------------------------------------

    def test_attachments_show_three_lazy_photos_and_files(self) -> None:
        for index in range(4):
            self.attachment(index, "image/jpeg")
        document = self.attachment(5, "application/pdf")
        self.attachment(6, "image/png", access_level=AccessLevel.ADMIN_ONLY)
        html = self.section(self.html(), "attachments-heading")
        self.assertEqual(html.count("<img "), 3)
        self.assertEqual(html.count('loading="lazy"'), 3)
        self.assertIn(f"/{document.pk}/", html)
        self.assertIn("Soubor 5", html)
        self.assertIn("Všechny přílohy (5)", html)
        self.assertNotIn("Soubor 6", html)

    def test_health_shows_only_visible_count(self) -> None:
        record_type, _created = HealthRecordType.objects.get_or_create(
            code="card-test", defaults={"name": "Vyšetření"}
        )
        reader = self.client_for(self.reader)
        before = self.html(reader)
        for index in range(2):
            HealthRecord.objects.create(
                person=self.anna,
                record_type=record_type,
                title=f"Tajná diagnóza {index}",
                access_level=AccessLevel.ADMIN_ONLY,
            )
        self.assertEqual(self.html(reader), before)
        self.assertIn(
            "Žádné záznamy, které můžete zobrazit.",
            self.section(before, "card-health-heading"),
        )
        doctor = self.user(None, "card-doctor")
        doctor.user_permissions.add(
            Permission.objects.get(codename="view_admin_only_content")
        )
        html = self.section(
            self.html(self.client_for(doctor)), "card-health-heading"
        )
        self.assertIn("2 záznamy", html)
        self.assertNotIn("diagnóza", html)

    # --- počet dotazů -------------------------------------------------------

    def fill(self, count: int) -> None:
        # Jména jsou jedinečná: jmenovci mají vlastní pevný počet dotazů.
        start = Person.objects.count()
        for index in range(start, start + count):
            other = self.person(f"Osoba {index}", "Další")
            self.relationship("biological_parent", self.anna, other)
            self.event(
                "other",
                (self.anna, "subject"),
                (other, "witness"),
                title=f"Událost {index}",
            )
            self.residence(address_text=f"Ulice {index}")
            self.grave()
            self.attachment(index, "image/png")

    def query_count(self, url: str) -> int:
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(queries)

    def test_query_count_is_same_for_5_and_50_records(self) -> None:
        url = self.url("detail", self.anna) + "?vse=1"
        self.fill(5)
        small = self.query_count(url)
        self.fill(45)
        self.assertEqual(self.query_count(url), small)

    def test_archived_records_stay_off_the_card(self) -> None:
        self.residence(address_text="Stará 1", archived_at=timezone.now())
        self.grave(archived_at=timezone.now())
        self.assertEqual(self.titles(self.life()), [])
