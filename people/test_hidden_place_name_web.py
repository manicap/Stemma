"""Karta osoby a PDF neprozradí název místa, které actor nevidí."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel
from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Place,
    Residence,
    ResidenceType,
)

from .models import Person
from .pdf_exports import get_person_pdf_export

_PLACES = {
    "public": "Místoveřejné",
    "authenticated": "Místopřihlášené",
    "restricted": "Místoomezené",
    "admin_only": "Místosprávcovské",
    "deleted": "Místosmazané",
}
# Kdo které místo smí vidět; smazané místo nevidí nikdo.
_VISIBLE = {
    None: {"public"},
    "Čtenář": {"public", "authenticated"},
    "Editor": {"public", "authenticated"},
    "Správce": {"public", "authenticated", "restricted", "admin_only"},
}


class HiddenPlaceNameTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.person = Person.objects.create(
            first_name="Anna", access_level=AccessLevel.PUBLIC
        )
        residence_type = ResidenceType.objects.filter(is_active=True)[0]
        site_type = GraveSiteType.objects.filter(is_active=True)[0]
        role = PersonGraveSiteRole.objects.filter(is_active=True)[0]
        for key, name in _PLACES.items():
            deleted = key == "deleted"
            place = Place.objects.create(
                name=name,
                normalized_name=name.casefold(),
                access_level=AccessLevel.PUBLIC if deleted else key,
                deleted_at=timezone.now() if deleted else None,
            )
            Residence.objects.create(
                person=cls.person,
                residence_type=residence_type,
                place=place,
                address_text=f"Adresa {key}",
                access_level=AccessLevel.PUBLIC,
            )
            site = GraveSite.objects.create(
                grave_site_type=site_type,
                place=place,
                cemetery_name=f"Hřbitov {key}",
                access_level=AccessLevel.PUBLIC,
            )
            PersonGraveSite.objects.create(
                person=cls.person,
                grave_site=site,
                role=role,
                access_level=AccessLevel.PUBLIC,
            )

    def actor(self, group: str | None):
        self.client.logout()
        if group is None:
            return None
        actor = get_user_model().objects.create_user(
            username=f"user-{group}", password="test-password"
        )
        actor.groups.add(Group.objects.get(name=group))
        self.client.force_login(actor)
        return actor

    def assert_names(self, text: str, group: str | None) -> None:
        for key, name in _PLACES.items():
            with self.subTest(group=group, place=key):
                if key in _VISIBLE[group]:
                    self.assertIn(name, text)
                else:
                    self.assertNotIn(name, text)

    def test_cards(self) -> None:
        for group in _VISIBLE:
            self.actor(group)
            for url_name, kept in (
                ("people:residences", "Adresa"),
                ("people:grave-sites", "Hřbitov"),
            ):
                url = reverse(url_name, args=(self.person.pk,))
                for headers in ({}, {"HX-Request": "true"}):
                    response = self.client.get(url, headers=headers)
                    self.assertEqual(response.status_code, 200)
                    text = response.content.decode()
                    self.assert_names(text, group)
                    # Samotný záznam zůstává, chybí jen název místa.
                    for key in _PLACES:
                        self.assertIn(f"{kept} {key}", text)

    def test_pdf(self) -> None:
        for group in _VISIBLE:
            actor = self.actor(group)
            url = reverse("people:pdf-export", args=(self.person.pk,))
            self.assertEqual(self.client.get(url).status_code, 200)
            export = get_person_pdf_export(
                person_id=self.person.pk,
                actor=actor or AnonymousUser(),
            )
            self.assert_names(repr(export.residences), group)
            self.assert_names(repr(export.grave_sites), group)
