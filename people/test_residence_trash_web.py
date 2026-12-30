"""Bydliště v osobním Koši (docs/06 bod 229)."""

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel
from materials.choices import FileStatus
from materials.models import (
    Attachment,
    AttachmentCategory,
    AttachmentRole,
    ResidenceAttachment,
    ResidenceSource,
    Source,
    SourceRole,
    SourceType,
)
from materials.services import get_or_create_owned_vault
from places.models import Place, Residence

from .pdf_exports import get_person_pdf_export
from .test_residence_write_web import HTMX, ResidenceTestCase


class ResidenceTrashTests(ResidenceTestCase):
    def trash_page(self) -> str:
        return self.client.get(reverse("trash:list")).content.decode()

    @staticmethod
    def trash_url(name: str, pk: int) -> str:
        return reverse(f"trash:{name}", args=("bydliste", pk))

    def delete_url(self, residence) -> str:
        return self.url("residence-trash", self.person.pk, residence.pk)

    def trashed(self, **values: object) -> Residence:
        return self.residence(
            **{"deleted_at": timezone.now(), "deleted_by": self.editor}
            | values
        )

    def link_source(self, residence, **values: object) -> Source:
        source_type, _ = SourceType.objects.get_or_create(
            code="test", defaults={"name": "Test"}
        )
        role, _ = SourceRole.objects.get_or_create(
            code="test", defaults={"name": "Test"}
        )
        source = Source.objects.create(
            source_type=source_type, title="Matrika", **values
        )
        ResidenceSource.objects.create(
            residence=residence, source=source, role=role
        )
        return source

    def link_attachment(self, residence) -> Attachment:
        category = AttachmentCategory.objects.create(code="t", name="Test")
        role = AttachmentRole.objects.create(code="t", name="Test")
        attachment = Attachment.objects.create(
            category=category,
            original_filename="dum.pdf",
            storage_key="attachments/purge/dum.pdf",
            mime_type="application/pdf",
            size_bytes=1,
            sha256="a" * 64,
            file_status=FileStatus.AVAILABLE,
            vault=get_or_create_owned_vault(owner=self.editor),
            created_by=self.editor,
        )
        ResidenceAttachment.objects.create(
            residence=residence, attachment=attachment, role=role
        )
        return attachment

    def test_active_and_archived_round_trip(self) -> None:
        self.client.force_login(self.editor)
        for archived in (False, True):
            with self.subTest(archived=archived):
                residence = self.residence(
                    archived_at=timezone.now() if archived else None
                )
                url = self.delete_url(residence)
                self.assertContains(self.client.get(url), "osobního koše")
                self.assertRedirects(
                    self.client.post(url, {"reason": "Omyl"}),
                    self.url(
                        "residence-archive-list" if archived else "residences",
                        self.person.pk,
                    ),
                )
                residence.refresh_from_db()
                self.assertEqual(residence.deleted_by, self.editor)
                page = self.trash_page()
                self.assertIn("Dlouhá 1", page)
                self.assertIn("Důvod smazání: Omyl", page)
                self.assertEqual("byla v archivu" in page, archived)
                self.assertRedirects(
                    self.client.post(self.trash_url("restore", residence.pk)),
                    reverse("trash:list"),
                )
                residence.refresh_from_db()
                self.assertIsNone(residence.deleted_at)
                self.assertEqual(residence.deletion_reason, "")
                self.assertEqual(residence.archived_at is not None, archived)

    def test_htmx_delete_refreshes_card(self) -> None:
        residence = self.residence()
        self.client.force_login(self.editor)
        response = self.client.post(self.delete_url(residence), headers=HTMX)
        self.assertContains(response, "Záznam byl přesunut do koše.")
        self.assertNotContains(response, "Dlouhá 1")
        self.assertNotContains(response, "<html")

    def test_only_author_and_trash_admin_may_delete(self) -> None:
        residence = self.residence()
        authorless = self.residence(created_by=None)
        admin = self.user("trash-admin", "Správce", is_superuser=True)
        card = self.url("residences", self.person.pk)
        for actor in (None, self.reader, self.other_editor):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            with self.subTest(actor=actor):
                for method in (self.client.get, self.client.post):
                    self.assertEqual(
                        method(self.delete_url(residence)).status_code, 403
                    )
                self.assertNotContains(
                    self.client.get(card), self.delete_url(residence)
                )
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(card), self.delete_url(residence))
        self.assertEqual(
            self.client.post(self.delete_url(authorless)).status_code, 403
        )
        self.assertFalse(
            Residence.objects.filter(deleted_at__isnull=False).exists()
        )
        self.client.force_login(admin)
        self.assertEqual(
            self.client.post(self.delete_url(authorless)).status_code, 302
        )

    def test_unavailable_records_share_missing_404(self) -> None:
        records = (
            self.residence(access_level=AccessLevel.RESTRICTED),
            self.residence(place=self.hidden_place),
            self.residence(person=self.other_person),
            self.trashed(),
        )
        self.client.force_login(self.editor)
        for method in ("get", "post"):
            self.assert_same_404(
                [self.delete_url(record) for record in records],
                missing=self.url("residence-trash", self.person.pk, 999_999),
                method=method,
            )

    def test_foreign_or_hidden_trash_item_is_404(self) -> None:
        items = (
            self.trashed(deleted_by=self.other_editor),
            self.trashed(access_level=AccessLevel.RESTRICTED),
            self.residence(),
        )
        self.client.force_login(self.editor)
        self.assertIn("Koš je prázdný.", self.trash_page())
        for item in items:
            for name in ("restore", "purge"):
                self.assertEqual(
                    self.client.post(self.trash_url(name, item.pk)).status_code,
                    404,
                )
        self.assertEqual(Residence.objects.count(), 3)

    def test_trash_is_closed_without_permission(self) -> None:
        item = self.trashed(deleted_by=self.reader)
        for actor in (None, self.reader):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            self.assertEqual(
                self.client.get(reverse("trash:list")).status_code, 404
            )
            self.assertEqual(
                self.client.post(self.trash_url("purge", item.pk)).status_code,
                404,
            )
        self.assertTrue(Residence.objects.filter(pk=item.pk).exists())

    def test_hidden_place_name_does_not_leak_into_trash(self) -> None:
        item = self.trashed(place=self.hidden_place)
        self.client.force_login(self.editor)
        self.assertIn("Dlouhá 1", self.trash_page())
        self.assertNotIn("Tajná osada", self.trash_page())
        self.assertNotContains(
            self.client.get(self.trash_url("purge", item.pk)), "Tajná osada"
        )

    def test_purge_disconnects_materials_and_keeps_place(self) -> None:
        item = self.trashed(place=self.place)
        source = self.link_source(item)
        attachment = self.link_attachment(item)
        self.client.force_login(self.editor)
        url = self.trash_url("purge", item.pk)
        response = self.client.get(url)
        self.assertContains(response, "Odpojí se 1 příloha a 1 zdroj.")
        self.assertContains(response, "nenávratně smazáno")
        self.client.post(url)
        self.assertFalse(Residence.objects.filter(pk=item.pk).exists())
        self.assertFalse(ResidenceSource.objects.exists())
        self.assertFalse(ResidenceAttachment.objects.exists())
        self.assertTrue(Source.objects.filter(pk=source.pk).exists())
        self.assertTrue(Attachment.objects.filter(pk=attachment.pk).exists())
        self.assertTrue(Place.objects.filter(pk=self.place.pk).exists())

    def test_inaccessible_source_blocks_purge(self) -> None:
        item = self.trashed()
        self.link_source(item, access_level=AccessLevel.RESTRICTED)
        self.client.force_login(self.editor)
        response = self.client.post(self.trash_url("purge", item.pk))
        self.assertContains(response, "ke kterým nemáte přístup")
        self.assertTrue(Residence.objects.filter(pk=item.pk).exists())
        self.assertTrue(ResidenceSource.objects.exists())

    def test_empty_trash_removes_only_own_purgeable(self) -> None:
        mine = self.trashed()
        blocked = self.trashed()
        foreign = self.trashed(deleted_by=self.other_editor)
        self.link_source(mine)
        self.link_source(blocked, access_level=AccessLevel.RESTRICTED)
        self.client.force_login(self.editor)
        self.client.post(reverse("trash:empty"))
        self.assertCountEqual(
            Residence.objects.values_list("pk", flat=True),
            [blocked.pk, foreign.pk],
        )
        self.assertEqual(ResidenceSource.objects.count(), 1)

    def test_pdf_and_card_exclude_trashed(self) -> None:
        self.trashed()
        export = get_person_pdf_export(
            person_id=self.person.pk, actor=self.administrator
        )
        self.assertNotIn("Dlouhá 1", str(export))
        self.client.force_login(self.administrator)
        self.assertNotContains(
            self.client.get(self.url("residences", self.person.pk)), "Dlouhá 1"
        )

    @override_settings(DEBUG=True)
    def test_trash_query_count_does_not_grow(self) -> None:
        self.client.force_login(self.editor)
        self.trashed(place=self.place)
        self.trash_page()

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.trash_page()
            return len(queries)

        baseline = count()
        for _ in range(4):
            self.trashed(place=self.place)
        self.assertEqual(count(), baseline)
