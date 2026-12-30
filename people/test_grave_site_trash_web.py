"""Vazby osoby na hrob v osobním Koši (docs/06 bod 234)."""

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel
from places.models import GraveSite, PersonGraveSite

from .models import Person
from .pdf_exports import get_person_pdf_export
from .test_grave_site_write_web import GraveTestCase
from .test_residence_write_web import HTMX


class GraveLinkTrashTests(GraveTestCase):
    def trash_page(self) -> str:
        return self.client.get(reverse("trash:list")).content.decode()

    @staticmethod
    def trash_url(name: str, pk: int) -> str:
        return reverse(f"trash:{name}", args=("vazba-na-hrob", pk))

    def trashed(self, grave=None, **values: object) -> PersonGraveSite:
        return self.link(
            grave,
            **{"deleted_at": timezone.now(), "deleted_by": self.editor}
            | values,
        )

    def test_active_and_archived_round_trip(self) -> None:
        self.client.force_login(self.editor)
        for archived in (False, True):
            with self.subTest(archived=archived):
                link = self.link(
                    archived_at=timezone.now() if archived else None
                )
                url = self.link_url("trash", link)
                self.assertContains(self.client.get(url), "osobního koše")
                self.assertRedirects(
                    self.client.post(url, {"reason": "Omyl"}),
                    self.url(
                        "grave-link-archive-list"
                        if archived
                        else "grave-sites",
                        self.person.pk,
                    ),
                )
                link.refresh_from_db()
                self.assertEqual(link.deleted_by, self.editor)
                page = self.trash_page()
                self.assertIn(f"Městský hřbitov ({self.role.name})", page)
                self.assertIn("Důvod smazání: Omyl", page)
                self.assertEqual("byla v archivu" in page, archived)
                self.client.post(self.trash_url("restore", link.pk))
                link.refresh_from_db()
                self.assertIsNone(link.deleted_at)
                self.assertEqual(link.archived_at is not None, archived)

    def test_htmx_delete_refreshes_card(self) -> None:
        link = self.link()
        self.client.force_login(self.editor)
        response = self.client.post(self.link_url("trash", link), headers=HTMX)
        self.assertContains(response, "Záznam byl přesunut do koše.")
        self.assertNotContains(response, "Městský hřbitov")

    def test_only_author_may_delete(self) -> None:
        link = self.link()
        url = self.link_url("trash", link)
        for actor in (None, self.reader, self.other_editor):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            with self.subTest(actor=actor):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url).status_code, 403)
                self.assertNotContains(self.client.get(self.card), url)
        link.refresh_from_db()
        self.assertIsNone(link.deleted_at)
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(self.card), url)

    def test_unavailable_records_share_missing_404(self) -> None:
        links = (
            self.link(access_level=AccessLevel.RESTRICTED),
            self.link(self.grave(access_level=AccessLevel.RESTRICTED)),
            self.link(person=self.other_person),
            self.trashed(),
        )
        self.client.force_login(self.editor)
        for method in ("get", "post"):
            self.assert_same_404(
                [self.link_url("trash", link) for link in links],
                missing=self.url("grave-link-trash", self.person.pk, 999_999),
                method=method,
            )

    def test_foreign_or_hidden_trash_item_is_404(self) -> None:
        hidden_person = Person.objects.create(
            first_name="Skrytá", access_level=AccessLevel.RESTRICTED
        )
        items = (
            self.trashed(deleted_by=self.other_editor),
            self.trashed(access_level=AccessLevel.RESTRICTED),
            self.trashed(self.grave(access_level=AccessLevel.RESTRICTED)),
            self.trashed(person=hidden_person),
            self.link(),
        )
        self.client.force_login(self.editor)
        self.assertIn("Koš je prázdný.", self.trash_page())
        for item in items:
            for name in ("restore", "purge"):
                self.assertEqual(
                    self.client.post(self.trash_url(name, item.pk)).status_code,
                    404,
                )
        self.assertEqual(PersonGraveSite.objects.count(), len(items))

    def test_trash_is_closed_without_permission(self) -> None:
        item = self.trashed(deleted_by=self.reader)
        for actor in (None, self.reader):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            for name in ("restore", "purge"):
                self.assertEqual(
                    self.client.post(self.trash_url(name, item.pk)).status_code,
                    404,
                )
        self.assertTrue(PersonGraveSite.objects.filter(pk=item.pk).exists())

    def test_restore_refuses_active_duplicate(self) -> None:
        grave = self.grave()
        item = self.trashed(grave)
        from_archive = self.trashed(grave, archived_at=timezone.now())
        self.link(grave)
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.post(self.trash_url("restore", item.pk)),
            "aktivní vazbu se stejnou",
        )
        item.refresh_from_db()
        self.assertIsNotNone(item.deleted_at)
        # Do archivu se vrátit smí, duplicitu hlídá až obnova z archivu.
        self.client.post(self.trash_url("restore", from_archive.pk))
        from_archive.refresh_from_db()
        self.assertIsNone(from_archive.deleted_at)

    def test_purge_deletes_only_link(self) -> None:
        grave = self.grave(place=self.place)
        item = self.trashed(grave)
        other = self.link(grave, person=self.other_person)
        self.client.force_login(self.editor)
        url = self.trash_url("purge", item.pk)
        response = self.client.get(url)
        self.assertContains(response, "Samotné hrobové místo zůstane.")
        self.assertNotContains(response, "Odpojí se")
        self.assertRedirects(self.client.post(url), reverse("trash:list"))
        self.assertEqual(list(PersonGraveSite.objects.all()), [other])
        self.assertTrue(GraveSite.objects.filter(pk=grave.pk).exists())
        self.assertTrue(Person.objects.filter(pk=self.person.pk).exists())

    def test_empty_trash_removes_only_own(self) -> None:
        self.trashed()
        foreign = self.trashed(deleted_by=self.other_editor)
        self.client.force_login(self.editor)
        self.client.post(reverse("trash:empty"))
        self.assertEqual(list(PersonGraveSite.objects.all()), [foreign])
        self.assertEqual(GraveSite.objects.count(), 2)

    def test_hidden_place_name_does_not_leak_into_trash(self) -> None:
        item = self.trashed(
            self.grave(
                cemetery_name="",
                latitude=50,
                longitude=14,
                place=self.hidden_place,
            )
        )
        self.client.force_login(self.editor)
        self.assertIn("Hrobové nebo pamětní místo", self.trash_page())
        self.assertNotIn("Tajná osada", self.trash_page())
        self.assertNotContains(
            self.client.get(self.trash_url("purge", item.pk)), "Tajná osada"
        )

    def test_pdf_and_card_exclude_trashed(self) -> None:
        self.trashed()
        export = get_person_pdf_export(
            person_id=self.person.pk, actor=self.administrator
        )
        self.assertNotIn("Městský hřbitov", str(export))
        self.client.force_login(self.administrator)
        self.assertNotContains(self.client.get(self.card), "Městský hřbitov")

    @override_settings(DEBUG=True)
    def test_trash_query_count_does_not_grow(self) -> None:
        self.client.force_login(self.editor)
        self.trashed(self.grave(place=self.place))
        self.trash_page()

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.trash_page()
            return len(queries)

        baseline = count()
        for _ in range(4):
            self.trashed(self.grave(place=self.place))
        self.assertEqual(count(), baseline)
