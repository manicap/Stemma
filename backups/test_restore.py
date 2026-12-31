import json
import os
import shutil
import sqlite3
from contextlib import closing
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import CommandError, call_command

from . import restore as restore_module
from .archive import create_backup
from .common import (
    BackupError,
    DataPaths,
    backup_lock,
    hold_application_lock,
)
from .restore import restore_backup
from .testing import (
    PRIVATE_NAME,
    BackupTestCase,
    change_manifest,
    rewrite_zip,
    tree,
)


class RestoreTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.execute(
            "INSERT INTO django_session VALUES "
            "('stare-prihlaseni', 'x', '2099-01-01')"
        )
        self.backup = create_backup(target=self.nas, paths=self.paths)
        self.empty = self.data_paths("nova")

    def data_paths(self, name: str) -> DataPaths:
        folder = self.root / name
        return DataPaths(
            database=folder / "db.sqlite3",
            attachments=folder / "attachments",
            work=self.root / f"{name}-pracovni",
        )

    def restore(self, paths=None, **options):
        return restore_backup(
            self.backup.path, paths=paths or self.empty, **options
        )

    def assert_fails(self, code: str, *args, **options) -> BackupError:
        with self.assertRaises(BackupError) as caught:
            self.restore(*args, **options)
        self.assertEqual(caught.exception.code, code)
        self.assertNotIn(PRIVATE_NAME, str(caught.exception))
        return caught.exception

    def all_rows(self, database: Path) -> dict[str, list[tuple]]:
        tables = [
            name
            for (name,) in self.query(
                "SELECT name FROM sqlite_master WHERE type='table'", database
            )
        ]
        return {
            name: self.query(f'SELECT * FROM "{name}"', database)
            for name in tables
            if name != "django_session"
        }

    # --- celý kruh -------------------------------------------------------

    def test_full_circle_into_an_empty_folder(self) -> None:
        result = self.restore()

        self.assertIsNone(result.previous)
        self.assertEqual(
            self.all_rows(self.empty.database),
            self.all_rows(self.paths.database),
        )
        self.assertEqual(
            tree(self.empty.attachments), tree(self.paths.attachments)
        )
        for name, content in self.contents.items():
            self.assertEqual(
                self.blob(name, self.empty.attachments).read_bytes(), content
            )
        self.assertEqual(
            sorted(path.name for path in self.empty.database.parent.iterdir()),
            ["attachments", "db.sqlite3"],
        )

    def test_old_logins_are_not_restored(self) -> None:
        self.assertEqual(
            self.query("SELECT count(*) FROM django_session"), [(1,)]
        )
        self.restore()
        self.assertEqual(
            self.query(
                "SELECT count(*) FROM django_session", self.empty.database
            ),
            [(0,)],
        )

    def test_restored_files_are_private(self) -> None:
        if os.name == "nt":
            self.skipTest("Windows práva souborů POSIX nemá.")
        self.restore()
        self.assertEqual(self.empty.database.stat().st_mode & 0o777, 0o600)
        for path in self.empty.attachments.rglob("*"):
            self.assertEqual(
                path.stat().st_mode & 0o777, 0o700 if path.is_dir() else 0o600
            )

    # --- existující data -------------------------------------------------

    def damage_live_data(self) -> dict[str, bytes]:
        """Změň ostrá data a nech u nich i nezapsaný WAL."""

        copy = self.root / "s-walem"
        copy.mkdir()
        self.execute("PRAGMA journal_mode=WAL")
        with closing(sqlite3.connect(self.paths.database)) as writer:
            writer.execute("UPDATE people_person SET first_name='Nová'")
            writer.commit()
            for suffix in ("", "-wal"):
                name = f"{self.paths.database.name}{suffix}"
                shutil.copy(self.paths.database.with_name(name), copy / name)
        for path in copy.iterdir():
            shutil.copy(path, self.paths.database.with_name(path.name))
        self.blob("foto.png").write_bytes(b"novejsi obsah")
        self.assertGreater(
            Path(f"{self.paths.database}-wal").stat().st_size, 0
        )
        return self.live_files()

    def live_files(self) -> dict[str, bytes]:
        return {
            name: content
            for name, content in tree(self.paths.database.parent).items()
            if not name.startswith("pracovni/")
        }

    def test_existing_data_need_the_switch(self) -> None:
        before = self.live_files()
        self.assert_fails("target_not_empty", self.paths)
        self.assertEqual(self.live_files(), before)

    def test_only_a_leftover_wal_counts_as_data(self) -> None:
        self.empty.database.parent.mkdir()
        Path(f"{self.empty.database}-wal").write_bytes(b"x")
        self.assert_fails("target_not_empty")

    def test_replaced_data_are_kept_aside_with_their_wal(self) -> None:
        self.damage_live_data()
        result = self.restore(self.paths, replace_existing=True)

        self.assertEqual(
            self.query("SELECT first_name FROM people_person"), [("Anna",)]
        )
        self.assertFalse(Path(f"{self.paths.database}-wal").exists())
        self.assertEqual(
            self.blob("foto.png").read_bytes(), self.contents["foto.png"]
        )
        self.assertEqual(
            self.query(
                "SELECT first_name FROM people_person",
                result.previous / "db.sqlite3",
            ),
            [("Nová",)],
        )
        self.assertEqual(
            self.blob("foto.png", result.previous / "attachments").read_bytes(),
            b"novejsi obsah",
        )

    # --- selhání ---------------------------------------------------------

    def test_failure_of_every_move_returns_the_original_state(self) -> None:
        before = self.damage_live_data()
        original = os.rename
        for failing in range(1, 6):
            calls = []

            def rename(origin, destination):
                calls.append(origin)
                if len(calls) == failing:
                    raise OSError(5, "chyba disku", str(origin))
                original(origin, destination)

            with (
                self.subTest(move=failing),
                patch.object(restore_module.os, "rename", rename),
            ):
                self.assert_fails(
                    "storage_failed", self.paths, replace_existing=True
                )
                self.assertGreaterEqual(len(calls), failing)
                self.assertEqual(self.live_files(), before)
        self.assertEqual(
            self.query("SELECT first_name FROM people_person"), [("Nová",)]
        )

    def test_failure_of_preparation_keeps_the_original_state(self) -> None:
        before = self.damage_live_data()
        for step in (
            "extract_entry",
            "flush_to_disk",
            "verify_database",
            "_forget_sessions",
            "_swap",
        ):
            for error in (OSError(5, "chyba"), KeyboardInterrupt()):
                with (
                    self.subTest(step=step, error=type(error)),
                    patch.object(restore_module, step, side_effect=error),
                    self.assertRaises((BackupError, KeyboardInterrupt)),
                ):
                    self.restore(self.paths, replace_existing=True)
                self.assertEqual(self.live_files(), before)

    def test_failed_return_names_the_folder_with_original_data(self) -> None:
        self.damage_live_data()
        original = os.rename
        calls = []

        def rename(origin, destination):
            calls.append(origin)
            if len(calls) >= 3:
                raise OSError(5, "chyba disku")
            original(origin, destination)

        with patch.object(restore_module.os, "rename", rename):
            error = self.assert_fails(
                "rollback_failed", self.paths, replace_existing=True
            )
        self.assertIn("puvodni-", str(error))
        aside = next(self.paths.database.parent.glob("puvodni-*"))
        self.assertTrue((aside / "db.sqlite3").is_file())

    def test_damaged_backup_changes_nothing(self) -> None:
        before = self.live_files()
        data = bytearray(self.backup.path.read_bytes())
        data[len(data) // 2] ^= 1
        self.backup.path.write_bytes(data)
        with self.assertRaises(BackupError):
            self.restore(self.paths, replace_existing=True)
        self.assertEqual(self.live_files(), before)

    def test_low_space_changes_nothing(self) -> None:
        before = self.live_files()
        with patch(
            "backups.common.shutil.disk_usage",
            return_value=SimpleNamespace(free=1024),
        ):
            self.assert_fails("low_space", self.paths, replace_existing=True)
        self.assertEqual(self.live_files(), before)

    # --- verze a běžící aplikace -----------------------------------------

    def test_backup_with_an_unknown_migration_is_refused(self) -> None:
        self.execute(
            "INSERT INTO django_migrations (app, name, applied) "
            "VALUES ('people', '9999_budoucnost', '2099-01-01')"
        )
        self.backup = create_backup(target=self.nas, paths=self.paths)
        self.assert_fails("backup_newer")
        self.assertFalse(self.empty.database.exists())

    def test_older_backup_is_accepted(self) -> None:
        self.execute(
            "DELETE FROM django_migrations WHERE app='accounts' "
            "AND name='0014_grave_site_permissions'"
        )
        self.backup = create_backup(target=self.nas, paths=self.paths)
        self.restore()

    def test_forged_manifest_cannot_hide_a_newer_database(self) -> None:
        changed = self.root / "zmenena.zip"

        def change(content):
            change_manifest(
                content,
                lambda manifest: manifest["migrations"]["people"].pop(),
            )
            json.loads(content["soupis.json"])

        rewrite_zip(self.backup.path, changed, change, self.key)
        self.backup = SimpleNamespace(path=changed)
        self.assert_fails("backup_damaged")

    def test_running_application_or_backup_blocks_restore(self) -> None:
        with hold_application_lock(self.empty.work):
            with hold_application_lock(self.empty.work):
                self.assert_fails("application_running")
        with backup_lock(self.empty.work):
            self.assert_fails("already_running")
        self.restore()

    def test_application_does_not_start_during_restore(self) -> None:
        original = restore_module._swap

        def swap(*args):
            with self.assertRaises(BackupError) as caught:
                hold_application_lock(self.empty.work)
            self.assertEqual(caught.exception.code, "restore_running")
            return original(*args)

        with patch.object(restore_module, "_swap", swap):
            self.restore()

    # --- příkaz ----------------------------------------------------------

    def test_command(self) -> None:
        output = StringIO()
        with patch(
            "backups.common.DataPaths.from_settings", return_value=self.paths
        ):
            with self.assertRaisesMessage(CommandError, "--replace-existing"):
                call_command("restore_backup", str(self.backup.path))
            call_command(
                "restore_backup",
                str(self.backup.path),
                "--replace-existing",
                stdout=output,
            )
        self.assertIn("Obnoveno ze zálohy", output.getvalue())
        self.assertIn("puvodni-", output.getvalue())
        self.assertNotIn(PRIVATE_NAME, output.getvalue())
