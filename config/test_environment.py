import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from .environment import is_production, load_production_settings

SECRET = "zkusebni-hodnota-" + "x7Q" * 20
BASE_DIR = Path(tempfile.gettempdir()).resolve() / "stemma-kod"
DATA_DIR = Path(tempfile.gettempdir()).resolve() / "stemma-data"


def environment(**changes) -> dict[str, str]:
    values = {
        "STEMMA_ENV": "production",
        "STEMMA_SECRET_KEY": SECRET,
        "STEMMA_ALLOWED_HOSTS": "stemma.example, 192.0.2.10",
        "STEMMA_DATA_DIR": str(DATA_DIR),
    }
    values.update(changes)
    return {name: value for name, value in values.items() if value is not None}


def load(**changes):
    return load_production_settings(environment(**changes), base_dir=BASE_DIR)


class ProductionSettingsTests(SimpleTestCase):
    def test_mode_is_explicit_and_typo_is_rejected(self) -> None:
        self.assertTrue(is_production({"STEMMA_ENV": "production"}))
        self.assertFalse(is_production({}))
        self.assertFalse(is_production({"STEMMA_ENV": "development"}))
        with self.assertRaises(ImproperlyConfigured):
            is_production({"STEMMA_ENV": "prod"})

    def test_every_missing_value_is_named(self) -> None:
        with self.assertRaises(ImproperlyConfigured) as caught:
            load(
                STEMMA_SECRET_KEY=None,
                STEMMA_ALLOWED_HOSTS=" ",
                STEMMA_DATA_DIR=None,
            )
        for name in (
            "STEMMA_SECRET_KEY",
            "STEMMA_ALLOWED_HOSTS",
            "STEMMA_DATA_DIR",
        ):
            self.assertIn(name, str(caught.exception))

    def test_invalid_values_are_rejected_without_leaking_the_key(self) -> None:
        for changes in (
            {"STEMMA_SECRET_KEY": "kratky-klic"},
            {"STEMMA_ALLOWED_HOSTS": "*"},
            {"STEMMA_ALLOWED_HOSTS": ","},
            {"STEMMA_DATA_DIR": "relativni/slozka"},
            {"STEMMA_HTTPS": "ano"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(ImproperlyConfigured) as caught:
                    load(**changes)
                self.assertNotIn("kratky-klic", str(caught.exception))

    def test_debug_cannot_be_enabled(self) -> None:
        values = load(DEBUG="1", STEMMA_DEBUG="1", DJANGO_DEBUG="True")
        self.assertIs(values["DEBUG"], False)

    def test_paths_have_defaults_and_can_be_overridden(self) -> None:
        values = load()
        self.assertEqual(
            values["DATABASES"]["default"]["NAME"], DATA_DIR / "db.sqlite3"
        )
        self.assertEqual(
            values["PROTECTED_ATTACHMENTS_ROOT"], DATA_DIR / "attachments"
        )
        self.assertEqual(values["STATIC_ROOT"], BASE_DIR / "staticfiles")
        self.assertIsNone(values["BACKUP_TARGET_DIR"])
        self.assertEqual(values["BACKUP_KEY_FILE"], DATA_DIR / "zaloha.klic")
        other = DATA_DIR / "jinam"
        values = load(
            STEMMA_DATABASE_PATH=str(other / "a.sqlite3"),
            STEMMA_ATTACHMENTS_DIR=str(other / "b"),
            STEMMA_STATIC_ROOT=str(other / "c"),
            STEMMA_BACKUP_DIR=str(other / "d"),
            STEMMA_BACKUP_WORK_DIR=str(other / "e"),
            STEMMA_BACKUP_KEY_FILE=str(other / "f"),
        )
        self.assertEqual(values["BACKUP_KEY_FILE"], other / "f")
        self.assertEqual(
            (
                values["DATABASES"]["default"]["NAME"],
                values["PROTECTED_ATTACHMENTS_ROOT"],
                values["STATIC_ROOT"],
                values["BACKUP_TARGET_DIR"],
                values["BACKUP_WORK_DIR"],
            ),
            (
                other / "a.sqlite3",
                other / "b",
                other / "c",
                other / "d",
                other / "e",
            ),
        )

    def test_sqlite_options(self) -> None:
        options = load()["DATABASES"]["default"]["OPTIONS"]
        self.assertEqual(options["timeout"], 20)
        self.assertEqual(options["transaction_mode"], "IMMEDIATE")
        self.assertIn("journal_mode=WAL", options["init_command"])

    def test_https_switch(self) -> None:
        for flag, expected in ((None, False), ("0", False), ("1", True)):
            with self.subTest(flag=flag):
                values = load(STEMMA_HTTPS=flag)
                self.assertIs(values["SESSION_COOKIE_SECURE"], expected)
                self.assertIs(values["CSRF_COOKIE_SECURE"], expected)
                self.assertEqual(
                    values["SECURE_PROXY_SSL_HEADER"],
                    ("HTTP_X_FORWARDED_PROTO", "https") if expected else None,
                )

    def test_health_check_host_is_always_allowed(self) -> None:
        self.assertEqual(
            load()["ALLOWED_HOSTS"],
            ["stemma.example", "192.0.2.10", "localhost", "127.0.0.1"],
        )


class ProductionProcessTests(SimpleTestCase):
    """Skutečný samostatný proces nad dočasnou složkou."""

    def manage(self, *arguments: str, env: dict[str, str]):
        base = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith(("STEMMA_", "DJANGO_"))
        }
        return subprocess.run(
            [sys.executable, "manage.py", *arguments],
            cwd=settings.BASE_DIR,
            env={**base, **env, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )

    def test_missing_variable_stops_the_application(self) -> None:
        result = self.manage(
            "check", env=environment(STEMMA_SECRET_KEY=None)
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("STEMMA_SECRET_KEY", result.stderr)

    def test_deploy_check_passes_for_http_and_https(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            for https, warnings in (
                ("0", {"W004", "W008", "W012", "W016"}),
                ("1", {"W004", "W008"}),
            ):
                with self.subTest(https=https):
                    result = self.manage(
                        "check",
                        "--deploy",
                        env=environment(
                            STEMMA_DATA_DIR=folder, STEMMA_HTTPS=https
                        ),
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    found = {
                        part.split(")")[0]
                        for part in result.stderr.split("(security.")[1:]
                    }
                    self.assertEqual(found, warnings)
            self.assertEqual(list(Path(folder).iterdir()), [])
