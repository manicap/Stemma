from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.choices import DatePrecision

from .models import Person, Relationship, RelationshipType
from .selectors import get_biological_siblings, get_visible_relationship_overview
from .use_cases import (
    PERSON_PARENT_TYPE_CODES,
    RelationshipDetailsInput,
    archive_person_relationship,
    create_person_relationship,
    purge_trashed_relationship,
    restore_person_relationship,
    restore_trashed_person_relationship,
    trash_person_relationship,
    update_person_relationship,
)


class RelationshipCareTests(TestCase):
    def setUp(self) -> None:
        self.person = self.make("Petr", "male")
        self.other = self.make("Olga", "female")
        self.third = self.make("Tomáš", "male")
        self.editor = self.user("care-editor", "Editor")
        self.client.force_login(self.editor)

    @staticmethod
    def make(first, gender="unknown") -> Person:
        return Person.objects.create(
            first_name=first, last_name="Testovací", gender=gender
        )

    @staticmethod
    def user(username, group):
        actor = get_user_model().objects.create_user(username=username)
        actor.groups.add(Group.objects.get(name=group))
        return actor

    def url(self, name, *args, person=None) -> str:
        return reverse(
            f"people:{name}", args=((person or self.person).pk, *args)
        )

    def data(self, **values) -> dict:
        data = {
            "counterpart": self.other.pk,
            "relationship_type_code": "biological_parent",
            "date_precision": "unknown",
            "date_qualifier": "none",
            "start_year": "",
            "start_month": "",
            "start_day": "",
            "end_year": "",
            "end_month": "",
            "end_day": "",
            "original_date_text": "",
            "date_note": "",
            "note": "",
            "access_level": "public",
            "verification_status": "unconfirmed",
        }
        data.update(values)
        return data

    def create(self, kind, code=None, counterpart=None, person=None, **values):
        return create_person_relationship(
            person=person or self.person,
            kind=kind,
            counterpart=counterpart or self.other,
            data=RelationshipDetailsInput(**values),
            actor=self.editor,
            relationship_type_code=code,
        )

    def labels(self, person) -> dict[int, list[str]]:
        return {
            item.person.pk: [reason.label for reason in item.reasons]
            for item in get_visible_relationship_overview(
                person=person, actor=self.editor
            )
        }

    # --- vytvoření -------------------------------------------------------

    def test_each_parent_type_can_be_created_from_both_forms(self) -> None:
        for kind in ("parent", "child"):
            form = self.client.get(self.url(f"relationship-create-{kind}"))
            for label in ("Biologický", "Adoptivní", "Nevlastní", "Pěstounský"):
                self.assertContains(form, f">{label}</option>")
            self.assertContains(
                form, 'value="biological_parent" selected'
            )
            for code in PERSON_PARENT_TYPE_CODES:
                with self.subTest(kind=kind, code=code):
                    response = self.client.post(
                        self.url(f"relationship-create-{kind}"),
                        self.data(relationship_type_code=code),
                    )
                    self.assertEqual(response.status_code, 302)
                    edge = Relationship.objects.get()
                    self.assertEqual(edge.relationship_type.code, code)
                    parent = self.other if kind == "parent" else self.person
                    self.assertEqual(edge.person_a, parent)
                    edge.delete()

    def test_invalid_type_code_is_rejected(self) -> None:
        for code in ("guardian", "partner", "nonsense"):
            with self.subTest(code=code):
                response = self.client.post(
                    self.url("relationship-create-parent"),
                    self.data(relationship_type_code=code),
                )
                self.assertContains(response, "Formulář se nepodařilo uložit")
        for code in ("guardian", "nonsense"):
            with self.assertRaises(ValidationError):
                self.create("parent", code)
        with self.assertRaises(ValidationError):
            self.create("guardian", "biological_parent")
        self.assertFalse(Relationship.objects.exists())

    def test_guardianship_direction_and_period(self) -> None:
        url = self.url("relationship-create-guardian")
        form = self.client.get(url)
        self.assertContains(form, "Tato osoba je poručník")
        self.assertContains(form, 'name="end_year"')
        self.assertNotContains(form, 'name="relationship_type_code"')
        missing = self.client.post(url, self.data(direction=""))
        self.assertContains(missing, "Formulář se nepodařilo uložit")
        self.assertFalse(Relationship.objects.exists())

        for direction, guardian in (
            ("ward", self.person),
            ("guardian", self.other),
        ):
            with self.subTest(direction=direction):
                response = self.client.post(
                    url,
                    self.data(
                        direction=direction,
                        date_precision=DatePrecision.RANGE,
                        start_year=1990,
                        end_year=1999,
                    ),
                )
                self.assertEqual(response.status_code, 302)
                edge = Relationship.objects.get()
                self.assertEqual(edge.relationship_type.code, "guardian")
                self.assertEqual(edge.person_a, guardian)
                card = self.client.get(self.url("relationships"))
                self.assertContains(card, "Období:")
                self.assertContains(card, "1990–1999")
                edge.delete()

    def test_period_is_offered_only_for_range_types(self) -> None:
        form = self.client.get(self.url("relationship-create-parent"))
        self.assertContains(form, "data-relationship-range hidden")
        self.assertContains(
            form, 'data-range-types="step_parent foster_parent"'
        )
        ranged = {
            "date_precision": DatePrecision.RANGE,
            "start_year": 1990,
            "end_year": 1999,
        }
        rejected = self.client.post(
            self.url("relationship-create-parent"),
            self.data(relationship_type_code="adoptive_parent", **ranged),
        )
        self.assertContains(rejected, "nepodporuje časové rozmezí")
        self.assertFalse(Relationship.objects.exists())
        accepted = self.client.post(
            self.url("relationship-create-parent"),
            self.data(relationship_type_code="foster_parent", **ranged),
        )
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(Relationship.objects.get().end_year, 1999)

    # --- úprava ------------------------------------------------------------

    def test_type_changes_within_parent_category(self) -> None:
        edge = self.create("parent")
        url = self.url("relationship-edit", edge.pk)
        self.assertContains(
            self.client.get(url), "jen v rámci nabízené skupiny"
        )
        response = self.client.post(
            url, self.data(relationship_type_code="adoptive_parent")
        )
        self.assertEqual(response.status_code, 302)
        edge.refresh_from_db()
        self.assertEqual(edge.relationship_type.code, "adoptive_parent")

        for code in ("guardian", "partner"):
            with self.subTest(code=code):
                rejected = self.client.post(
                    url, self.data(relationship_type_code=code)
                )
                self.assertContains(rejected, "Formulář se nepodařilo uložit")
                with self.assertRaises(ValidationError):
                    update_person_relationship(
                        person=self.person,
                        relationship=edge,
                        data=RelationshipDetailsInput(),
                        actor=self.editor,
                        relationship_type_code=code,
                    )
        edge.refresh_from_db()
        self.assertEqual(edge.relationship_type.code, "adoptive_parent")

        guardian = self.create("guardian", counterpart=self.third)
        form = self.client.get(self.url("relationship-edit", guardian.pk))
        self.assertNotContains(form, 'name="relationship_type_code"')
        with self.assertRaises(ValidationError):
            update_person_relationship(
                person=self.person,
                relationship=guardian,
                data=RelationshipDetailsInput(),
                actor=self.editor,
                relationship_type_code="step_parent",
            )

    def test_type_change_rechecks_duplicate(self) -> None:
        self.create("parent", "adoptive_parent")
        edge = self.create("parent")
        response = self.client.post(
            self.url("relationship-edit", edge.pk),
            self.data(relationship_type_code="adoptive_parent"),
        )
        self.assertContains(response, "Formulář se nepodařilo uložit")
        with self.assertRaises(ValidationError):
            update_person_relationship(
                person=self.person,
                relationship=edge,
                data=RelationshipDetailsInput(),
                actor=self.editor,
                relationship_type_code="adoptive_parent",
            )
        edge.refresh_from_db()
        self.assertEqual(edge.relationship_type.code, "biological_parent")

    def test_cycle_checks_all_parent_types_but_not_guardian(self) -> None:
        self.create("parent", "step_parent")
        with self.assertRaises(ValidationError):
            self.create("child", "foster_parent")
        # poručenství opačným směrem rodičovský cyklus netvoří
        self.create("ward")

    # --- sourozenci, popisky, lifecycle, práva -------------------------

    def test_only_biological_parent_derives_siblings(self) -> None:
        for kind, code in (
            ("child", "adoptive_parent"),
            ("child", "step_parent"),
            ("child", "foster_parent"),
            ("ward", None),
        ):
            with self.subTest(code=code or "guardian"):
                for child in (self.other, self.third):
                    self.create(kind, code, counterpart=child)
                self.assertEqual(
                    list(get_biological_siblings(person=self.other)), []
                )
                Relationship.objects.all().delete()
        for child in (self.other, self.third):
            self.create("child", counterpart=child)
        self.assertEqual(
            list(get_biological_siblings(person=self.other)), [self.third]
        )

    def test_labels_follow_counterpart_gender(self) -> None:
        self.create("parent", "adoptive_parent", counterpart=self.third)
        self.create("parent", "foster_parent", counterpart=self.other)
        labels = self.labels(self.person)
        self.assertEqual(labels[self.third.pk], ["adoptivní otec"])
        self.assertEqual(labels[self.other.pk], ["pěstounka"])
        Relationship.objects.all().delete()
        self.create("guardian", counterpart=self.third)
        self.create("ward", counterpart=self.other)
        labels = self.labels(self.person)
        self.assertEqual(labels[self.third.pk], ["poručník"])
        self.assertEqual(labels[self.other.pk], ["svěřenkyně"])

    def test_lifecycle_for_guardian_and_adoptive_parent(self) -> None:
        for kind, code, label, title in (
            ("guardian", None, "Poručnice", "Poručník a svěřenec"),
            ("parent", "adoptive_parent", "Adoptivní matka",
             "Adoptivní rodič a dítě"),
        ):
            with self.subTest(label=label):
                edge = self.create(kind, code)
                context = {
                    "person": self.person,
                    "relationship": edge,
                    "actor": self.editor,
                }
                archive_person_relationship(**context)
                self.assertContains(
                    self.client.get(self.url("relationship-archive-list")),
                    label,
                )
                restore_person_relationship(**context)
                trash_person_relationship(**context)
                self.assertContains(
                    self.client.get("/kos/"), title
                )
                restore_trashed_person_relationship(
                    relationship=edge, actor=self.editor
                )
                trash_person_relationship(**context)
                purge_trashed_relationship(
                    relationship=edge, actor=self.editor
                )
                self.assertFalse(
                    Relationship.objects.filter(pk=edge.pk).exists()
                )

    def test_reader_cannot_create_anything(self) -> None:
        reader = self.user("care-reader", "Čtenář")
        self.client.force_login(reader)
        for kind in ("parent", "child", "guardian"):
            with self.subTest(kind=kind):
                url = self.url(f"relationship-create-{kind}")
                self.assertEqual(self.client.get(url).status_code, 403)
                response = self.client.post(url, self.data(direction="ward"))
                self.assertEqual(response.status_code, 403)
                with self.assertRaises(PermissionDenied):
                    create_person_relationship(
                        person=self.person,
                        kind=kind,
                        counterpart=self.other,
                        data=RelationshipDetailsInput(),
                        actor=reader,
                    )
        self.assertNotContains(
            self.client.get(self.url("relationships")),
            "Přidat poručníka",
        )
        self.assertFalse(Relationship.objects.exists())

    def test_card_query_count_does_not_grow(self) -> None:
        self.create("guardian", start_year=1990, date_precision="year")

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(self.url("relationships"))
            self.assertEqual(response.status_code, 200)
            return len(queries)

        baseline = count()
        for index in range(4):
            self.create(
                "guardian",
                counterpart=self.make(f"Další {index}"),
                start_year=1991,
                date_precision="year",
            )
        self.assertEqual(count(), baseline)

    def test_system_types_are_unchanged(self) -> None:
        self.assertEqual(
            set(
                RelationshipType.objects.filter(
                    category="parent_child"
                ).values_list("code", flat=True)
            ),
            set(PERSON_PARENT_TYPE_CODES),
        )
