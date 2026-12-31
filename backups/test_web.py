import json
import logging
import shutil
import zipfile
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client

from .archive import create_backup, verify_backup
from .common import MARKER_NAME, backup_lock
from .state import STATE_NAME, get_reminder, read_state
from .testing import PRIVATE_NAME, BackupTestCase

PASSWORD = "Heslo-Majitele-481"
INDEX = "/zalohy/"
CREATE = "/zalohy/nas/"
DOWNLOAD = "/zalohy/stahnout/"


class BackupWebTestCase(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch(
            "backups.common.DataPaths.from_settings", return_value=self.paths
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.superuser = get_user_model().objects.create_superuser(
            username="majitel", password=PASSWORD
        )
        self.client.force_login(self.superuser)
        self.state_file = self.paths.work / STATE_NAME

    def client_for(self, user) -> Client:
        client = Client()
        client.force_login(user)
        return client

    def member(self, group: str):
        user = get_user_model().objects.create_user(
            username=f"clen-{group}", password=PASSWORD
        )
        user.groups.add(Group.objects.get(name=group))
        return user

    def download(self, password: str = PASSWORD):
        return self.client.post(DOWNLOAD, {"password": password})

    def temporary_files(self) -> list[Path]:
        folder = self.paths.work / "stazeni"
        return list(folder.iterdir()) if folder.exists() else []


class BackupAccessTests(BackupWebTestCase):
    def test_everyone_except_superuser_gets_404(self) -> None:
        inactive = get_user_model().objects.create_superuser(
            username="byvaly", password=PASSWORD
        )
        clients = {
            "anonym": Client(),
            "neaktivní superuser": self.client_for(inactive),
            **{
                group: self.client_for(self.member(group))
                for group in ("Čtenář", "Editor", "Správce")
            },
        }
        get_user_model().objects.filter(pk=inactive.pk).update(is_active=False)
        for name, client in clients.items():
            for url in (INDEX, CREATE, DOWNLOAD):
                for method in (client.get, client.post):
                    with self.subTest(user=name, url=url, method=method):
                        response = method(url, {"password": PASSWORD})
                        self.assertEqual(response.status_code, 404)
            page = client.get("/")
            self.assertNotContains(page, INDEX)
            self.assertNotContains(page, "backup-reminder")
        self.assertEqual(self.nas_files(), [])
        self.assertFalse(self.paths.work.exists())

    def test_superuser_has_link_and_methods_are_fixed(self) -> None:
        self.assertContains(self.client.get("/"), f'href="{INDEX}"')
        self.assertEqual(self.client.get(CREATE).status_code, 405)
        self.assertEqual(self.client.get(DOWNLOAD).status_code, 405)
        self.assertEqual(self.client.post(INDEX).status_code, 405)

    def test_post_without_csrf_token_is_refused(self) -> None:
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.superuser)
        for url in (CREATE, DOWNLOAD):
            self.assertEqual(
                client.post(url, {"password": PASSWORD}).status_code, 403
            )
        self.assertEqual(self.nas_files(), [])


class BackupPageTests(BackupWebTestCase):
    def test_get_has_every_field_for_full_page_and_htmx(self) -> None:
        for headers in ({}, {"HX-Request": "true"}):
            with self.subTest(headers=headers):
                response = self.client.get(INDEX, headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertIn("no-store", response["Cache-Control"])
                body = response.content.decode()
                forms = {
                    url: body.split(f'action="{url}"')[1].split("</form>")[0]
                    for url in (CREATE, DOWNLOAD)
                }
                for form in forms.values():
                    self.assertIn('name="csrfmiddlewaretoken"', form)
                    self.assertIn('type="submit"', form)
                self.assertEqual(forms[DOWNLOAD].count('name="password"'), 1)
                self.assertIn('type="password"', forms[DOWNLOAD])

    def test_backup_to_nas_is_listed_as_verified(self) -> None:
        response = self.client.post(CREATE, follow=True)

        self.assertRedirects(response, INDEX)
        name = self.nas_files()[0]
        self.assertContains(response, name)
        self.assertContains(response, "· ověřená")
        self.assertContains(response, "Počet záloh: 1")
        self.assertContains(response, "volné místo")
        verify_backup(self.nas / name, work=self.paths.work)
        self.assertEqual(read_state().latest.name, name)

    def test_unknown_or_changed_file_is_not_verified(self) -> None:
        self.client.post(CREATE)
        with open(self.nas / self.nas_files()[0], "ab") as handle:
            handle.write(b"x")
        (self.nas / "stemma-2020-01-01_120000.zip").write_bytes(b"x")
        (self.nas / "stemma-2020-99-99_120000.zip").write_bytes(b"x")
        (self.nas / "jiny-soubor.zip").write_bytes(b"x")
        response = self.client.get(INDEX)
        self.assertContains(response, "· neověřená", count=2)
        self.assertNotContains(response, "· ověřená")
        self.assertNotContains(response, "jiny-soubor")

    def test_failures_are_explained(self) -> None:
        def no_marker():
            (self.nas / MARKER_NAME).unlink()

        def disconnected():
            shutil.rmtree(self.nas)

        for prepare, text in (
            (no_marker, "chybí značka"),
            (disconnected, "NAS nejspíš není připojený"),
        ):
            with self.subTest(text=text):
                prepare()
                response = self.client.post(CREATE)
                self.assertContains(response, text, status_code=409)
                page = self.client.get(INDEX)
                self.assertContains(page, "Poslední pokus o zálohu na NAS")
        self.assertFalse(self.nas.exists())

    def test_low_space_and_running_backup_are_explained(self) -> None:
        with patch(
            "backups.common.shutil.disk_usage",
            return_value=SimpleNamespace(free=1024),
        ):
            self.assertContains(
                self.client.post(CREATE),
                "není dost volného místa",
                status_code=409,
            )
            self.assertContains(
                self.download(), "není dost volného místa", status_code=409
            )
        self.state_file.unlink()
        with backup_lock(self.paths.work):
            for response in (self.client.post(CREATE), self.download()):
                self.assertContains(
                    response, "právě běží", status_code=409
                )
            self.assertContains(
                self.client.get(INDEX), "Záloha právě běží"
            )
        self.assertIsNone(read_state().failure)

    def test_success_clears_the_failure(self) -> None:
        (self.nas / MARKER_NAME).unlink()
        self.client.post(CREATE)
        self.assertIsNotNone(read_state().failure)
        (self.nas / MARKER_NAME).touch()
        self.client.post(CREATE)
        self.assertIsNone(read_state().failure)

    def test_backup_survives_unwritable_state(self) -> None:
        with (
            patch("backups.state.os.replace", side_effect=OSError("x")),
            self.assertLogs("backups.services", logging.WARNING),
        ):
            response = self.client.post(CREATE)
        self.assertRedirects(response, INDEX)
        self.assertEqual(len(self.nas_files()), 1)


class DownloadTests(BackupWebTestCase):
    def test_download_is_a_valid_backup_with_private_attachment(self) -> None:
        response = self.download()

        self.assertTrue(response.streaming)
        self.assertRegex(
            response["Content-Disposition"],
            r'^attachment; filename="stemma-[\d_-]+\.zip"$',
        )
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])
        self.assertIsNone(read_state().download)
        content = b"".join(response.streaming_content)
        response.close()
        self.assertEqual(len(content), int(response["Content-Length"]))
        with zipfile.ZipFile(BytesIO(content)) as archive:
            self.assertIn(
                self.contents[PRIVATE_NAME],
                [archive.read(name) for name in archive.namelist()],
            )
        self.assertEqual(self.temporary_files(), [])
        self.assertEqual(self.nas_files(), [])

        record = read_state().download
        copy = self.root / "stazena.zip"
        copy.write_bytes(content)
        self.assertEqual(
            verify_backup(copy, work=self.paths.work).sha256, record.sha256
        )
        page = self.client.get(INDEX)
        self.assertContains(page, record.sha256)
        self.assertContains(page, "Naposledy odesláno")
        # Stažení nenahrazuje zálohu na NASu.
        self.assertIsNone(read_state().latest)

    def test_wrong_or_missing_password(self) -> None:
        for password in ("spatne", ""):
            with self.subTest(password=password):
                response = self.download(password)
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.streaming)
                self.assertContains(response, "field-errors")
                self.assertContains(response, 'name="password"', count=1)
        self.assertNotContains(self.download("spatne"), "spatne")
        self.assertEqual(self.temporary_files(), [])

    def test_interrupted_or_unread_download_is_cleaned(self) -> None:
        for chunks in (0, 1):
            with (
                self.subTest(chunks=chunks),
                patch("backups.services.CHUNK_SIZE", 100),
            ):
                response = self.download()
                content = iter(response.streaming_content)
                for _ in range(chunks):
                    self.assertEqual(len(next(content)), 100)
                response.close()
                self.assertEqual(self.temporary_files(), [])
                self.assertIsNone(read_state().download)

    def test_nas_is_not_needed(self) -> None:
        shutil.rmtree(self.nas)
        response = self.download()
        self.assertTrue(response.streaming)
        response.close()

    def test_private_name_is_in_no_message_or_log(self) -> None:
        attachment = self.attachments[PRIVATE_NAME]
        shutil.move(self.blob(PRIVATE_NAME), self.root / "odlozeno")
        with self.assertLogs(level=logging.DEBUG) as logs:
            logging.getLogger("test").warning("aspoň jeden záznam")
            responses = [self.client.post(CREATE), self.download()]
            responses.append(self.client.get(INDEX))
        text = " ".join(
            [*logs.output, *(item.content.decode() for item in responses)]
        )
        self.assertIn(f"č. {attachment.pk}", text)
        text += self.state_file.read_text(encoding="utf-8")
        for secret in (PRIVATE_NAME, attachment.storage_key):
            self.assertNotIn(secret, text)


class StateTests(BackupWebTestCase):
    def test_damaged_state_breaks_nothing(self) -> None:
        self.client.post(CREATE)
        valid = json.loads(self.state_file.read_text("utf-8"))
        wrong_name = json.loads(json.dumps(valid))
        wrong_name["verified"][0]["name"] = "<script>.zip"
        naive_time = json.loads(json.dumps(valid))
        naive_time["verified"][0]["at"] = "2026-01-01"
        for content in (
            b"",
            b"\xff\xfe",
            b"[]",
            b"{}",
            b'{"version": 2}',
            b"[" * 100_000,
            json.dumps(wrong_name).encode(),
            json.dumps(naive_time).encode(),
        ):
            with self.subTest(content=content[:20]):
                self.state_file.write_bytes(content)
                self.assertContains(
                    self.client.get(INDEX), "nejde přečíst"
                )
                self.assertContains(self.client.get("/"), "is-overdue")
        self.client.post(CREATE)
        self.assertFalse(read_state().is_damaged)

    def test_reminder_ages(self) -> None:
        self.assertContains(self.client.get("/"), "není žádná ověřená záloha")
        self.client.post(CREATE)
        response = self.client.get("/")
        self.assertContains(response, "před méně než dnem")
        self.assertNotContains(response, "is-overdue")
        made = read_state().latest.at
        for age, overdue in (
            (timedelta(days=14), False),
            (timedelta(days=14, seconds=1), True),
            (timedelta(days=-1), False),
        ):
            with self.subTest(age=age):
                reminder = get_reminder(made + age)
                self.assertIs(reminder.is_overdue, overdue)
                self.assertGreaterEqual(reminder.nas_days, 0)

    def test_overview_never_touches_the_nas(self) -> None:
        self.client.post(CREATE)
        shutil.rmtree(self.nas)
        with patch(
            "backups.common.check_target", side_effect=AssertionError
        ), patch("backups.services.check_target", side_effect=AssertionError):
            response = self.client.get("/")
        self.assertContains(response, "Poslední ověřená záloha na NAS")

    def test_deleted_backup_is_forgotten_but_disconnected_nas_is_not(
        self,
    ) -> None:
        self.client.post(CREATE)
        name = self.nas_files()[0]
        moved = self.root / "odpojeno"
        self.nas.rename(moved)
        self.client.get(INDEX)
        self.assertEqual(read_state().latest.name, name)
        moved.rename(self.nas)
        (self.nas / name).unlink()
        self.client.get(INDEX)
        self.assertIsNone(read_state().latest)

    def test_only_the_configured_target_counts_as_nas(self) -> None:
        local = self.root / "mistni"
        local.mkdir()
        (local / MARKER_NAME).touch()
        output = StringIO()
        call_command("create_backup", target=local, stdout=output)
        self.assertIsNone(read_state().latest)
        call_command("create_backup", target=self.nas, stdout=output)
        self.assertEqual(read_state().latest.name, self.nas_files()[0])

    def test_verify_command_marks_a_backup_as_verified(self) -> None:
        backup = create_backup(target=self.nas, paths=self.paths)
        self.assertContains(self.client.get(INDEX), "· neověřená")
        call_command("verify_backup", str(backup.path), stdout=StringIO())
        self.assertContains(self.client.get(INDEX), "· ověřená")
