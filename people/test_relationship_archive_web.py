from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from pypdf import PdfReader

from common.choices import AccessLevel, DatePrecision, DateQualifier
from materials.selectors import get_relationship_source_links

from .archive_selectors import (
    get_archived_person_relationship,
    get_archived_person_relationships,
)
from .models import Person, Relationship, RelationshipType
from .pdf_exports import build_person_pdf, get_person_pdf_export
from .selectors import get_biological_siblings, get_sibling_overview
from .services import archive_relationship, restore_archived_relationship
from .use_cases import (
    RelationshipDetailsInput,
    archive_person_relationship,
    create_person_relationship,
    restore_person_relationship,
)


class RelationshipArchiveWebTests(TestCase):
    def setUp(self) -> None:
        self.parent = self.person("Rodič", "Novák")
        self.child = self.person("Dítě", "Novák")
        self.sibling = self.person("Sourozenec", "Novák")
        self.partner = self.person("Partner", "Svoboda")
        self.editor = self.user("Editor", "rel-editor")
        self.client.force_login(self.editor)

    @staticmethod
    def person(first, last="Test", **values) -> Person:
        values.setdefault("access_level", AccessLevel.PUBLIC)
        return Person.objects.create(
            first_name=first, last_name=last, **values
        )

    @staticmethod
    def user(group, username):
        actor = get_user_model().objects.create_user(username=username)
        if group:
            actor.groups.add(Group.objects.get(name=group))
        return actor

    @staticmethod
    def rel(code, a, b, **values) -> Relationship:
        return Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code=code),
            person_a=a,
            person_b=b,
            date_precision=DatePrecision.UNKNOWN,
            date_qualifier=DateQualifier.NONE,
            access_level=AccessLevel.PUBLIC,
            **values,
        )

    def archive_url(self, relationship, person):
        return reverse(
            "people:relationship-archive", args=(person.pk, relationship.pk)
        )

    def restore_url(self, relationship, person):
        return reverse(
            "people:relationship-restore", args=(person.pk, relationship.pk)
        )

    def list_url(self, person):
        return reverse("people:relationship-archive-list", args=(person.pk,))

    def card(self, person, client=None):
        return (client or self.client).get(
            reverse("people:relationships", args=(person.pk,))
        )

    # --- archive / restore for parent, child, partner -------------------

    def test_archive_and_restore_parent_child_and_partner(self) -> None:
        cases = (
            ("parent", self.rel("biological_parent", self.parent, self.child),
             self.child, self.parent),
            ("child", self.rel("biological_parent", self.parent, self.sibling),
             self.parent, self.sibling),
            ("partner", self.rel("partner", self.parent, self.partner),
             self.partner, self.parent),
        )
        for name, relationship, viewer, other in cases:
            with self.subTest(case=name):
                # service
                archived = archive_relationship(
                    relationship=relationship,
                    archived_by=self.editor,
                    reason=" r ",
                )
                self.assertEqual(archived.archive_reason, "r")
                self.assertEqual(archived.archived_by, self.editor)
                with self.assertRaises(ValidationError):
                    archive_relationship(
                        relationship=relationship, archived_by=self.editor
                    )
                restored = restore_archived_relationship(
                    relationship=relationship
                )
                self.assertIsNone(restored.archived_at)
                self.assertEqual(restored.archive_reason, "")
                with self.assertRaises(ValidationError):
                    restore_archived_relationship(relationship=relationship)
                # use-case
                archive_person_relationship(
                    person=viewer, relationship=relationship,
                    actor=self.editor, reason="x",
                )
                restore_person_relationship(
                    person=viewer, relationship=relationship,
                    actor=self.editor,
                )
                # HTTP archive from viewer card, hidden for both
                self.assertContains(
                    self.card(viewer), self.archive_url(relationship, viewer)
                )
                response = self.client.post(
                    self.archive_url(relationship, viewer),
                    {"reason": "Změna pohledu"},
                )
                self.assertEqual(response.status_code, 302)
                for person in (viewer, other):
                    self.assertNotContains(
                        self.card(person),
                        self.archive_url(relationship, person),
                    )
                    archive = self.client.get(self.list_url(person))
                    self.assertContains(archive, "Důvod archivace: Změna")
                    self.assertContains(
                        archive, self.restore_url(relationship, person)
                    )
                # restore from the OTHER person
                response = self.client.post(
                    self.restore_url(relationship, other)
                )
                self.assertEqual(response.status_code, 302)
                relationship.refresh_from_db()
                self.assertIsNone(relationship.archived_at)
                self.assertContains(
                    self.card(viewer), self.archive_url(relationship, viewer)
                )

    def test_htmx_responses(self) -> None:
        relationship = self.rel("partner", self.parent, self.partner)
        response = self.client.post(
            self.archive_url(relationship, self.parent),
            {"reason": ""},
            HTTP_HX_REQUEST="true",
        )
        self.assertContains(response, "Vztah byl archivován.")
        self.assertEqual(
            response.headers["HX-Push-Url"],
            reverse("people:relationships", args=(self.parent.pk,)),
        )
        response = self.client.post(
            self.restore_url(relationship, self.parent),
            HTTP_HX_REQUEST="true",
        )
        self.assertContains(response, "Vztah byl obnoven.")
        self.assertEqual(
            response.headers["HX-Push-Url"], self.list_url(self.parent)
        )

    # --- derived siblings ------------------------------------------------

    def test_parent_archive_removes_and_restore_returns_siblings(self) -> None:
        a_edge = self.rel("biological_parent", self.parent, self.child)
        self.rel("biological_parent", self.parent, self.sibling)
        sibling_name = "Sourozenec Novák"
        child_name = "Dítě Novák"

        def state():
            return (
                set(get_biological_siblings(person=self.child)),
                {i.person.pk for i in get_sibling_overview(person=self.child)},
                {i.person.pk for i in get_sibling_overview(person=self.sibling)},
                self.card(self.child).content.decode(),
                self.card(self.sibling).content.decode(),
                self.pdf_text(self.child),
                self.pdf_text(self.sibling),
            )

        before = state()
        self.assertIn(self.sibling, before[0])
        self.assertIn(sibling_name.split()[0], before[3])
        self.assertIn(sibling_name, before[5])
        archive_person_relationship(
            person=self.child, relationship=a_edge, actor=self.editor
        )
        after = state()
        self.assertEqual(after[0], set())
        self.assertNotIn(self.sibling.pk, after[1])
        self.assertNotIn(self.child.pk, after[2])
        self.assertNotIn("Sourozenec</strong>", after[3])
        self.assertNotIn("Dítě</strong>", after[4])
        self.assertNotIn(sibling_name, after[5])
        self.assertNotIn(child_name, after[6])
        restore_person_relationship(
            person=self.child, relationship=a_edge, actor=self.editor
        )
        again = state()
        self.assertIn(self.sibling, again[0])
        self.assertIn(self.sibling.pk, again[1])
        self.assertIn(sibling_name, again[5])

    def pdf_text(self, person) -> str:
        export = get_person_pdf_export(person_id=person.pk, actor=self.editor)
        return "".join(
            page.extract_text()
            for page in PdfReader(BytesIO(build_person_pdf(export))).pages
        )

    # --- duplicates ------------------------------------------------------

    def test_creating_archived_duplicate_gives_archive_error(self) -> None:
        relationship = self.rel("partner", self.parent, self.partner)
        archive_relationship(relationship=relationship, archived_by=self.editor)
        with self.assertRaises(ValidationError) as caught:
            create_person_relationship(
                person=self.parent,
                kind="partner",
                counterpart=self.partner,
                data=self.details(),
                actor=self.editor,
            )
        self.assertIn(
            "Taková vazba existuje v archivu; obnovte ji.",
            str(caught.exception),
        )
        response = self.client.post(
            reverse(
                "people:relationship-create-partner", args=(self.parent.pk,)
            ),
            {
                "counterpart": self.partner.pk,
                "date_precision": DatePrecision.UNKNOWN,
                "date_qualifier": DateQualifier.NONE,
                "access_level": AccessLevel.PUBLIC,
                "verification_status": "unconfirmed",
                "note": "",
            },
        )
        self.assertContains(response, "Taková vazba existuje v archivu")
        self.assertEqual(Relationship.objects.count(), 1)
        restore_archived_relationship(relationship=relationship)
        self.assertEqual(Relationship.objects.count(), 1)

    @staticmethod
    def details():
        return RelationshipDetailsInput()

    # --- access control ----------------------------------------------------

    def test_reader_anonymous_and_unprivileged_get_nothing(self) -> None:
        active = self.rel("partner", self.parent, self.partner)
        archived = self.rel("biological_parent", self.parent, self.child)
        Relationship.objects.filter(pk=archived.pk).update(
            archived_at=timezone.now()
        )
        reader = self.client_class()
        reader.force_login(self.user("Čtenář", "rel-reader"))
        plain = self.client_class()
        plain.force_login(self.user(None, "rel-plain"))
        for client in (reader, plain, self.client_class()):
            self.assertEqual(
                client.get(self.list_url(self.parent)).status_code, 404
            )
            for method in (client.get, client.post):
                self.assertEqual(
                    method(self.restore_url(archived, self.parent)).status_code,
                    404,
                )
                self.assertEqual(
                    method(self.archive_url(active, self.parent)).status_code,
                    403,
                )
            card = self.card(self.parent, client)
            self.assertNotContains(card, "Archivovat")
            self.assertNotContains(card, "Archiv (")
        active.refresh_from_db()
        archived.refresh_from_db()
        self.assertIsNone(active.archived_at)
        self.assertIsNotNone(archived.archived_at)
        with self.assertRaises(PermissionDenied):
            get_archived_person_relationships(
                person=self.parent,
                actor=get_user_model().objects.get(username="rel-reader"),
            )

    def test_hidden_person_and_hidden_counterpart(self) -> None:
        hidden = self.person("Skrytý", access_level=AccessLevel.ADMIN_ONLY)
        edge = self.rel("partner", self.parent, hidden)
        visible_edge = self.rel("partner", self.parent, self.partner)
        archive_relationship(relationship=edge, archived_by=self.editor)
        archive_relationship(
            relationship=visible_edge, archived_by=self.editor
        )
        archive = self.client.get(self.list_url(self.parent))
        self.assertContains(archive, "Partner Svoboda")
        self.assertNotContains(archive, "Skrytý")
        self.assertContains(self.card(self.parent), "Archiv (1)")
        self.assertEqual(
            self.client.get(self.restore_url(edge, self.parent)).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(self.list_url(hidden)).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.restore_url(edge, hidden)).status_code, 404
        )

    def test_wrong_foreign_and_unavailable_targets_fail_alike(self) -> None:
        active = self.rel("partner", self.parent, self.partner)
        foreign = self.rel("partner", self.child, self.sibling)
        archived = self.rel("biological_parent", self.parent, self.child)
        Relationship.objects.filter(pk=archived.pk).update(
            archived_at=timezone.now()
        )
        deleted = self.rel("adoptive_parent", self.parent, self.sibling)
        Relationship.objects.filter(pk=deleted.pk).update(
            deleted_at=timezone.now()
        )
        unsupported = self.rel("adoptive_parent", self.parent, self.child)
        urls = [
            self.archive_url(foreign, self.parent),
            self.archive_url(archived, self.parent),
            self.archive_url(deleted, self.parent),
            self.archive_url(unsupported, self.parent),
            reverse(
                "people:relationship-archive", args=(self.parent.pk, 99999)
            ),
            self.restore_url(active, self.parent),
            self.restore_url(foreign, self.parent),
            self.restore_url(deleted, self.parent),
            self.restore_url(unsupported, self.parent),
            reverse(
                "people:relationship-restore", args=(self.parent.pk, 99999)
            ),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {}).status_code, 404)

    def test_restore_rejected_when_person_archived_or_deleted(self) -> None:
        for field in ("archived_at", "deleted_at"):
            with self.subTest(field=field):
                other = self.person(f"Osoba {field}")
                edge = self.rel("partner", self.parent, other)
                archive_relationship(
                    relationship=edge, archived_by=self.editor
                )
                Person.objects.filter(pk=other.pk).update(
                    **{field: timezone.now()}
                )
                self.assertEqual(
                    self.client.post(
                        self.restore_url(edge, self.parent)
                    ).status_code,
                    404,
                )
                with self.assertRaises(Relationship.DoesNotExist):
                    get_archived_person_relationship(
                        person=self.parent,
                        actor=self.editor,
                        relationship_id=edge.pk,
                    )
                edge.refresh_from_db()
                self.assertIsNotNone(edge.archived_at)

    # --- UI texts -------------------------------------------------------

    def test_confirmation_texts_and_reason(self) -> None:
        parent_edge = self.rel("biological_parent", self.parent, self.child)
        partner_edge = self.rel("partner", self.parent, self.partner)
        note = "sourozenci odvozovaní"
        self.assertContains(
            self.client.get(self.archive_url(parent_edge, self.child)), note
        )
        self.assertNotContains(
            self.client.get(self.archive_url(partner_edge, self.parent)), note
        )
        self.client.post(
            self.archive_url(parent_edge, self.child),
            {"reason": "Zjištěna chyba v matrice"},
        )
        parent_edge.refresh_from_db()
        self.assertEqual(parent_edge.archive_reason, "Zjištěna chyba v matrice")
        archive = self.client.get(self.list_url(self.child))
        self.assertContains(archive, "Důvod archivace: Zjištěna chyba")
        self.assertContains(archive, "Archivováno")
        self.assertContains(archive, "Rodič")
        self.assertContains(archive, reverse("people:detail", args=(self.parent.pk,)))
        self.assertNotContains(archive, "Upravit vztah")
        self.assertContains(
            self.client.get(self.restore_url(parent_edge, self.child)),
            "znovu odvozovat",
        )

    # --- materials -------------------------------------------------------

    def test_materials_still_read_archived_relationship(self) -> None:
        edge = self.rel("partner", self.parent, self.partner)
        archive_relationship(relationship=edge, archived_by=self.editor)
        self.assertEqual(
            list(get_relationship_source_links(relationship=edge)), []
        )

    def test_explicit_sibling_and_other_types_excluded_when_archived(
        self,
    ) -> None:
        explicit = self.rel("sibling", self.child, self.sibling)
        other = self.rel("adoptive_parent", self.parent, self.child)
        self.assertIn(
            self.sibling.pk,
            {i.person.pk for i in get_sibling_overview(person=self.child)},
        )
        Relationship.objects.filter(pk__in=(explicit.pk, other.pk)).update(
            archived_at=timezone.now()
        )
        self.assertNotIn(
            self.sibling.pk,
            {i.person.pk for i in get_sibling_overview(person=self.child)},
        )
        card = self.card(self.child).content.decode().split(
            'id="relationships-heading"'
        )[1]
        self.assertNotIn("Sourozenec Novák", card)
        self.assertNotIn("Rodič Novák", card)

    # --- Řez 2c: cyklus a archiv --------------------------------------

    def reverse_edge(self):
        return create_person_relationship(
            person=self.child,
            kind="child",
            counterpart=self.parent,
            data=self.details(),
            actor=self.editor,
        )

    def test_archived_edge_allows_reverse_and_restore_checks_cycle(
        self,
    ) -> None:
        edge = self.rel("biological_parent", self.parent, self.child)
        archive_relationship(relationship=edge, archived_by=self.editor)
        reverse = self.reverse_edge()
        self.assertEqual(reverse.person_a_id, self.child.pk)

        with self.assertRaises(ValidationError) as caught:
            restore_archived_relationship(relationship=edge)
        self.assertIn("cyklus", str(caught.exception))
        with self.assertRaises(ValidationError):
            restore_person_relationship(
                person=self.parent, relationship=edge, actor=self.editor
            )
        edge.refresh_from_db()
        self.assertIsNotNone(edge.archived_at)

        # po archivaci opačné hrany jde původní obnovit
        archive_relationship(relationship=reverse, archived_by=self.editor)
        restored = restore_archived_relationship(relationship=edge)
        self.assertIsNone(restored.archived_at)

    def test_restore_without_cycle_works_and_partner_unaffected(self) -> None:
        edge = self.rel("biological_parent", self.parent, self.child)
        partner = self.rel("partner", self.parent, self.partner)
        for relationship in (edge, partner):
            archive_relationship(
                relationship=relationship, archived_by=self.editor
            )
            self.assertIsNone(
                restore_archived_relationship(
                    relationship=relationship
                ).archived_at
            )

    def test_http_restore_with_cycle_shows_error_without_change(self) -> None:
        edge = self.rel("biological_parent", self.parent, self.child)
        archive_relationship(relationship=edge, archived_by=self.editor)
        self.reverse_edge()
        for kwargs in ({}, {"HTTP_HX_REQUEST": "true"}):
            response = self.client.post(
                self.restore_url(edge, self.parent), **kwargs
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Obnova by vytvořila cyklus")
        edge.refresh_from_db()
        self.assertIsNotNone(edge.archived_at)
