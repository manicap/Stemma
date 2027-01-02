"""Rychlé přidání rodiny: nová osoba rovnou s vazbou a událostmi."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from common.choices import AccessLevel, Gender
from events.models import Event, EventParticipant
from places.models import Place, PlaceType

from .family_use_cases import NewRelativeInput, create_relative
from .models import (
    NameType,
    Person,
    PersonCategory,
    PersonName,
    Relationship,
    RelationshipType,
)
from .services import PersonInput

HTMX = {"HX-Request": "true", "HX-Target": "person-detail"}
KINDS = ("mother", "father", "child", "spouse", "sibling")


class FamilyAddTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        user_model = get_user_model()
        cls.editor = user_model.objects.create_user("editor")
        cls.editor.groups.add(Group.objects.get(name="Editor"))
        cls.reader = user_model.objects.create_user("reader")
        cls.reader.groups.add(Group.objects.get(name="Čtenář"))
        cls.jan = Person.objects.create(
            first_name="Jan", last_name="Novák", gender=Gender.MALE
        )
        cls.eva = Person.objects.create(
            first_name="Eva", last_name="Nováková", gender=Gender.FEMALE
        )
        cls.place = Place.objects.create(
            name="Litomyšl",
            normalized_name="litomysl",
            place_type=PlaceType.objects.first()
        )
        cls.parent_type = RelationshipType.objects.get(
            code="biological_parent"
        )

    def setUp(self) -> None:
        self.client.force_login(self.editor)

    def url(self, kind: str, person=None) -> str:
        return reverse(
            f"people:family-{kind}", args=((person or self.jan).pk,)
        )

    def data(self, **changes) -> dict[str, object]:
        return {
            "first_name": "Karel",
            "last_name": "Dvořák",
            "gender": "unknown",
            "access_level": "public",
        } | changes

    def post(self, kind: str, *, person=None, headers=HTMX, **changes):
        return self.client.post(
            self.url(kind, person), self.data(**changes), headers=headers
        )

    def form(self, kind: str, person=None):
        return self.client.get(
            self.url(kind, person), headers=HTMX
        ).context["relative_form"]

    def parent(self, parent, child, **extra) -> Relationship:
        return Relationship.objects.create(
            relationship_type=self.parent_type,
            person_a=parent,
            person_b=child,
            **extra,
        )

    def partners(self, first, second, **extra) -> Relationship:
        return Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code="partner"),
            person_a=first,
            person_b=second,
            **extra,
        )

    def user_with(self, *codenames: str):
        user = get_user_model().objects.create_user("-".join(codenames)[:150])
        user.user_permissions.add(
            *Permission.objects.filter(codename__in=codenames)
        )
        return user

    def assert_nothing_saved(self, people: int = 2) -> None:
        self.assertEqual(Person.objects.count(), people)
        self.assertFalse(Relationship.objects.exists())
        self.assertFalse(Event.objects.exists())
        self.assertFalse(PersonName.objects.exists())
        self.assertEqual(Place.objects.count(), 1)

    # --- formulář -----------------------------------------------------------

    def test_get_renders_every_field_with_and_without_htmx(self) -> None:
        self.partners(self.jan, self.eva)
        self.parent(self.eva, self.jan)
        for kind in KINDS:
            for headers in ({}, HTMX):
                response = self.client.get(self.url(kind), headers=headers)
                self.assertContains(response, 'role="dialog"', count=1)
                form = response.context["relative_form"]
                for field in form:
                    with self.subTest(kind=kind, field=field.name):
                        check = (
                            self.assertNotContains
                            if field.name in form.hidden_field_names
                            else self.assertContains
                        )
                        check(response, f'name="{field.html_name}"')
                for name in (
                    "first_name",
                    "last_name",
                    "birth_surname",
                    "gender",
                    "birth_date",
                    "place",
                    "new_place_name",
                    "death_date",
                    "category",
                    "notes",
                    "access_level",
                ):
                    self.assertIn(name, form.fields)
                self.assertContains(response, "Nová osoba")
                self.assertContains(response, "Vybrat existující")

    def test_only_kind_specific_fields_are_offered(self) -> None:
        self.partners(self.jan, self.eva)
        self.parent(self.eva, self.jan)
        special = {
            "child": "other_parent",
            "spouse": "marriage_date",
            "sibling": "shared_parents",
        }
        for kind in KINDS:
            fields = self.form(kind).fields
            for owner, name in special.items():
                with self.subTest(kind=kind, name=name):
                    self.assertEqual(name in fields, owner == kind)

    def test_gender_and_surname_are_prefilled_only_as_agreed(self) -> None:
        mother = self.form("mother")
        self.assertEqual(mother["gender"].value(), Gender.FEMALE)
        self.assertFalse(mother["last_name"].value())
        father = self.form("father")
        self.assertEqual(father["gender"].value(), Gender.MALE)
        self.assertEqual(father["last_name"].value(), "Novák")
        # Otec ženy nemá odvozené příjmení.
        self.assertFalse(self.form("father", self.eva)["last_name"].value())
        for kind in ("child", "spouse", "sibling"):
            self.assertFalse(self.form(kind)["last_name"].value())
        # Synovi muže příjmení nabídne prohlížeč po zvolení pohlaví.
        response = self.client.get(self.url("child"), headers=HTMX)
        self.assertContains(response, 'data-son-surname="Novák"')
        response = self.client.get(self.url("child", self.eva), headers=HTMX)
        self.assertNotContains(response, "data-son-surname")

    def test_inactive_birth_name_type_removes_the_field(self) -> None:
        NameType.objects.filter(code="birth_name").update(is_active=False)
        self.assertNotIn("birth_surname", self.form("mother").fields)

    # --- uložení ------------------------------------------------------------

    def test_mother_with_all_details_is_saved_at_once(self) -> None:
        category = PersonCategory.objects.create(code="rod", name="Rod")
        response = self.post(
            "mother",
            first_name="Marie",
            last_name="Nováková",
            birth_surname="Malá",
            gender="female",
            birth_date="12. 3. 1872",
            new_place_name="Vysoké Mýto",
            new_place_type=PlaceType.objects.first().pk,
            death_date="1940",
            category=category.pk,
            notes="Poznámka",
            access_level="authenticated",
        )
        self.assertContains(response, "Uloženo: Marie Nováková.")
        self.assertContains(response, 'class="person-card"')
        self.assertContains(response, 'id="person-browser-results"')
        self.assertNotIn("HX-Retarget", response)
        self.assertEqual(
            response["HX-Push-Url"],
            reverse("people:relationships", args=(self.jan.pk,)),
        )
        mother = Person.objects.get(first_name="Marie")
        self.assertEqual(mother.created_by, self.editor)
        self.assertEqual(mother.category, category)
        link = Relationship.objects.get()
        self.assertEqual((link.person_a, link.person_b), (mother, self.jan))
        self.assertEqual(link.relationship_type, self.parent_type)
        name = PersonName.objects.get()
        self.assertEqual((name.value, name.name_type.code), ("Malá", "birth_name"))
        birth = Event.objects.get(event_type__code="birth")
        self.assertEqual(
            (birth.start_year, birth.start_month, birth.start_day),
            (1872, 3, 12),
        )
        self.assertEqual(birth.place.name, "Vysoké Mýto")
        death = Event.objects.get(event_type__code="death")
        self.assertEqual(death.start_year, 1940)
        # Nic z uloženého není veřejnější než osoba.
        for record in (link, name, birth, death, birth.place):
            self.assertEqual(record.access_level, "authenticated")

    def test_only_filled_events_are_created(self) -> None:
        self.post("father", gender="male")
        self.assertFalse(Event.objects.exists())
        self.assertFalse(PersonName.objects.exists())
        self.post("mother", first_name="Marie", place=self.place.pk)
        event = Event.objects.get()
        self.assertEqual(event.event_type.code, "birth")
        self.assertEqual(event.place, self.place)
        self.assertIsNone(event.start_year)

    def test_child_gets_both_biological_parents(self) -> None:
        self.partners(self.jan, self.eva)
        # Jediný partner je předvybraný.
        self.assertEqual(
            self.form("child")["other_parent"].value(), self.eva.pk
        )
        self.post("child", other_parent=self.eva.pk)
        child = Person.objects.get(first_name="Karel")
        self.assertEqual(
            set(
                Relationship.objects.filter(
                    person_b=child, relationship_type=self.parent_type
                ).values_list("person_a", flat=True)
            ),
            {self.jan.pk, self.eva.pk},
        )

    def test_second_parent_may_be_left_out_and_is_not_guessed(self) -> None:
        self.partners(self.jan, self.eva)
        other = Person.objects.create(first_name="Olga", last_name="Bílá")
        self.partners(self.jan, other)
        form = self.form("child")
        self.assertFalse(form["other_parent"].value())
        self.assertEqual(form.fields["other_parent"].empty_label, "Neuvádět")
        self.post("child", other_parent="")
        child = Person.objects.get(first_name="Karel")
        self.assertEqual(
            Relationship.objects.filter(person_b=child).get().person_a,
            self.jan,
        )

    def test_hidden_partner_is_not_offered_or_accepted(self) -> None:
        Person.objects.filter(pk=self.eva.pk).update(
            access_level=AccessLevel.ADMIN_ONLY
        )
        plain = self.client.get(self.url("child"), headers=HTMX)
        self.partners(self.jan, self.eva)
        page = self.client.get(self.url("child"), headers=HTMX)
        self.assertNotIn("other_parent", page.context["relative_form"].fields)
        self.assertNotContains(page, "Eva")
        self.assertNotContains(page, "Druhý rodič")
        self.assertEqual(
            set(plain.context["relative_form"].fields),
            set(page.context["relative_form"].fields),
        )
        # Ani služba skrytého partnera nepřijme.
        with self.assertRaises(ValidationError) as caught:
            create_relative(
                person=self.jan,
                kind="child",
                data=NewRelativeInput(
                    person=PersonInput(first_name="Karel", last_name="X"),
                    other_parent=self.eva,
                ),
                actor=self.editor,
            )
        self.assertIn("other_parent", caught.exception.error_dict)
        self.assertEqual(Person.objects.count(), 2)

    def test_spouse_gets_marriage_event_with_optional_date(self) -> None:
        for name, text, year in (("Anna", "", None), ("Jana", "1929", 1929)):
            self.post("spouse", first_name=name, marriage_date=text)
            spouse = Person.objects.get(first_name=name)
            marriage = Event.objects.get(participants__person=spouse)
            self.assertEqual(marriage.event_type.code, "marriage")
            self.assertEqual(marriage.start_year, year)
            self.assertEqual(
                set(
                    EventParticipant.objects.filter(
                        event=marriage
                    ).values_list("person", flat=True)
                ),
                {self.jan.pk, spouse.pk},
            )
        self.assertFalse(Relationship.objects.exists())

    def test_sibling_shares_chosen_parents(self) -> None:
        father = Person.objects.create(first_name="Otec", last_name="Novák")
        self.parent(father, self.jan)
        self.parent(self.eva, self.jan)
        # Dítě stejné osoby se jako společný rodič nenabízí.
        child = Person.objects.create(first_name="Dítě", last_name="Novák")
        self.parent(self.jan, child)
        form = self.form("sibling")
        self.assertEqual(
            set(form["shared_parents"].value()), {father.pk, self.eva.pk}
        )
        refused = self.post("sibling")
        self.assertContains(refused, "Vyberte alespoň jednoho společného rodiče")
        self.post("sibling", shared_parents=[father.pk])
        sibling = Person.objects.get(first_name="Karel")
        self.assertEqual(
            Relationship.objects.filter(person_b=sibling).get().person_a,
            father,
        )

    def test_sibling_without_visible_parents_gets_sibling_link(self) -> None:
        self.parent(
            Person.objects.create(
                first_name="Tajný", access_level=AccessLevel.ADMIN_ONLY
            ),
            self.jan,
        )
        page = self.client.get(self.url("sibling"), headers=HTMX)
        self.assertNotIn("shared_parents", page.context["relative_form"].fields)
        self.assertNotContains(page, "Tajný")
        self.post("sibling")
        sibling = Person.objects.get(first_name="Karel")
        link = Relationship.objects.get(relationship_type__code="sibling")
        self.assertEqual(
            {link.person_a_id, link.person_b_id}, {self.jan.pk, sibling.pk}
        )

    # --- vše, nebo nic ------------------------------------------------------

    def test_failure_of_any_part_saves_nothing(self) -> None:
        full = {
            "birth_surname": "Malá",
            "birth_date": "1900",
            "new_place_name": "Nová Ves",
            "new_place_type": PlaceType.objects.first().pk,
            "death_date": "1950",
        }
        for target in (
            "create_alternative_name",
            "resolve_record_place",
            "create_person_life_event",
            "create_person_relationship",
        ):
            with self.subTest(target=target), patch(
                f"people.family_use_cases.{target}",
                side_effect=ValidationError("Chyba části."),
            ):
                response = self.post("mother", **full)
                self.assertContains(response, "Chyba části.")
                self.assertEqual(response["HX-Retarget"], "#person-panel")
                self.assert_nothing_saved()
        with patch(
            "people.family_use_cases.create_person_marriage",
            side_effect=ValidationError("Chyba sňatku."),
        ):
            self.post("spouse", **full)
        self.assert_nothing_saved()

    def test_errors_belong_to_their_fields_and_values_stay(self) -> None:
        cases = {
            "birth_date": {"birth_date": "nesmysl"},
            "death_date": {"death_date": "31. 2. 1900"},
            "new_place_type": {"new_place_name": "Ves"},
            "confirm_duplicate": {
                "new_place_name": "litomysl",
                "new_place_type": PlaceType.objects.first().pk,
            },
            "first_name": {"first_name": "", "last_name": ""},
        }
        for field, changes in cases.items():
            with self.subTest(field=field):
                response = self.post("mother", notes="Ponechat", **changes)
                self.assertIn(field, response.context["relative_form"].errors)
                self.assertContains(response, "Ponechat")
                self.assertContains(response, 'data-dirty="true"')
        self.assert_nothing_saved()

    def test_service_date_error_is_shown_at_date_field(self) -> None:
        with patch(
            "people.family_use_cases.create_person_life_event",
            side_effect=ValidationError({"start_year": "Rok je mimo rozsah."}),
        ):
            response = self.post("mother", death_date="1950")
        self.assertEqual(
            response.context["relative_form"].errors["death_date"],
            ["Rok je mimo rozsah."],
        )

    # --- možná shoda --------------------------------------------------------

    def test_visible_namesake_is_offered_and_needs_confirmation(self) -> None:
        match = Person.objects.create(first_name="Karel", last_name="Dvořák")
        response = self.post("father", first_name="karel", last_name="Dvorak")
        self.assertContains(response, "Možná shoda")
        self.assertContains(response, "Přesto vytvořit")
        self.assertContains(response, 'name="confirm_match"')
        url = (
            reverse("people:relationship-create-parent", args=(self.jan.pk,))
            + f"?rodina=father&amp;vybrat={match.pk}"
        )
        self.assertContains(response, f'href="{url}"')
        self.assert_nothing_saved(people=3)
        # Odkaz otevře dosavadní formulář s vybranou osobou.
        page = self.client.get(url.replace("&amp;", "&"), headers=HTMX)
        self.assertContains(page, f'<option value="{match.pk}" selected>')
        self.assertContains(page, self.url("father"))

        self.post("father", confirm_match="on")
        self.assertEqual(Person.objects.filter(first_name="Karel").count(), 2)

    def test_hidden_namesake_is_never_hinted(self) -> None:
        for changes in (
            {"access_level": AccessLevel.ADMIN_ONLY},
            {"archived_at": self.jan.created_at},
            {"deleted_at": self.jan.created_at},
        ):
            with self.subTest(changes=changes):
                hidden = Person.objects.create(
                    first_name="Karel", last_name="Dvořák", **changes
                )
                response = self.post("father")
                self.assertContains(response, "Uloženo: Karel Dvořák.")
                self.assertNotContains(response, "Možná shoda")
                Relationship.objects.all().delete()
                Person.objects.filter(first_name="Karel").delete()
                self.assertFalse(Person.objects.filter(pk=hidden.pk).exists())

    def test_father_may_share_the_name_of_his_son(self) -> None:
        response = self.post("father", first_name="Jan", last_name="Novák")
        self.assertContains(response, "Uloženo: Jan Novák.")

    def test_repeated_submission_does_not_create_twice(self) -> None:
        # Sourozenec první: bez rodičů nepotřebuje volbu společných.
        for kind in reversed(KINDS):
            with self.subTest(kind=kind):
                self.post(kind, first_name=kind)
                response = self.post(kind, first_name=kind)
                self.assertContains(response, "Možná shoda")
                self.assertEqual(
                    Person.objects.filter(first_name=kind).count(), 1
                )

    # --- tlačítka -----------------------------------------------------------

    def test_save_and_add_another_keeps_second_parent(self) -> None:
        other = Person.objects.create(first_name="Olga", last_name="Bílá")
        self.partners(self.jan, self.eva)
        self.partners(self.jan, other)
        response = self.post("child", other_parent=other.pk, dalsi="znovu")
        self.assertEqual(response["HX-Retarget"], "#person-panel")
        self.assertContains(response, "Uloženo: Karel Dvořák.")
        self.assertContains(
            response, '<div id="person-detail" hx-swap-oob="innerHTML">'
        )
        self.assertContains(response, 'id="person-browser-results"')
        form = response.context["relative_form"]
        self.assertFalse(form.is_bound)
        self.assertEqual(form["other_parent"].value(), other.pk)
        self.assertFalse(form["first_name"].value())
        self.assertContains(response, f'<option value="{other.pk}" selected>')

        response = self.post(
            "child",
            headers={},
            first_name="Petr",
            other_parent="",
            dalsi="znovu",
        )
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response.url)
        self.assertContains(page, "Uloženo: Petr Dvořák.")
        self.assertFalse(page.context["relative_form"]["other_parent"].value())

    def test_sibling_another_keeps_shared_parents(self) -> None:
        father = Person.objects.create(first_name="Otec", last_name="Novák")
        self.parent(father, self.jan)
        self.parent(self.eva, self.jan)
        for headers in (HTMX, {}):
            response = self.post(
                "sibling",
                first_name=f"Petr{len(headers)}",
                shared_parents=[father.pk],
                dalsi="znovu",
                headers=headers,
            )
            if response.status_code == 302:
                response = self.client.get(response.url)
            self.assertEqual(
                response.context["relative_form"]["shared_parents"].value(),
                [father.pk],
            )

    def test_save_and_open_card(self) -> None:
        response = self.post("father", dalsi="karta")
        father = Person.objects.get(first_name="Karel")
        detail = reverse("people:detail", args=(father.pk,))
        self.assertEqual(response["HX-Push-Url"], detail)
        self.assertEqual(response.context["selected_person"], father)
        response = self.post(
            "mother", first_name="Marie", dalsi="karta", headers={}
        )
        mother = Person.objects.get(first_name="Marie")
        self.assertRedirects(
            response, reverse("people:detail", args=(mother.pk,))
        )
        self.assertContains(
            self.client.get(self.url("father")), "Uložit a otevřít kartu"
        )
        self.assertContains(
            self.client.get(self.url("child")), "Uložit a přidat další"
        )

    # --- oprávnění ----------------------------------------------------------

    def test_new_person_needs_rights_for_person_and_link(self) -> None:
        cases = (
            (self.reader, ()),
            (self.user_with("add_person"), ()),
            (self.user_with("add_relationship"), ()),
            (self.user_with("add_event"), ()),
            (
                self.user_with("add_person", "add_relationship"),
                ("mother", "father", "child", "sibling"),
            ),
            (self.user_with("add_person", "add_event"), ("spouse",)),
        )
        for user, allowed in cases:
            self.client.force_login(user)
            card = self.client.get(
                reverse("people:detail", args=(self.jan.pk,))
            )
            for kind in KINDS:
                with self.subTest(user=user.username, kind=kind):
                    status = 200 if kind in allowed else 403
                    self.assertEqual(
                        self.client.get(self.url(kind)).status_code, status
                    )
                    self.assertEqual(
                        self.url(kind) in card.content.decode(),
                        kind in allowed,
                    )
                    if status == 403:
                        self.assertEqual(self.post(kind).status_code, 403)
                        with self.assertRaises(PermissionDenied):
                            create_relative(
                                person=self.jan,
                                kind=kind,
                                data=NewRelativeInput(
                                    person=PersonInput(first_name="X")
                                ),
                                actor=user,
                            )
        self.client.logout()
        for kind in KINDS:
            self.assertEqual(self.post(kind).status_code, 403)
        self.assert_nothing_saved()

    def test_without_person_right_slots_lead_to_existing_people(self) -> None:
        self.client.force_login(self.user_with("add_relationship"))
        existing = reverse(
            "people:relationship-create-parent", args=(self.jan.pk,)
        )
        card = self.client.get(reverse("people:detail", args=(self.jan.pk,)))
        self.assertContains(card, f'href="{existing}"')
        page = self.client.get(existing + "?rodina=mother", headers=HTMX)
        self.assertNotContains(page, "Nová osoba")

    def test_fields_without_permission_are_missing_and_refused(self) -> None:
        base = ("add_person", "add_relationship")
        forged = {
            "birth_date": "1900",
            "death_date": "1950",
            "place": self.place.pk,
            "new_place_name": "Ves",
            "birth_surname": "Malá",
        }
        self.client.force_login(self.user_with(*base))
        fields = self.form("mother").fields
        for name, value in forged.items():
            with self.subTest(name=name):
                self.assertNotIn(name, fields)
                self.assertEqual(
                    self.post("mother", **{name: value}).status_code, 403
                )
        # Události bez práva zakládat místa: místo jde jen vybrat.
        self.client.force_login(self.user_with(*base, "add_event"))
        fields = self.form("mother").fields
        self.assertIn("place", fields)
        self.assertNotIn("new_place_name", fields)
        self.assertEqual(
            self.post("mother", new_place_name="Ves").status_code, 403
        )
        self.assert_nothing_saved()

    def test_services_refuse_events_without_permission(self) -> None:
        from common.date_text import parse_partial_date

        user = self.user_with("add_person", "add_relationship")
        for values in (
            {"birth_date": parse_partial_date("1900")},
            {"death_date": parse_partial_date("1950")},
            {"birth_place": self.place},
            {"birth_surname": "Malá"},
        ):
            with self.subTest(values=values), self.assertRaises(
                PermissionDenied
            ):
                create_relative(
                    person=self.jan,
                    kind="mother",
                    data=NewRelativeInput(
                        person=PersonInput(first_name="Marie"), **values
                    ),
                    actor=user,
                )
        self.assert_nothing_saved()

    def test_access_level_the_actor_cannot_see_is_refused(self) -> None:
        response = self.post("mother", access_level="admin_only")
        self.assertIn(
            "access_level", response.context["relative_form"].errors
        )
        with self.assertRaises(PermissionDenied):
            create_relative(
                person=self.jan,
                kind="mother",
                data=NewRelativeInput(
                    person=PersonInput(
                        first_name="Marie",
                        access_level=AccessLevel.ADMIN_ONLY,
                    )
                ),
                actor=self.editor,
            )
        self.assert_nothing_saved()

    def test_hidden_archived_and_missing_person_is_404(self) -> None:
        hidden = Person.objects.create(
            first_name="Skrytá", access_level=AccessLevel.ADMIN_ONLY
        )
        archived = Person.objects.create(
            first_name="Archivní", archived_at=self.jan.created_at
        )
        for person in (hidden, archived, Person(pk=99999)):
            for kind in KINDS:
                with self.subTest(person=person.pk, kind=kind):
                    self.assertEqual(
                        self.client.get(self.url(kind, person)).status_code,
                        404,
                    )
                    self.assertEqual(
                        self.post(kind, person=person).status_code, 404
                    )

    def test_chooser_offers_relatives_and_keeps_other_links(self) -> None:
        page = self.client.get(
            reverse("people:add", args=(self.jan.pk,)), headers=HTMX
        )
        for kind in KINDS:
            self.assertContains(page, f'href="{self.url(kind)}"')
        for kind in ("partner", "guardian", "friend", "other"):
            self.assertContains(
                page,
                reverse(
                    f"people:relationship-create-{kind}", args=(self.jan.pk,)
                ),
            )
