from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel
from health.models import HealthRecord, HealthRecordType
from health.use_cases import soft_delete_health_record

from .models import Person
from .trash_views import empty_trash_message

DELETE = ("health", "delete_healthrecord")
RESTRICTED = ("accounts", "view_restricted_content")
DEMO_ADMIN = "stemma-demo-administrator"


class TrashHealthRecordTests(TestCase):
    def setUp(self) -> None:
        self.person = Person.objects.create(
            first_name="Anna",
            last_name="Nováková",
            access_level=AccessLevel.PUBLIC,
        )
        self.record_type = HealthRecordType.objects.create(
            code="trash-checkup", name="Prohlídka"
        )
        self.author = self.user("health-author", DELETE, RESTRICTED)
        self.other = self.user("health-other", DELETE, RESTRICTED)
        self.client.force_login(self.author)

    @staticmethod
    def user(username, *permissions, **values):
        actor = get_user_model().objects.create_user(
            username=username, **values
        )
        for app_label, codename in permissions:
            actor.user_permissions.add(
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename
                )
            )
        return actor

    def deleted(self, title="Zápis", actor=None) -> HealthRecord:
        record = HealthRecord.objects.create(
            person=self.person,
            record_type=self.record_type,
            title=title,
            access_level=AccessLevel.RESTRICTED,
        )
        return soft_delete_health_record(
            health_record=record,
            person=self.person,
            actor=actor or self.author,
            reason="Omyl",
        )

    @staticmethod
    def url(name, record) -> str:
        return reverse(f"trash:{name}", args=("zdravotni-zaznam", record.pk))

    def page(self, client=None):
        return (client or self.client).get(reverse("trash:list"))

    def test_author_sees_and_restores_own_record(self) -> None:
        record = self.deleted("Můj zápis")

        page = self.page()
        self.assertContains(page, "Zdravotní záznam")
        self.assertContains(page, "Prohlídka: Můj zápis")
        self.assertContains(page, "Anna Nováková")
        self.assertContains(page, "Důvod smazání: Omyl")
        self.assertContains(page, "Zdravotní záznam nelze trvale smazat.")
        self.assertNotContains(page, ">Smazat trvale</a>")
        self.assertNotContains(page, "Vysypat můj koš")

        response = self.client.post(self.url("restore", record))

        self.assertRedirects(response, reverse("trash:list"))
        record.refresh_from_db()
        self.assertIsNone(record.deleted_at)

    def test_other_user_with_permission_gets_404(self) -> None:
        record = self.deleted("Cizí zápis")
        self.client.force_login(self.other)

        self.assertNotContains(self.page(), "Cizí zápis")
        self.assertEqual(
            self.client.post(self.url("restore", record)).status_code, 404
        )
        record.refresh_from_db()
        self.assertIsNotNone(record.deleted_at)

    @override_settings(DEBUG=True)
    def test_demo_administrator_sees_nothing_of_others(self) -> None:
        record = self.deleted("Cizí zápis")
        self.client.force_login(self.user(DEMO_ADMIN, DELETE, RESTRICTED))
        self.assertNotContains(self.page(), "Cizí zápis")
        self.assertEqual(
            self.client.post(self.url("restore", record)).status_code, 404
        )

    @patch("health.permissions.can_view_all_trash", return_value=True)
    @patch("people.trash.can_view_all_trash", return_value=True)
    def test_trash_admin_needs_permission_and_content_policy(
        self, *_admin
    ) -> None:
        """Role admina Koše sama nenahrazuje oprávnění ani content policy.

        Superuser má oprávnění všechna, proto se role nasazuje běžnému účtu.
        """

        record = self.deleted("Cizí zápis")
        cases = (
            ((), False),
            ((DELETE,), False),
            ((RESTRICTED,), False),
            ((DELETE, RESTRICTED), True),
        )
        admin = self.user("health-admin")
        for permissions, visible in cases:
            with self.subTest(permissions=permissions):
                admin.user_permissions.set(
                    Permission.objects.get(
                        content_type__app_label=app_label, codename=codename
                    )
                    for app_label, codename in permissions
                )
                admin = get_user_model().objects.get(pk=admin.pk)
                self.client.force_login(admin)
                response = self.page()
                if DELETE not in permissions:
                    # Bez práva mazat zdravotní záznamy Koš vůbec není.
                    self.assertEqual(response.status_code, 404)
                    continue
                if visible:
                    self.assertContains(response, "Cizí zápis")
                    self.assertContains(response, "Smazal: health-author")
                else:
                    self.assertNotContains(response, "Cizí zápis")

        self.assertRedirects(
            self.client.post(self.url("restore", record)),
            reverse("trash:list"),
        )

    def test_record_without_deleted_by_is_admin_only(self) -> None:
        record = self.deleted("Bez autora")
        HealthRecord.objects.filter(pk=record.pk).update(deleted_by=None)

        self.assertNotContains(self.page(), "Bez autora")
        self.assertEqual(
            self.client.post(self.url("restore", record)).status_code, 404
        )
        superuser = self.user("health-super", is_superuser=True)
        self.client.force_login(superuser)
        self.assertContains(self.page(), "Bez autora")

    def test_no_permanent_delete_even_directly(self) -> None:
        record = self.deleted()
        superuser = self.user("health-super2", is_superuser=True)
        for client_actor in (self.author, superuser):
            with self.subTest(actor=client_actor.username):
                self.client.force_login(client_actor)
                for method in (self.client.get, self.client.post):
                    self.assertEqual(
                        method(self.url("purge", record)).status_code, 404
                    )
        self.assertTrue(HealthRecord.objects.filter(pk=record.pk).exists())

    def test_empty_trash_skips_health_records(self) -> None:
        self.deleted("První")
        self.deleted("Druhý")

        response = self.client.post(reverse("trash:empty"), follow=True)

        self.assertContains(
            response,
            "V koši nebylo nic ke smazání. Zdravotní záznamy (2) v koši "
            "zůstávají, nelze je trvale smazat.",
        )
        self.assertEqual(
            HealthRecord.objects.filter(deleted_at__isnull=False).count(), 2
        )
        self.assertEqual(
            empty_trash_message(3, 0, 1),
            "Trvale smazány 3 položky. Zdravotní záznamy (1) v koši "
            "zůstávají, nelze je trvale smazat.",
        )

    def test_reader_and_anonymous_get_404(self) -> None:
        record = self.deleted()
        reader = self.user("health-reader", RESTRICTED)
        for actor in (reader, None):
            with self.subTest(actor=actor):
                self.client.logout()
                if actor:
                    self.client.force_login(actor)
                self.assertEqual(self.page().status_code, 404)
                self.assertEqual(
                    self.client.post(self.url("restore", record)).status_code,
                    404,
                )

    def test_navigation_link_for_health_only_user(self) -> None:
        self.assertContains(
            self.client.get(reverse("people:index")),
            f'href="{reverse("trash:list")}"',
        )

    def test_health_tab_points_to_trash(self) -> None:
        self.deleted("Smazaný zápis")
        response = self.client.get(
            reverse("people:health", args=(self.person.pk,))
        )

        self.assertContains(
            response, "Smazané zdravotní záznamy najdete v Koši"
        )
        self.assertNotContains(response, "Smazaný zápis")

    def test_query_count_is_constant(self) -> None:
        self.deleted("Zápis 0")

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(self.page().status_code, 200)
            return len(queries)

        baseline = count()
        for index in range(1, 6):
            self.deleted(f"Zápis {index}")
        self.assertEqual(count(), baseline)

    def test_deleted_at_order(self) -> None:
        older = self.deleted("Starší")
        HealthRecord.objects.filter(pk=older.pk).update(
            deleted_at=timezone.now() - timezone.timedelta(days=1)
        )
        self.deleted("Novější")
        content = self.page().content.decode()
        self.assertLess(content.index("Novější"), content.index("Starší"))
