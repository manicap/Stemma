from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from common.choices import AccessLevel
from materials.models import AttachmentCategory, AttachmentRole

from .models import Person

TAG = (
    r'<(?:input|select|textarea)[ ](?=[^>]*[ ]id="%s")(?=[^>]*%s)[^>]*>'
)
MARK = '<span class="required-mark" aria-hidden="true">*</span>'


class RequiredFieldMarkingTests(TestCase):
    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        override = override_settings(
            PROTECTED_ATTACHMENTS_ROOT=self.temporary_directory.name
        )
        override.enable()
        self.addCleanup(override.disable)
        AttachmentCategory.objects.create(code="rq-cat", name="Dokument")
        AttachmentRole.objects.create(code="rq-role", name="Doklad")
        self.person = Person.objects.create(
            first_name="Anna",
            last_name="Nováková",
            access_level=AccessLevel.PUBLIC,
        )
        self.other = Person.objects.create(
            first_name="Jan",
            last_name="Novák",
            access_level=AccessLevel.PUBLIC,
        )
        admin = get_user_model().objects.create_superuser(
            username="rq-admin", password="x"
        )
        self.client.force_login(admin)

    def assert_marks_follow_form(self, url: str, context_key: str) -> None:
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        form = response.context[context_key]
        content = response.content.decode()
        self.assertIn("povinné pole", content)
        self.assertIn('<p class="form-legend">', content)
        required = [f for f in form if f.field.required]
        optional = [f for f in form if not f.field.required]
        self.assertTrue(required, url)
        for field in required:
            label = f'<label for="{field.id_for_label}">{field.label} {MARK}'
            self.assertIn(label, content, f"{url}: {field.name}")
            self.assertRegex(
                content,
                TAG % (field.id_for_label, "aria-required"),
            )
        for field in optional:
            self.assertNotIn(
                f'<label for="{field.id_for_label}">{field.label} {MARK}',
                content,
                f"{url}: {field.name}",
            )
        self.assertIn("(povinné)", content)

    def test_all_forms_mark_required_fields_from_real_state(self) -> None:
        pid = (self.person.pk,)
        cases = (
            (reverse("people:edit", args=pid), "person_form"),
            (reverse("people:create"), "person_create_form"),
            (
                reverse("people:relationship-create-parent", args=pid),
                "relationship_form",
            ),
            (reverse("people:birth-create", args=pid), "life_event_form"),
            (reverse("people:education-create", args=pid), "life_event_form"),
            (reverse("people:health-record-create", args=pid), "health_record_form"),
            (
                reverse("people:material-attachment-create", args=pid),
                "attachment_form",
            ),
        )
        for url, key in cases:
            with self.subTest(url=url):
                self.assert_marks_follow_form(url, key)

    def test_title_marker_depends_on_event_type(self) -> None:
        pid = (self.person.pk,)
        education = self.client.get(
            reverse("people:education-create", args=pid)
        ).content.decode()
        birth = self.client.get(
            reverse("people:birth-create", args=pid)
        ).content.decode()
        self.assertIn(f'<label for="id_title">Škola nebo obor {MARK}', education)
        self.assertRegex(education, TAG % ("id_title", "aria-required"))
        self.assertIn('<label for="id_title">Název</label>', birth)
        self.assertNotRegex(birth, TAG % ("id_title", "aria-required"))

    def test_htmx_partial_has_marks_and_legend(self) -> None:
        response = self.client.get(
            reverse("people:education-create", args=(self.person.pk,)),
            headers={"HX-Request": "true"},
        )
        self.assertContains(response, 'class="form-legend"')
        self.assertContains(response, MARK)


class NotFoundPageTests(TestCase):
    LOGIN_SENTENCE = "Pokud máte účet,"

    def setUp(self) -> None:
        self.hidden = Person.objects.create(
            first_name="Skrytá",
            last_name="Osoba",
            access_level=AccessLevel.ADMIN_ONLY,
        )

    def test_anonymous_sees_login_hint_without_leak(self) -> None:
        hidden = self.client.get(f"/osoby/{self.hidden.pk}/")
        missing = self.client.get("/osoby/999999/")
        self.assertEqual(hidden.status_code, 404)
        self.assertContains(hidden, self.LOGIN_SENTENCE, status_code=404)
        self.assertContains(
            hidden, reverse("accounts:login") + "?next=/", status_code=404
        )
        self.assertContains(hidden, "Zpět na seznam osob", status_code=404)
        # Same text regardless of existence (URLs differ only in the request).
        strip = lambda r: r.content.decode().replace(  # noqa: E731
            str(self.hidden.pk), "N"
        ).replace("999999", "N")
        self.assertEqual(strip(hidden), strip(missing))

    def test_authenticated_user_does_not_see_login_hint(self) -> None:
        user = get_user_model().objects.create_user(username="nf-user")
        self.client.force_login(user)
        response = self.client.get(f"/osoby/{self.hidden.pk}/")
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(
            response, self.LOGIN_SENTENCE, status_code=404
        )
        self.assertContains(
            response, "Obsah neexistuje nebo k němu nemáte přístup.",
            status_code=404,
        )

    def test_htmx_partial_behaves_the_same(self) -> None:
        anonymous = self.client.get(
            f"/osoby/{self.hidden.pk}/", headers={"HX-Request": "true"}
        )
        self.assertContains(anonymous, self.LOGIN_SENTENCE, status_code=404)
        self.assertNotContains(anonymous, "<html", status_code=404)
        user = get_user_model().objects.create_user(username="nf-htmx")
        self.client.force_login(user)
        logged = self.client.get(
            f"/osoby/{self.hidden.pk}/", headers={"HX-Request": "true"}
        )
        self.assertNotContains(logged, self.LOGIN_SENTENCE, status_code=404)
