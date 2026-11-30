from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.life_events import LIFE_EVENT_KINDS, get_life_event_kind
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.services import (
    archive_event,
    purge_event,
    restore_trashed_event,
    trash_event,
)

from .models import Person, Relationship, RelationshipType
from .services import (
    archive_relationship,
    purge_relationship,
    restore_trashed_relationship,
    trash_relationship,
)

DEMO_ADMIN = "stemma-demo-administrator"


class TrashWebTests(TestCase):
    def setUp(self) -> None:
        self.anna = self.person("Anna", "Nováková")
        self.bob = self.person("Bob", "Svoboda")
        self.editor = self.user("Editor", "trash-editor")
        self.other = self.user("Editor", "trash-other")
        self.reader = self.user("Čtenář", "trash-reader")
        self.client.force_login(self.editor)

    # --- fixtures --------------------------------------------------------

    @staticmethod
    def person(first, last="Test", **values) -> Person:
        values.setdefault("access_level", AccessLevel.PUBLIC)
        return Person.objects.create(
            first_name=first, last_name=last, **values
        )

    @staticmethod
    def user(group, username, **values):
        actor = get_user_model().objects.create_user(
            username=username, **values
        )
        if group:
            actor.groups.add(Group.objects.get(name=group))
        return actor

    @staticmethod
    def superuser(username="trash-super"):
        actor = get_user_model().objects.create_user(username=username)
        actor.is_superuser = True
        actor.save()
        return actor

    def make_event(self, code="education", person=None, title="Zkouška-A"):
        kind = get_life_event_kind(code)
        event = Event.objects.create(
            event_type=EventType.objects.get(code=code),
            title=title,
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=1950,
        )
        EventParticipant.objects.create(
            event=event,
            person=person or self.anna,
            role=ParticipantRole.objects.get(code=kind.role_code),
        )
        return event

    @staticmethod
    def rel(code, a, b) -> Relationship:
        return Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code=code),
            person_a=a,
            person_b=b,
            date_precision=DatePrecision.UNKNOWN,
            date_qualifier=DateQualifier.NONE,
            access_level=AccessLevel.PUBLIC,
        )

    def trash_event_http(self, event, person=None, reason="", client=None):
        return (client or self.client).post(
            reverse(
                "people:event-trash",
                args=((person or self.anna).pk, event.pk),
            ),
            {"reason": reason},
        )

    def trash_rel_http(self, relationship, person=None, reason=""):
        return self.client.post(
            reverse(
                "people:relationship-trash",
                args=((person or self.anna).pk, relationship.pk),
            ),
            {"reason": reason},
        )

    @staticmethod
    def trash_url(name, kind, obj):
        return reverse(f"trash:{name}", args=(kind, obj.pk))

    def trash_page(self, client=None) -> str:
        return (client or self.client).get(reverse("trash:list")).content.decode()

    def events_card(self, person=None) -> str:
        return self.client.get(
            reverse("people:events", args=((person or self.anna).pk,))
        ).content.decode()

    def relationships_card(self, person) -> str:
        """Jen sekce Vztahy (postranní seznam osob obsahuje všechna jména)."""

        html = self.client.get(
            reverse("people:relationships", args=(person.pk,))
        ).content.decode()
        return html.split('id="relationships-heading"', 1)[1]

    def archive_list(self, person=None) -> str:
        return self.client.get(
            reverse(
                "people:event-archive-list",
                args=((person or self.anna).pk,),
            )
        ).content.decode()

    # --- události: smazání a obnova -------------------------------------

    def test_event_trash_hides_everywhere_and_lands_in_own_trash(self) -> None:
        event = self.make_event(title="Zkouška-A")
        url = reverse("people:event-trash", args=(self.anna.pk, event.pk))
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.trash_event_http(event, reason="Chybný zápis")
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertIsNotNone(event.deleted_at)
        self.assertEqual(event.deleted_by, self.editor)
        self.assertEqual(event.deletion_reason, "Chybný zápis")
        self.assertIsNone(event.archived_at)
        self.assertNotIn("Zkouška-A", self.events_card())
        self.assertNotIn("Zkouška-A", self.archive_list())
        page = self.trash_page()
        self.assertIn("Zkouška-A", page)
        self.assertIn("Chybný zápis", page)
        detail = self.client.get(
            reverse("people:event-detail", args=(self.anna.pk, event.pk))
        )
        self.assertEqual(detail.status_code, 404)

    def test_event_trash_from_archive_restores_back_to_archive(self) -> None:
        event = self.make_event(title="Zkouška-B")
        archive_event(event=event, archived_by=self.editor)
        response = self.trash_event_http(event)
        self.assertEqual(response.status_code, 302)
        self.assertIn("archiv", response["Location"])
        event.refresh_from_db()
        self.assertIsNotNone(event.deleted_at)
        self.assertIsNotNone(event.archived_at)
        self.assertNotIn("Zkouška-B", self.archive_list())
        self.assertIn("byla v archivu", self.trash_page())
        response = self.client.post(self.trash_url("restore", "udalost", event))
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertIsNone(event.deleted_at)
        self.assertIsNone(event.deleted_by)
        self.assertEqual(event.deletion_reason, "")
        self.assertIsNotNone(event.archived_at)
        self.assertIn("Zkouška-B", self.archive_list())
        self.assertNotIn("Zkouška-B", self.events_card())

    def test_event_restore_returns_active_event_to_card(self) -> None:
        event = self.make_event(title="Zkouška-C")
        self.trash_event_http(event)
        self.client.post(self.trash_url("restore", "udalost", event))
        event.refresh_from_db()
        self.assertIsNone(event.deleted_at)
        self.assertIsNone(event.archived_at)
        self.assertIn("Zkouška-C", self.events_card())
        self.assertNotIn("Zkouška-C", self.trash_page())

    def test_event_restore_blocked_by_active_duplicate(self) -> None:
        first = self.make_event("birth", title="Narození-1")
        self.trash_event_http(first)
        self.make_event("birth", title="Narození-2")
        response = self.client.post(self.trash_url("restore", "udalost", first))
        self.assertEqual(response.status_code, 200)
        self.assertIn("už má aktivní událost stejného typu", response.content.decode())
        first.refresh_from_db()
        self.assertIsNotNone(first.deleted_at)

    def test_every_life_event_kind_trash_and_restore_via_services(self) -> None:
        for kind in LIFE_EVENT_KINDS:
            with self.subTest(code=kind.code):
                person = self.person(f"P{kind.code}", "Test")
                event = self.make_event(kind.code, person=person)
                trashed = trash_event(event=event, deleted_by=self.editor)
                self.assertIsNotNone(trashed.deleted_at)
                with self.assertRaises(ValidationError):
                    trash_event(event=event, deleted_by=self.editor)
                restored = restore_trashed_event(event=event)
                self.assertIsNone(restored.deleted_at)
                with self.assertRaises(ValidationError):
                    restore_trashed_event(event=event)

    # --- osobní koš a oprávnění -----------------------------------------

    def test_trash_is_personal_other_editor_cannot_see_or_touch(self) -> None:
        event = self.make_event(title="Zkouška-D")
        self.trash_event_http(event)
        other = self.client_class()
        other.force_login(self.other)
        self.assertNotIn("Zkouška-D", self.trash_page(other))
        for name in ("restore", "purge"):
            url = self.trash_url(name, "udalost", event)
            self.assertEqual(other.post(url).status_code, 404)
        self.assertEqual(
            other.get(self.trash_url("purge", "udalost", event)).status_code,
            404,
        )
        event.refresh_from_db()
        self.assertIsNotNone(event.deleted_at)

    def test_reader_and_anonymous_do_not_see_trash(self) -> None:
        event = self.make_event(title="Zkouška-E")
        self.trash_event_http(event)
        reader = self.client_class()
        reader.force_login(self.reader)
        anonymous = self.client_class()
        for client in (reader, anonymous):
            self.assertEqual(client.get(reverse("trash:list")).status_code, 404)
            self.assertEqual(
                client.post(self.trash_url("restore", "udalost", event)).status_code,
                404,
            )
            self.assertEqual(
                client.get(reverse("trash:empty")).status_code, 404
            )
        # Čtenář nesmí událost smazat ani přes osobu
        other_event = self.make_event(title="Zkouška-F")
        response = self.trash_event_http(other_event, client=reader)
        self.assertEqual(response.status_code, 403)
        other_event.refresh_from_db()
        self.assertIsNone(other_event.deleted_at)

    def test_unknown_kind_and_missing_item_return_404(self) -> None:
        self.assertEqual(
            self.client.get(reverse("trash:purge", args=("neco", 1))).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("trash:purge", args=("udalost", 999999))).status_code,
            404,
        )

    def test_trash_nav_link_only_for_users_with_write_permissions(self) -> None:
        overview = self.client.get(reverse("common:overview")).content.decode()
        self.assertIn(reverse("trash:list"), overview)
        reader = self.client_class()
        reader.force_login(self.reader)
        overview = reader.get(reverse("common:overview")).content.decode()
        self.assertNotIn(reverse("trash:list"), overview)

    def test_hidden_participant_item_is_not_listed(self) -> None:
        restricted = self.person(
            "Skrytý", "Svědek", access_level=AccessLevel.RESTRICTED
        )
        event = self.make_event(title="Zkouška-G")
        EventParticipant.objects.create(
            event=event,
            person=restricted,
            role=ParticipantRole.objects.get(code="other"),
        )
        trash_event(event=event, deleted_by=self.editor)
        self.assertNotIn("Zkouška-G", self.trash_page())
        self.assertEqual(
            self.client.post(self.trash_url("restore", "udalost", event)).status_code,
            404,
        )
        admin = self.client_class()
        admin.force_login(self.superuser())
        self.assertIn("Zkouška-G", self.trash_page(admin))

    # --- trvalé smazání --------------------------------------------------

    def test_purge_event_removes_it_for_good(self) -> None:
        event = self.make_event(title="Zkouška-H")
        self.trash_event_http(event)
        url = self.trash_url("purge", "udalost", event)
        confirm = self.client.get(url)
        self.assertEqual(confirm.status_code, 200)
        self.assertIn("Tuto akci nelze vrátit", confirm.content.decode())
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Event.objects.filter(pk=event.pk).exists())
        self.assertFalse(
            EventParticipant.objects.filter(event_id=event.pk).exists()
        )
        self.assertNotIn("Zkouška-H", self.trash_page())

    def test_purge_refuses_item_with_protected_links(self) -> None:
        event = self.make_event(title="Zkouška-I")
        self.trash_event_http(event)
        with patch.object(
            Event, "delete", side_effect=ProtectedError("chráněno", set())
        ):
            response = self.client.post(self.trash_url("purge", "udalost", event))
        self.assertEqual(response.status_code, 200)
        self.assertIn("přílohy nebo zdroje", response.content.decode())
        event.refresh_from_db()
        self.assertIsNotNone(event.deleted_at)
        with self.assertRaises(ValidationError):
            purge_event(event=self.make_event(title="Aktivní"))

    # --- vazby -----------------------------------------------------------

    def test_relationship_trash_hides_for_both_people_and_restores(self) -> None:
        relationship = self.rel("partner", self.anna, self.bob)
        self.assertIn("Bob", self.relationships_card(self.anna))
        response = self.trash_rel_http(relationship, reason="Omyl")
        self.assertEqual(response.status_code, 302)
        relationship.refresh_from_db()
        self.assertIsNotNone(relationship.deleted_at)
        self.assertEqual(relationship.deleted_by, self.editor)
        self.assertNotIn("Bob", self.relationships_card(self.anna))
        self.assertNotIn("Anna", self.relationships_card(self.bob))
        page = self.trash_page()
        self.assertIn("Partnerství", page)
        self.assertIn("Omyl", page)
        self.client.post(self.trash_url("restore", "vazba", relationship))
        relationship.refresh_from_db()
        self.assertIsNone(relationship.deleted_at)
        self.assertIn("Bob", self.relationships_card(self.anna))

    def test_relationship_trash_from_archive_restores_back_to_archive(self) -> None:
        relationship = self.rel("partner", self.anna, self.bob)
        archive_relationship(relationship=relationship, archived_by=self.editor)
        response = self.trash_rel_http(relationship)
        self.assertEqual(response.status_code, 302)
        self.assertIn("archiv", response["Location"])
        relationship.refresh_from_db()
        self.assertIsNotNone(relationship.deleted_at)
        self.assertIsNotNone(relationship.archived_at)
        self.client.post(self.trash_url("restore", "vazba", relationship))
        relationship.refresh_from_db()
        self.assertIsNone(relationship.deleted_at)
        self.assertIsNotNone(relationship.archived_at)
        self.assertNotIn("Bob", self.relationships_card(self.anna))

    def test_relationship_restore_blocked_by_duplicate(self) -> None:
        first = self.rel("partner", self.anna, self.bob)
        self.trash_rel_http(first)
        self.rel("partner", self.anna, self.bob)
        response = self.client.post(self.trash_url("restore", "vazba", first))
        self.assertEqual(response.status_code, 200)
        self.assertIn("stejná vazba už existuje", response.content.decode())
        first.refresh_from_db()
        self.assertIsNotNone(first.deleted_at)

    def test_relationship_restore_blocked_by_parent_cycle(self) -> None:
        edge = self.rel("biological_parent", self.anna, self.bob)
        self.trash_rel_http(edge)
        self.rel("biological_parent", self.bob, self.anna)
        response = self.client.post(self.trash_url("restore", "vazba", edge))
        self.assertEqual(response.status_code, 200)
        self.assertIn("cyklus", response.content.decode())
        edge.refresh_from_db()
        self.assertIsNotNone(edge.deleted_at)

    def test_purge_relationship_removes_it_and_refuses_protected(self) -> None:
        relationship = self.rel("partner", self.anna, self.bob)
        self.trash_rel_http(relationship)
        with patch.object(
            Relationship,
            "delete",
            side_effect=ProtectedError("chráněno", set()),
        ):
            response = self.client.post(
                self.trash_url("purge", "vazba", relationship)
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn("přílohy nebo zdroje", response.content.decode())
        self.assertTrue(Relationship.objects.filter(pk=relationship.pk).exists())
        response = self.client.post(self.trash_url("purge", "vazba", relationship))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Relationship.objects.filter(pk=relationship.pk).exists())

    def test_relationship_services_guard_states(self) -> None:
        relationship = self.rel("partner", self.anna, self.bob)
        with self.assertRaises(ValidationError):
            restore_trashed_relationship(relationship=relationship)
        with self.assertRaises(ValidationError):
            purge_relationship(relationship=relationship)
        trash_relationship(relationship=relationship, deleted_by=self.editor)
        with self.assertRaises(ValidationError):
            trash_relationship(relationship=relationship, deleted_by=self.editor)

    # --- admin -----------------------------------------------------------

    def test_superuser_sees_and_manages_everyones_trash(self) -> None:
        event = self.make_event(title="Zkouška-J")
        self.trash_event_http(event)
        admin = self.client_class()
        superuser = self.superuser()
        admin.force_login(superuser)
        page = self.trash_page(admin)
        self.assertIn("Zkouška-J", page)
        self.assertIn(self.editor.get_username(), page)
        response = admin.post(self.trash_url("restore", "udalost", event))
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertIsNone(event.deleted_at)
        self.trash_event_http(event)
        response = admin.post(self.trash_url("purge", "udalost", event))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Event.objects.filter(pk=event.pk).exists())

    @override_settings(DEBUG=True)
    def test_demo_administrator_is_trash_admin_only_in_debug(self) -> None:
        event = self.make_event(title="Zkouška-K")
        self.trash_event_http(event)
        demo = self.user("Správce", DEMO_ADMIN)
        client = self.client_class()
        client.force_login(demo)
        self.assertIn("Zkouška-K", self.trash_page(client))
        with override_settings(DEBUG=False):
            self.assertNotIn("Zkouška-K", self.trash_page(client))
            response = client.post(self.trash_url("restore", "udalost", event))
            self.assertEqual(response.status_code, 404)

    def test_demo_administrator_name_gives_nothing_in_production(self) -> None:
        event = self.make_event(title="Zkouška-L")
        self.trash_event_http(event)
        demo = self.user("Editor", DEMO_ADMIN)
        client = self.client_class()
        client.force_login(demo)
        self.assertNotIn("Zkouška-L", self.trash_page(client))

    # --- vysypání --------------------------------------------------------

    def test_empty_trash_purges_only_own_items(self) -> None:
        mine_event = self.make_event(title="Moje-událost")
        mine_rel = self.rel("partner", self.anna, self.bob)
        self.trash_event_http(mine_event)
        self.trash_rel_http(mine_rel)
        theirs = self.make_event(title="Cizí-událost", person=self.bob)
        trash_event(event=theirs, deleted_by=self.other)
        confirm = self.client.get(reverse("trash:empty"))
        self.assertEqual(confirm.status_code, 200)
        self.assertIn("<strong>2</strong>", confirm.content.decode())
        response = self.client.post(reverse("trash:empty"))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Event.objects.filter(pk=mine_event.pk).exists())
        self.assertFalse(Relationship.objects.filter(pk=mine_rel.pk).exists())
        self.assertTrue(Event.objects.filter(pk=theirs.pk).exists())

    def test_admin_empty_trash_does_not_touch_other_users(self) -> None:
        theirs = self.make_event(title="Cizí-událost")
        self.trash_event_http(theirs)
        admin_user = self.superuser()
        own = self.make_event(title="Admin-událost", person=self.bob)
        trash_event(event=own, deleted_by=admin_user)
        admin = self.client_class()
        admin.force_login(admin_user)
        admin.post(reverse("trash:empty"))
        self.assertFalse(Event.objects.filter(pk=own.pk).exists())
        self.assertTrue(Event.objects.filter(pk=theirs.pk).exists())

    def test_empty_trash_keeps_protected_items(self) -> None:
        event = self.make_event(title="Chráněná-událost")
        self.trash_event_http(event)
        with patch.object(
            Event, "delete", side_effect=ProtectedError("chráněno", set())
        ):
            response = self.client.post(reverse("trash:empty"), follow=True)
        self.assertIn("zůstaly v koši", response.content.decode())
        self.assertTrue(Event.objects.filter(pk=event.pk).exists())
