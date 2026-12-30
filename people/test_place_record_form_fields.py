"""Formuláře bydlišť a hrobů musí vykreslit všechna svá pole."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Residence,
    ResidenceType,
)

from .models import Person

# confirm_duplicate se ukáže až po upozornění na shodný název.
_NEW_PLACE = ("new_place_name", "new_place_type")
_LINK = ("role", "note", "access_level", "verification_status")
_SITE = (
    "grave_site_type",
    "status",
    "place",
    *_NEW_PLACE,
    "cemetery_name",
    "location_text",
    "section",
    "row",
    "grave_number",
    "inscription",
    "latitude",
    "longitude",
    "note",
    "access_level",
    "verification_status",
)
_RESIDENCE = (
    "residence_type",
    "place",
    *_NEW_PLACE,
    "address_text",
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "end_year",
    "end_month",
    "end_day",
    "original_date_text",
    "date_note",
    "note",
    "access_level",
    "verification_status",
)


class PlaceRecordFormFieldTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.editor = get_user_model().objects.create_user(
            username="editor", password="test-password"
        )
        cls.editor.groups.add(Group.objects.get(name="Editor"))
        cls.person = Person.objects.create(first_name="Anna")
        cls.site = GraveSite.objects.create(
            grave_site_type=GraveSiteType.objects.filter(is_active=True)[0],
            location_text="Hlavní hřbitov",
        )
        cls.link = PersonGraveSite.objects.create(
            person=cls.person,
            grave_site=cls.site,
            role=PersonGraveSiteRole.objects.filter(is_active=True)[0],
        )
        cls.residence = Residence.objects.create(
            person=cls.person,
            residence_type=ResidenceType.objects.filter(is_active=True)[0],
            address_text="Dlouhá 1",
        )

    def setUp(self) -> None:
        self.client.force_login(self.editor)

    def assert_fields(self, url_name: str, args: tuple, names: tuple) -> None:
        url = reverse(f"people:{url_name}", args=args)
        for headers in ({}, {"HX-Request": "true"}):
            with self.subTest(url_name=url_name, headers=headers):
                response = self.client.get(url, headers=headers)
                self.assertEqual(response.status_code, 200)
                for name in names:
                    self.assertContains(response, f'name="{name}"')
                self.assertNotContains(response, 'name="confirm_duplicate"')

    def test_attach_to_grave_form(self) -> None:
        other = Person.objects.create(first_name="Josef")
        self.assert_fields("grave-link-attach", (other.pk, self.site.pk), _LINK)

    def test_grave_link_edit_form(self) -> None:
        self.assert_fields(
            "grave-link-edit", (self.person.pk, self.link.pk), _LINK
        )

    def test_new_grave_form(self) -> None:
        self.assert_fields(
            "grave-link-create",
            (self.person.pk,),
            ("role", "link_note", *_SITE),
        )

    def test_grave_site_edit_form(self) -> None:
        self.assert_fields(
            "grave-link-site-edit", (self.person.pk, self.link.pk), _SITE
        )

    def test_residence_create_form(self) -> None:
        self.assert_fields("residence-create", (self.person.pk,), _RESIDENCE)

    def test_residence_edit_form(self) -> None:
        self.assert_fields(
            "residence-edit", (self.person.pk, self.residence.pk), _RESIDENCE
        )
