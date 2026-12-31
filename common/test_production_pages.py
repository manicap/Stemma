from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse


class HealthTests(TestCase):
    def test_anonymous_gets_only_a_bare_state(self) -> None:
        with self.assertNumQueries(1):
            response = self.client.get("/stav/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ok")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertFalse(response.cookies)
        self.assertEqual(self.client.post("/stav/").status_code, 405)

    def test_database_failure_is_503_without_details(self) -> None:
        with patch(
            "common.views.connection.cursor",
            side_effect=OperationalError("C:/tajna/cesta"),
        ):
            response = self.client.get("/stav/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.content, b"nedostupne")


@override_settings(DEBUG=False)
class ErrorPageTests(TestCase):
    def failing_overview(self, error):
        return patch(
            "common.views.get_visible_person_presentations", side_effect=error
        )

    def test_not_found(self) -> None:
        response = self.client.get("/neexistuje/")
        self.assertContains(
            response, "nepodařilo najít", status_code=404
        )

    def test_forbidden_hides_the_reason(self) -> None:
        for headers, full_page in (({}, True), ({"HX-Request": "true"}, False)):
            with (
                self.subTest(full_page=full_page),
                self.failing_overview(PermissionDenied("tajny duvod")),
            ):
                response = self.client.get("/", headers=headers)
                body = response.content.decode()
                self.assertEqual(response.status_code, 403)
                self.assertIn("Tuto akci nemůžete provést.", body)
                self.assertNotIn("tajny duvod", body)
                self.assertEqual("<!doctype html>" in body, full_page)

    def test_server_error_hides_details_and_needs_no_database(self) -> None:
        client = Client(raise_request_exception=False)
        with self.failing_overview(RuntimeError("tajna chyba")):
            response = client.get("/")
        body = response.content.decode()
        self.assertEqual(response.status_code, 500)
        self.assertIn("Něco se nepovedlo", body)
        for secret in ("tajna chyba", "Traceback", "RuntimeError"):
            self.assertNotIn(secret, body)

    def test_unknown_host_and_csrf_failure(self) -> None:
        response = self.client.get("/", headers={"host": "cizi.example"})
        self.assertContains(
            response, "Neplatný požadavek", status_code=400
        )
        response = Client(enforce_csrf_checks=True).post(
            reverse("accounts:login"), {}
        )
        self.assertContains(
            response, "Formulář už neplatí", status_code=403
        )


class ProductionRequirementsTests(TestCase):
    def test_server_packages_stay_out_of_development(self) -> None:
        root = Path(__file__).resolve().parent.parent
        development = (root / "requirements.txt").read_text("utf-8").lower()
        production = (root / "requirements-production.txt").read_text("utf-8")
        for package in ("gunicorn", "whitenoise"):
            self.assertNotIn(package, development)
            self.assertIn(package, production)


class PasswordChangeTests(TestCase):
    url = "/ucet/heslo/"
    old = "Puvodni-Heslo-481"
    new = "Nove-Dlouhe-Heslo-927"

    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(
            username="teta", password=self.old
        )

    def post(self, client, old=None, new=None, again=None):
        return client.post(
            self.url,
            {
                "old_password": old or self.old,
                "new_password1": new or self.new,
                "new_password2": again or new or self.new,
            },
        )

    def test_anonymous_and_inactive_are_sent_to_login(self) -> None:
        inactive = Client()
        inactive.force_login(self.user)
        get_user_model().objects.filter(pk=self.user.pk).update(
            is_active=False
        )
        for client in (self.client, inactive):
            for response in (client.get(self.url), self.post(client)):
                self.assertRedirects(
                    response, f"{reverse('accounts:login')}?next={self.url}"
                )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old))

    def test_form_has_all_fields_for_full_page_and_htmx(self) -> None:
        self.client.force_login(self.user)
        for headers in ({}, {"HX-Request": "true"}):
            with self.subTest(headers=headers):
                response = self.client.get(self.url, headers=headers)
                for name in (
                    "old_password",
                    "new_password1",
                    "new_password2",
                ):
                    self.assertContains(response, f'name="{name}"', count=1)
                self.assertContains(response, "aspoň 8 znaků", count=1)

    def test_change_keeps_this_session_and_ends_others(self) -> None:
        other = Client()
        for client in (self.client, other):
            self.assertTrue(client.login(username="teta", password=self.old))
        response = self.post(self.client)
        self.assertRedirects(response, "/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new))
        self.assertContains(self.client.get("/"), "Změna hesla")
        self.assertNotContains(other.get("/"), "Změna hesla")

    def test_wrong_or_weak_password_changes_nothing(self) -> None:
        self.client.force_login(self.user)
        for data in (
            {"old": "spatne"},
            {"new": "12345678"},
            {"again": "neco-jineho-55"},
        ):
            with self.subTest(data=data):
                response = self.post(self.client, **data)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "field-errors")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old))
