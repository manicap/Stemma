from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision

from .derived_selectors import get_visible_person_presentations
from .models import NameType, Person, PersonName
from .name_selectors import get_archived_person_names, get_visible_person_names
from .search_selectors import get_visible_person_browser
from .services import PersonNameInput
from .use_cases import (
    archive_alternative_name,
    create_alternative_name,
    restore_alternative_name,
    update_alternative_name,
)

NAME_PERMISSIONS = ("add_personname", "change_personname")


class PersonNameTests(TestCase):
    def setUp(self) -> None:
        self.person = self.make_person("Anna", "Nováková")
        self.alt = NameType.objects.get(code="alternative_name")
        self.birth = NameType.objects.get(code="birth_name")
        self.editor = self.user("names-editor", "Editor", *NAME_PERMISSIONS)
        self.client.force_login(self.editor)

    @staticmethod
    def make_person(first, last, access_level=AccessLevel.PUBLIC) -> Person:
        return Person.objects.create(
            first_name=first, last_name=last, access_level=access_level
        )

    @staticmethod
    def user(username, group=None, *codenames):
        actor = get_user_model().objects.create_user(username=username)
        if group:
            actor.groups.add(Group.objects.get(name=group))
        for codename in codenames:
            actor.user_permissions.add(
                Permission.objects.get(
                    content_type__app_label="people", codename=codename
                )
            )
        return get_user_model().objects.get(pk=actor.pk)

    def data(self, value="Szabó Anna", **values) -> PersonNameInput:
        values.setdefault("name_type", self.alt)
        return PersonNameInput(value=value, **values)

    def create(self, value="Szabó Anna", person=None, **values) -> PersonName:
        return create_alternative_name(
            person=person or self.person,
            data=self.data(value, **values),
            actor=self.editor,
        )

    def url(self, name, *extra) -> str:
        return reverse(f"people:{name}", args=(self.person.pk, *extra))

    # --- služby a use-cases ---------------------------------------------

    def test_create_update_archive_restore(self) -> None:
        name = self.create("  Szabó   Anna ", note=" maďarsky ")
        self.assertEqual(name.value, "Szabó Anna")
        self.assertEqual(name.normalized_value, "szabo anna")
        self.assertEqual(name.note, "maďarsky")
        self.assertEqual(name.created_by, self.editor)

        name = update_alternative_name(
            person=self.person,
            person_name=name,
            data=self.data("Novák", name_type=self.birth),
            actor=self.editor,
        )
        self.assertEqual(
            (name.value, name.normalized_value, name.name_type),
            ("Novák", "novak", self.birth),
        )

        name = archive_alternative_name(
            person=self.person, person_name=name, actor=self.editor,
            reason=" sňatek ",
        )
        self.assertEqual(name.archive_reason, "sňatek")
        self.assertEqual(get_visible_person_names(
            person=self.person, actor=self.editor), [])
        self.assertEqual(get_archived_person_names(
            person=self.person, actor=self.editor), [name])
        with self.assertRaises(PersonName.DoesNotExist):
            archive_alternative_name(
                person=self.person, person_name=name, actor=self.editor
            )

        name = restore_alternative_name(
            person=self.person, person_name=name, actor=self.editor
        )
        self.assertIsNone(name.archived_at)
        self.assertEqual(name.archive_reason, "")

    def test_validation(self) -> None:
        with self.assertRaises(ValidationError):
            self.create("   ")
        with self.assertRaises(ValidationError):
            self.create(
                "X",
                date_precision=DatePrecision.EXACT,
                start_year=1900,
                start_month=2,
                start_day=31,
            )
        self.alt.is_active = False
        self.alt.save()
        with self.assertRaises(ValidationError):
            self.create("Y")

    def test_permissions(self) -> None:
        name = self.create()
        reader = self.user("names-reader", "Čtenář")
        only_add = self.user("names-add", None, "add_personname")
        for actor in (reader, only_add):
            with self.subTest(actor=actor.username):
                for call in (
                    lambda: update_alternative_name(
                        person=self.person, person_name=name,
                        data=self.data("Z"), actor=actor,
                    ),
                    lambda: archive_alternative_name(
                        person=self.person, person_name=name, actor=actor
                    ),
                    lambda: get_archived_person_names(
                        person=self.person, actor=actor
                    ),
                ):
                    with self.assertRaises(PermissionDenied):
                        call()
        with self.assertRaises(PermissionDenied):
            create_alternative_name(
                person=self.person, data=self.data(), actor=reader
            )

    def test_editor_group_grants_name_permissions_without_direct_grant(
        self,
    ) -> None:
        group_editor = self.user("names-group-editor", "Editor")
        self.assertEqual(
            {
                f"{p.content_type.app_label}.{p.codename}"
                for p in group_editor.user_permissions.all()
            },
            set(),
        )
        name = create_alternative_name(
            person=self.person, data=self.data("Jan"), actor=group_editor
        )
        name = update_alternative_name(
            person=self.person,
            person_name=name,
            data=self.data("Honza"),
            actor=group_editor,
        )
        self.assertEqual(name.value, "Honza")
        reader = self.user("names-reader-group", "Čtenář")
        with self.assertRaises(PermissionDenied):
            create_alternative_name(
                person=self.person, data=self.data(), actor=reader
            )

    def test_administrator_group_grants_name_permissions(self) -> None:
        administrator = self.user("names-group-administrator", "Správce")
        name = create_alternative_name(
            person=self.person, data=self.data("Jan"), actor=administrator
        )
        name = update_alternative_name(
            person=self.person,
            person_name=name,
            data=self.data("Honza"),
            actor=administrator,
        )
        self.assertEqual(name.value, "Honza")

    def test_language_variant_type_is_offered(self) -> None:
        language = NameType.objects.get(code="language_variant")
        self.assertTrue(language.is_active)
        self.assertLess(self.alt.sort_order, language.sort_order)
        self.assertLess(
            language.sort_order,
            NameType.objects.get(code="nickname").sort_order,
        )
        self.assertContains(self.client.get(self.url("name-create")),
                            "Jazyková podoba jména")
        name = self.create("Szabó Anna", name_type=language)
        self.assertEqual(name.name_type, language)

    def test_hidden_access_levels(self) -> None:
        with self.assertRaises(PermissionDenied):
            self.create("Tajné", access_level=AccessLevel.ADMIN_ONLY)
        secret = PersonName.objects.create(
            person=self.person,
            name_type=self.alt,
            value="Tajné",
            normalized_value="tajne",
            access_level=AccessLevel.ADMIN_ONLY,
        )
        self.assertEqual(
            get_visible_person_names(person=self.person, actor=self.editor),
            [],
        )
        with self.assertRaises(PersonName.DoesNotExist):
            archive_alternative_name(
                person=self.person, person_name=secret, actor=self.editor
            )
        other = self.make_person("Bob", "Svoboda")
        foreign = self.create("Cizí", person=other)
        with self.assertRaises(PersonName.DoesNotExist):
            update_alternative_name(
                person=self.person, person_name=foreign,
                data=self.data("X"), actor=self.editor,
            )
        hidden_person = self.make_person(
            "Skrytá", "Osoba", AccessLevel.ADMIN_ONLY
        )
        with self.assertRaises(Person.DoesNotExist):
            self.create("X", person=hidden_person)

    # --- UI ----------------------------------------------------------------

    def test_editor_sees_actions(self) -> None:
        name = self.create()
        page = self.client.get(self.url("detail"))
        self.assertContains(page, "Další jména")
        self.assertContains(page, "Szabó Anna")
        for target in (
            self.url("name-create"),
            self.url("name-edit", name.pk),
            self.url("name-archive", name.pk),
            self.url("name-archive-list"),
        ):
            self.assertContains(page, target)

    def test_reader_sees_only_accessible_names_and_anonymous_no_actions(
        self,
    ) -> None:
        self.create("Veřejné")
        self.create("Pro přihlášené", access_level=AccessLevel.AUTHENTICATED)
        reader = self.user("names-reader", "Čtenář")
        self.client.force_login(reader)
        page = self.client.get(self.url("detail"))
        self.assertContains(page, "Veřejné")
        self.assertContains(page, "Pro přihlášené")
        self.assertNotContains(page, self.url("name-create"))
        self.assertNotContains(page, "Archiv jmen")

        self.client.logout()
        page = self.client.get(self.url("detail"))
        self.assertContains(page, "Veřejné")
        self.assertNotContains(page, "Pro přihlášené")
        self.assertNotContains(page, self.url("name-create"))
        for actor in (reader, None):
            with self.subTest(actor=actor):
                self.client.logout()
                if actor:
                    self.client.force_login(actor)
                self.assertEqual(
                    self.client.get(self.url("name-archive-list")).status_code,
                    404,
                )
                self.assertIn(
                    self.client.get(self.url("name-create")).status_code,
                    (403, 404),
                )

    def test_http_flow(self) -> None:
        response = self.client.post(
            self.url("name-create"),
            {
                "name_type": self.alt.pk,
                "value": "Szabó Anna",
                "normalized_value": "podvrh",
                "date_precision": "unknown",
                "date_qualifier": "none",
                "access_level": "public",
                "verification_status": "unconfirmed",
            },
        )
        self.assertRedirects(response, self.url("detail"))
        name = PersonName.objects.get(person=self.person)
        self.assertEqual(name.normalized_value, "szabo anna")

        response = self.client.post(
            self.url("name-archive", name.pk),
            {"reason": "Duplicita"},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(response["HX-Push-Url"], self.url("detail"))
        archive = self.client.get(self.url("name-archive-list"))
        self.assertContains(archive, "Důvod archivace: Duplicita")
        self.assertContains(archive, self.url("name-restore", name.pk))

        response = self.client.post(self.url("name-restore", name.pk))
        self.assertRedirects(response, self.url("name-archive-list"))
        self.assertContains(self.client.get(self.url("detail")), "Szabó Anna")

    def test_query_count_does_not_grow(self) -> None:
        self.create("Jméno 0")

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(
                    self.client.get(self.url("detail")).status_code, 200
                )
            return len(queries)

        baseline = count()
        for index in range(1, 6):
            self.create(f"Jméno {index}")
        self.assertEqual(count(), baseline)

    # --- vyhledávání a jmenovci ---------------------------------------

    def test_search_finds_alternative_name_with_and_without_diacritics(
        self,
    ) -> None:
        self.create("Szabó Anna")
        for query in ("Szabó", "Szabo", "szabo"):
            with self.subTest(query=query):
                result = get_visible_person_browser(
                    actor=self.editor, query=query
                )
                self.assertIn(
                    self.person.pk,
                    [item.person.pk for item in result.presentations],
                )

    def test_alternative_name_does_not_join_namesake_cohort(self) -> None:
        older = self.make_person("Jan", "Novák")
        younger = self.make_person("Jan", "Novák")
        self.create("Jan Novák", person=self.person)

        suffixes = {
            item.person.pk: item.facts.roman_suffix
            for item in get_visible_person_presentations(actor=self.editor)
        }
        self.assertIsNone(suffixes[self.person.pk])
        self.assertEqual(
            {suffixes[older.pk], suffixes[younger.pk]}, {"I.", "II."}
        )
