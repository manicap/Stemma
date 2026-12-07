from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.life_events import get_life_event_kind
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.services import trash_event
from events.use_cases import purge_trashed_life_event
from materials.choices import AttachmentPrivacyStatus, FileStatus
from materials.models import (
    Attachment,
    AttachmentCategory,
    AttachmentRole,
    EventAttachment,
    EventSource,
    RelationshipAttachment,
    RelationshipSource,
    Source,
    SourceRole,
    SourceType,
)
from materials.services import get_or_create_owned_vault

from .models import Person, Relationship, RelationshipType
from .services import trash_relationship
from .trash_views import disconnect_message

BLOCKED = (
    "Položku nelze trvale smazat, protože je napojena na materiály, "
    "ke kterým nemáte přístup."
)


class TrashPurgeLinkTests(TestCase):
    def setUp(self) -> None:
        self.editor = self.user("link-editor")
        self.owner = self.user("link-owner")
        self.client.force_login(self.editor)
        self.anna = self.person("Anna")
        self.bob = self.person("Bob")
        self.category = AttachmentCategory.objects.create(
            code="purge-test", name="Test"
        )
        self.attachment_role = AttachmentRole.objects.create(
            code="purge-test", name="Test"
        )
        self.source_type = SourceType.objects.create(
            code="purge-test", name="Test"
        )
        self.source_role = SourceRole.objects.create(
            code="purge-test", name="Test", sort_order=1
        )
        self.sequence = 0

    @staticmethod
    def user(username):
        actor = get_user_model().objects.create_user(username=username)
        actor.groups.add(Group.objects.get(name="Editor"))
        return actor

    @staticmethod
    def person(first) -> Person:
        return Person.objects.create(
            first_name=first,
            last_name="Test",
            access_level=AccessLevel.PUBLIC,
        )

    def event(self) -> Event:
        event = Event.objects.create(
            created_by=self.editor,
            event_type=EventType.objects.get(code="education"),
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=1950,
        )
        EventParticipant.objects.create(
            event=event,
            person=self.anna,
            role=ParticipantRole.objects.get(
                code=get_life_event_kind("education").role_code
            ),
        )
        return event

    def relationship(self) -> Relationship:
        return Relationship.objects.create(
            created_by=self.editor,
            relationship_type=RelationshipType.objects.get(code="partner"),
            person_a=self.anna,
            person_b=self.bob,
            date_precision=DatePrecision.UNKNOWN,
            date_qualifier=DateQualifier.NONE,
            access_level=AccessLevel.PUBLIC,
        )

    def trash(self, item):
        if isinstance(item, Event):
            trash_event(event=item, deleted_by=self.editor)
        else:
            trash_relationship(relationship=item, deleted_by=self.editor)
        return item

    def attachment(self, **values) -> Attachment:
        self.sequence += 1
        values.setdefault(
            "vault", get_or_create_owned_vault(owner=self.owner)
        )
        return Attachment.objects.create(
            category=self.category,
            original_filename=f"{self.sequence}.pdf",
            storage_key=f"attachments/purge/{self.sequence}.pdf",
            mime_type="application/pdf",
            size_bytes=1,
            sha256="a" * 64,
            file_status=FileStatus.AVAILABLE,
            created_by=self.owner,
            **values,
        )

    def source(self, **values) -> Source:
        return Source.objects.create(
            source_type=self.source_type,
            title="Zdroj",
            created_by=self.editor,
            **values,
        )

    def link_attachment(self, item, attachment=None, **values):
        model, field = (
            (EventAttachment, "event")
            if isinstance(item, Event)
            else (RelationshipAttachment, "relationship")
        )
        return model.objects.create(
            attachment=attachment or self.attachment(),
            role=self.attachment_role,
            created_by=self.editor,
            **{field: item},
            **values,
        )

    def link_source(self, item, source=None, **values):
        model, field = (
            (EventSource, "event")
            if isinstance(item, Event)
            else (RelationshipSource, "relationship")
        )
        return model.objects.create(
            source=source or self.source(),
            role=self.source_role,
            support_strength="confirms",
            created_by=self.editor,
            **{field: item},
            **values,
        )

    @staticmethod
    def url(item) -> str:
        kind = "udalost" if isinstance(item, Event) else "vazba"
        return reverse("trash:purge", args=(kind, item.pk))

    @staticmethod
    def exists(item) -> bool:
        return type(item).objects.filter(pk=item.pk).exists()

    def test_purge_removes_links_but_keeps_materials(self) -> None:
        for factory in (self.event, self.relationship):
            with self.subTest(kind=factory.__name__):
                item = factory()
                other = self.event()
                attachment, source = self.attachment(), self.source()
                links = [
                    self.link_attachment(item, attachment),
                    self.link_source(item, source),
                ]
                kept = [
                    self.link_attachment(other, attachment),
                    self.link_source(other, source),
                ]
                self.trash(item)

                response = self.client.post(self.url(item))

                self.assertRedirects(response, reverse("trash:list"))
                self.assertFalse(self.exists(item))
                for link in links:
                    self.assertFalse(self.exists(link))
                for survivor in (attachment, source, *kept):
                    self.assertTrue(self.exists(survivor))

    def test_archived_and_deleted_links_are_removed(self) -> None:
        for factory in (self.event, self.relationship):
            with self.subTest(kind=factory.__name__):
                item = factory()
                links = [
                    self.link_attachment(item, archived_at=timezone.now()),
                    self.link_source(item, deleted_at=timezone.now()),
                ]
                self.trash(item)

                response = self.client.post(self.url(item))

                self.assertEqual(response.status_code, 302)
                for link in links:
                    self.assertFalse(self.exists(link))

    def test_invisible_link_blocks_without_leaking(self) -> None:
        private = {"privacy_status": AttachmentPrivacyStatus.PRIVATE}
        hidden = {"access_level": AccessLevel.ADMIN_ONLY}
        cases = {
            "vault": lambda i: self.link_attachment(
                i, self.attachment(**private)
            ),
            "attachment-level": lambda i: self.link_attachment(
                i, self.attachment(**hidden)
            ),
            "attachment-link": lambda i: self.link_attachment(i, **hidden),
            "source-level": lambda i: self.link_source(
                i, self.source(**hidden)
            ),
            "source-link": lambda i: self.link_source(
                i, deleted_at=timezone.now(), **hidden
            ),
        }
        for factory in (self.event, self.relationship):
            for name, make_hidden in cases.items():
                with self.subTest(kind=factory.__name__, case=name):
                    item = factory()
                    visible = self.link_source(item)
                    link = make_hidden(item)
                    self.trash(item)

                    for response in (
                        self.client.get(self.url(item)),
                        self.client.post(self.url(item)),
                    ):
                        self.assertContains(response, BLOCKED)
                        self.assertNotContains(response, "Odpojí se")
                        self.assertNotContains(response, 'type="submit">Smazat')

                    for survivor in (item, visible, link):
                        self.assertTrue(self.exists(survivor))
                    # Uklidit, aby se vazby partnerů nekřížily.
                    link.delete()
                    visible.delete()
                    item.delete()

    def test_own_private_attachment_does_not_block(self) -> None:
        item = self.event()
        self.link_attachment(
            item,
            self.attachment(
                vault=get_or_create_owned_vault(owner=self.editor),
                privacy_status=AttachmentPrivacyStatus.PRIVATE,
            ),
        )
        self.trash(item)

        self.assertContains(
            self.client.get(self.url(item)), "Odpojí se 1 příloha."
        )
        self.assertEqual(self.client.post(self.url(item)).status_code, 302)

    def test_confirmation_counts_materials(self) -> None:
        item = self.event()
        self.link_attachment(item)
        self.link_attachment(item)
        self.link_source(item)
        plain = self.event()
        self.trash(item)
        self.trash(plain)

        self.assertContains(
            self.client.get(self.url(item)),
            "Odpojí se 2 přílohy a 1 zdroj. Samotné přílohy a zdroje "
            "zůstanou zachovány v Materiálech.",
        )
        self.assertNotContains(
            self.client.get(self.url(plain)), "Odpojí se"
        )

    def test_disconnect_message_inflection(self) -> None:
        for args, start in (
            ((1, 0), "Odpojí se 1 příloha."),
            ((5, 0), "Odpojí se 5 příloh."),
            ((0, 2), "Odpojí se 2 zdroje."),
            ((0, 5), "Odpojí se 5 zdrojů."),
        ):
            with self.subTest(args=args):
                self.assertTrue(disconnect_message(*args).startswith(start))
        self.assertEqual(disconnect_message(0, 0), "")

    def test_empty_trash_mixed(self) -> None:
        linked, blocked, plain = self.event(), self.relationship(), self.event()
        self.link_attachment(linked)
        hidden = self.link_source(
            blocked, self.source(access_level=AccessLevel.ADMIN_ONLY)
        )
        for item in (linked, blocked, plain):
            self.trash(item)

        response = self.client.post(reverse("trash:empty"), follow=True)

        self.assertContains(
            response,
            "Trvale smazány 2 položky, 1 ponechána (je napojena na "
            "materiály, ke kterým nemáte přístup).",
        )
        self.assertFalse(self.exists(linked))
        self.assertFalse(self.exists(plain))
        self.assertTrue(self.exists(blocked))
        self.assertTrue(self.exists(hidden))

    def test_state_at_submit_decides(self) -> None:
        item = self.trash(self.event())
        self.assertNotContains(self.client.get(self.url(item)), BLOCKED)
        self.link_source(
            item, self.source(access_level=AccessLevel.ADMIN_ONLY)
        )

        with self.assertRaisesMessage(ValidationError, BLOCKED):
            purge_trashed_life_event(event=item, actor=self.editor)
        self.assertTrue(self.exists(item))

    def test_protected_error_restores_links(self) -> None:
        item = self.event()
        link = self.link_source(item)
        self.trash(item)

        with patch.object(
            Event, "delete", side_effect=ProtectedError("x", set())
        ):
            response = self.client.post(self.url(item))

        self.assertContains(response, "chráněný záznam")
        self.assertTrue(self.exists(link))
