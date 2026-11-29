from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.models import Event, EventParticipant, EventType, ParticipantRole
from places.models import Place

from .models import Person


class PersonEventDetailWebTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.other_type = EventType.objects.get(code="other")
        cls.birth_type = EventType.objects.get(code="birth")
        cls.death_type = EventType.objects.get(code="death")
        cls.other_role = ParticipantRole.objects.get(code="other")
        cls.born_role = ParticipantRole.objects.get(code="born_person")
        cls.deceased_role = ParticipantRole.objects.get(code="deceased_person")
        cls.witness_role = ParticipantRole.objects.get(code="witness")

    def setUp(self) -> None:
        self.person = self.person_of("Anna", "Nováková")
        self.place = Place.objects.create(
            name="Praha", normalized_name="praha"
        )
        self.event = self.event_of(
            title="Rodinné setkání",
            description="Bezpečný popis události.",
            place=self.place,
            location_detail="Staré Město",
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.APPROXIMATE,
            start_year=1920,
        )
        self.visible_other = self.person_of("Viditelný", "Svědek")
        self.add_participant(
            self.event, self.visible_other, self.witness_role, "Tajná poznámka"
        )

    @staticmethod
    def person_of(first, last="Testovací", *, access=AccessLevel.PUBLIC):
        return Person.objects.create(
            first_name=first, last_name=last, access_level=access
        )

    def event_of(self, *, person=None, event_type=None, role=None, **values):
        event = Event.objects.create(
            event_type=event_type or self.other_type, **values
        )
        self.add_participant(
            event, person or self.person, role or self.other_role
        )
        return event

    @staticmethod
    def add_participant(event, person, role, note=""):
        return EventParticipant.objects.create(
            event=event, person=person, role=role, note=note
        )

    def url(self, event=None, person=None):
        return reverse(
            "people:event-detail",
            args=((person or self.person).pk, (event or self.event).pk),
        )

    def group_user(self, name, username):
        actor = get_user_model().objects.create_user(username=username)
        actor.groups.add(Group.objects.get(name=name))
        return actor

    def test_anonymous_follows_other_cards_for_public_event(self) -> None:
        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rodinné setkání")

    def test_reader_sees_event_content_and_visible_participants(self) -> None:
        self.client.force_login(self.group_user("Čtenář", "reader"))

        response = self.client.get(self.url())

        self.assertContains(response, "Rodinné setkání")
        self.assertContains(response, self.other_type.name)
        self.assertContains(response, "přibližně 1920")
        self.assertContains(response, "Praha")
        self.assertContains(response, "Staré Město")
        self.assertContains(response, "Bezpečný popis události.")
        self.assertContains(response, "Viditelný Svědek")
        self.assertContains(response, self.witness_role.name)
        self.assertContains(
            response, reverse("people:detail", args=(self.visible_other.pk,))
        )
        self.assertNotContains(response, "/udalosti/narozeni/")

    def test_unavailable_events_share_identical_404(self) -> None:
        hidden = self.event_of(
            title="Skrytá", access_level=AccessLevel.ADMIN_ONLY
        )
        archived = self.event_of(
            title="Archivovaná", archived_at=timezone.now()
        )
        deleted = self.event_of(title="Smazaná", deleted_at=timezone.now())
        stranger = self.person_of("Cizí")
        foreign = self.event_of(title="Cizí událost", person=stranger)

        responses = [
            self.client.get(self.url(hidden)),
            self.client.get(self.url(archived)),
            self.client.get(self.url(deleted)),
            self.client.get(
                reverse("people:event-detail", args=(self.person.pk, 99999))
            ),
            self.client.get(self.url(foreign)),
        ]

        for response in responses:
            self.assertEqual(response.status_code, 404)
        self.assertEqual(len({response.content for response in responses}), 1)

    def test_hidden_participant_leaves_no_trace(self) -> None:
        hidden = self.person_of(
            "Skrytý", "Účastník", access=AccessLevel.ADMIN_ONLY
        )
        self.add_participant(self.event, hidden, self.born_role)
        archived = self.person_of("Archivní", "Osoba")
        archived.archived_at = timezone.now()
        archived.save()
        self.add_participant(self.event, archived, self.deceased_role)

        response = self.client.get(self.url())

        self.assertNotContains(response, "Skrytý")
        self.assertNotContains(response, "Archivní")
        self.assertNotContains(response, self.born_role.name)
        self.assertNotContains(response, self.deceased_role.name)
        self.assertContains(response, "Viditelný Svědek")
        self.assertEqual(response.content.count(b'class="related-card"'), 2)

    def test_hidden_place_name_is_not_rendered(self) -> None:
        secret = Place.objects.create(
            name="Tajné místo",
            normalized_name="tajne misto",
            access_level=AccessLevel.ADMIN_ONLY,
        )
        event = self.event_of(title="S místem", place=secret)

        response = self.client.get(self.url(event))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Tajné místo")

    def test_participant_note_is_not_rendered(self) -> None:
        response = self.client.get(self.url())

        self.assertNotContains(response, "Tajná poznámka")

    def test_full_page_vs_htmx_active_tab_and_links(self) -> None:
        list_response = self.client.get(
            reverse("people:events", args=(self.person.pk,))
        )
        full = self.client.get(self.url())
        htmx = self.client.get(self.url(), headers={"HX-Request": "true"})

        self.assertContains(list_response, self.url())
        self.assertTemplateUsed(full, "people/person_shell.html")
        self.assertContains(full, "Seznam osob")
        self.assertTemplateUsed(
            htmx, "people/partials/person_event_detail.html"
        )
        self.assertNotContains(htmx, "Seznam osob")
        self.assertContains(htmx, 'class="person-tab is-active"')
        self.assertContains(htmx, 'aria-current="page"')
        self.assertContains(
            htmx, reverse("people:events", args=(self.person.pk,))
        )

    def test_editor_sees_edit_link_only_for_birth_and_death(self) -> None:
        birth = self.event_of(
            title="Narození",
            event_type=self.birth_type,
            role=self.born_role,
        )
        death = self.event_of(
            title="Úmrtí",
            event_type=self.death_type,
            role=self.deceased_role,
        )
        self.client.force_login(self.group_user("Editor", "editor"))

        birth_response = self.client.get(self.url(birth))
        death_response = self.client.get(self.url(death))
        other_response = self.client.get(self.url())

        self.assertContains(
            birth_response,
            reverse("people:birth-edit", args=(self.person.pk, birth.pk)),
        )
        self.assertContains(
            death_response,
            reverse("people:death-edit", args=(self.person.pk, death.pk)),
        )
        self.assertNotContains(other_response, "/udalosti/narozeni/")
        self.assertNotContains(other_response, "/udalosti/umrti/")
