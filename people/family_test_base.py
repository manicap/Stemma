"""Společné továrny testů rodinných událostí a vztahů."""

import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    Gender,
    VerificationStatus,
)
from events.models import Event, EventParticipant, EventType, ParticipantRole

from .models import Person, Relationship, RelationshipType
from .pdf_exports import get_person_pdf_export

HX = {"HTTP_HX_REQUEST": "true"}


class FamilyTestCase(TestCase):
    def setUp(self) -> None:
        self.anna = self.person("Anna", "Nováková", gender=Gender.FEMALE)
        self.jan = self.person("Jan", "Novák", gender=Gender.MALE)
        self.petr = self.person("Petr", "Svědek", gender=Gender.MALE)
        self.hidden = self.person(
            "Skrytec", "Tajný", access_level=AccessLevel.ADMIN_ONLY
        )
        self.editor = self.user("Editor", "family-editor")
        self.client.force_login(self.editor)

    @staticmethod
    def person(first: str, last: str = "", **values: object) -> Person:
        return Person.objects.create(
            first_name=first,
            last_name=last,
            **{"access_level": AccessLevel.PUBLIC} | values,
        )

    @staticmethod
    def user(group: str | None, username: str, **values: object):
        actor = get_user_model().objects.create_user(
            username=username, **values
        )
        if group:
            actor.groups.add(Group.objects.get(name=group))
        return actor

    def client_for(self, actor=None):
        client = self.client_class()
        if actor is not None:
            client.force_login(actor)
        return client

    def event(
        self,
        code: str,
        *participants: tuple[Person, str],
        year: int | None = None,
        **values: object,
    ) -> Event:
        dates = (
            {"date_precision": DatePrecision.YEAR, "start_year": year}
            if year
            else {}
        )
        event = Event(
            event_type=EventType.objects.get(code=code),
            **{"access_level": AccessLevel.PUBLIC, "created_by": self.editor}
            | dates
            | values,
        )
        event.full_clean()
        event.save()
        for person, role in participants:
            EventParticipant.objects.create(
                event=event,
                person=person,
                role=ParticipantRole.objects.get(code=role),
            )
        return event

    def marriage(self, first=None, second=None, **values: object) -> Event:
        return self.event(
            "marriage",
            (first or self.anna, "spouse"),
            (second or self.jan, "spouse"),
            **values,
        )

    def divorce(self, first=None, second=None, **values: object) -> Event:
        return self.event(
            "divorce",
            (first or self.anna, "spouse"),
            (second or self.jan, "spouse"),
            **values,
        )

    def relationship(
        self, code: str, person_a: Person, person_b: Person, **values: object
    ) -> Relationship:
        return Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code=code),
            person_a=person_a,
            person_b=person_b,
            **{"access_level": AccessLevel.PUBLIC, "created_by": self.editor}
            | values,
        )

    @staticmethod
    def event_data(**overrides: object) -> dict[str, object]:
        return {
            "date_precision": DatePrecision.UNKNOWN,
            "date_qualifier": DateQualifier.NONE,
            "start_year": "",
            "start_month": "",
            "start_day": "",
            "original_date_text": "",
            "date_note": "",
            "place": "",
            "location_detail": "",
            "title": "",
            "description": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | overrides

    @staticmethod
    def url(name: str, *args: object) -> str:
        return reverse(
            f"people:{name}", args=[getattr(arg, "pk", arg) for arg in args]
        )

    def card(self, name: str, person: Person, client=None) -> str:
        response = (client or self.client).get(self.url(name, person))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    @staticmethod
    def pdf(person: Person, actor):
        return get_person_pdf_export(person_id=person.pk, actor=actor)

    @staticmethod
    def stable(response) -> str:
        """Obsah bez CSRF tokenu, který se v každé odpovědi liší."""

        return re.sub(
            r'name="csrfmiddlewaretoken" value="[^"]+"',
            "",
            response.content.decode(),
        )

    def assert_fields(self, url: str, *names: str) -> None:
        """GET formuláře obsahuje všechna pole, celostránkově i přes HTMX."""

        for headers in ({}, HX):
            response = self.client.get(url, **headers)
            self.assertEqual(response.status_code, 200)
            for name in names:
                self.assertContains(response, f'name="{name}"', msg_prefix=url)
