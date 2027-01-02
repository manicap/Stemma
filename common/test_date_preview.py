"""Potvrzení data: jen pro přihlášené, bez zápisu a bez čtení osob."""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class DatePreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.user = get_user_model().objects.create_user(username="datum")
        cls.url = reverse("common:date-preview")

    def preview(self, text: str, **values):
        return self.client.post(
            self.url,
            {
                "date_field": "date_text",
                "date_text": text,
                "date_range": "1",
            }
            | values,
        )

    def test_description_and_error(self) -> None:
        self.client.force_login(self.user)
        for text, expected in (
            ("12.3.1872", "12. března 1872"),
            ("~1870", "přibližně 1870"),
            ("od 1990", "od roku 1990, konec neuveden"),
            ("12. 3. 72", "Rok zapište čtyřmi číslicemi"),
        ):
            with self.subTest(text=text):
                response = self.preview(text)
                self.assertContains(response, expected)
                self.assertNotContains(response, "<form")
        self.assertEqual(self.preview("").content.strip(), b"")

    def test_range_support_follows_selected_type(self) -> None:
        self.client.force_login(self.user)
        refused = self.preview(
            "1990–1999", date_range="0", date_subject="Narození"
        )
        self.assertContains(refused, "Narození nemůže být období")
        typed = {
            "date_range": "0",
            "date_type_field": "relationship_type_code",
            "date_range_types": "step_parent foster_parent",
        }
        self.assertContains(
            self.preview(
                "1990–1999", relationship_type_code="foster_parent", **typed
            ),
            "od roku 1990 do roku 1999",
        )
        self.assertContains(
            self.preview(
                "1990–1999",
                relationship_type_code="biological_parent",
                **typed,
            ),
            "nemůže být období",
        )

    def test_input_is_escaped(self) -> None:
        self.client.force_login(self.user)
        response = self.preview(
            "1990–1999", date_range="0", date_subject="<script>x</script>"
        )
        self.assertNotContains(response, "<script>")

    def test_only_logged_in_post_with_csrf(self) -> None:
        self.assertEqual(self.preview("1872").status_code, 403)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(
            strict.post(self.url, {"date_text": "1872"}).status_code, 403
        )

    def test_does_not_touch_data(self) -> None:
        self.client.force_login(self.user)
        # Jen relace a přihlášený uživatel.
        with self.assertNumQueries(2):
            self.preview("1872")
