import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pyzipper
from django.conf import settings
from django.core.management import CommandError, call_command

from . import archive as archive_module
from .archive import create_backup, create_download, verify_backup
from .common import (
    MARKER_NAME,
    BackupError,
    backup_is_running,
    backup_lock,
)
from .targets import prepare_target
from .testing import (
    PRIVATE_NAME,
    BackupTestCase,
    change_manifest,
    read_zip,
    rewrite_zip,
    write_zip,
)


class CreateBackupTests(BackupTestCase):
    def create(self):
        return create_backup(target=self.nas, paths=self.paths)

    def assert_fails(self, code: str, action=None) -> BackupError:
        with self.assertRaises(BackupError) as caught:
            (action or self.create)()
        self.assertEqual(caught.exception.code, code)
        self.assertNotIn(PRIVATE_NAME, str(caught.exception))
        for attachment in self.attachments.values():
            self.assertNotIn(attachment.storage_key, str(caught.exception))
        return caught.exception

    def test_backup_has_database_all_attachments_and_manifest(self) -> None:
        backup = self.create()

        self.assertRegex(
            backup.name, r"^stemma-\d{4}-\d\d-\d\d_\d{6}\.zip$"
        )
        self.assertEqual(self.nas_files(), [backup.name])
        stored = read_zip(backup.path, self.key)
        manifest = json.loads(stored["soupis.json"])
        for name, content in self.contents.items():
            key = self.attachments[name].storage_key
            entry = next(item for item in stored if item.endswith(key))
            self.assertEqual(stored[entry], content)
        self.assertEqual(len(stored), 4)
        self.assertEqual(manifest["format_version"], 2)
        self.assertEqual(manifest["app_commit"], "abc1234")
        self.assertIn("0001_initial", manifest["migrations"]["accounts"])
        self.assertEqual(len(manifest["files"]), 3)
        self.assertEqual(
            list(self.paths.work.glob(".stemma-*")), []
        )

    def test_secret_key_is_not_in_the_backup(self) -> None:
        backup = self.create()
        content = b"".join(read_zip(backup.path, self.key).values())
        for secret in (settings.SECRET_KEY, self.key.text):
            self.assertNotIn(secret.encode(), content)
            self.assertNotIn(secret.encode(), backup.path.read_bytes())

    def test_backup_during_open_write_transaction_is_consistent(self) -> None:
        self.execute("PRAGMA journal_mode=WAL")
        with closing(
            sqlite3.connect(self.paths.database, isolation_level=None)
        ) as writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("UPDATE people_person SET first_name='Rozepsaná'")
            writer.execute("DELETE FROM materials_attachment")
            backup = self.create()
            writer.execute("COMMIT")
        self.assertEqual(backup.manifest.attachment_count, 2)
        copy = self.root / "kopie.sqlite3"
        copy.write_bytes(
            read_zip(backup.path, self.key)["databaze.sqlite3"]
        )
        self.assertEqual(
            self.query("SELECT first_name FROM people_person", copy),
            [("Anna",)],
        )

    def test_committed_data_still_in_wal_are_included(self) -> None:
        self.execute("PRAGMA journal_mode=WAL")
        with closing(sqlite3.connect(self.paths.database)) as writer:
            writer.execute("UPDATE people_person SET first_name='Z WALu'")
            writer.commit()
            self.assertGreater(
                Path(f"{self.paths.database}-wal").stat().st_size, 0
            )
            backup = self.create()
        copy = self.root / "kopie.sqlite3"
        copy.write_bytes(
            read_zip(backup.path, self.key)["databaze.sqlite3"]
        )
        self.assertEqual(
            self.query("SELECT first_name FROM people_person", copy),
            [("Z WALu",)],
        )

    def test_attachment_vanished_once_is_retried(self) -> None:
        blob = self.blob("foto.png")
        hidden = blob.with_suffix(".pryc")
        blob.rename(hidden)
        original = archive_module._copy_database
        calls = []

        def copy(*args):
            calls.append(args)
            if len(calls) == 2:
                hidden.rename(blob)
            return original(*args)

        with patch.object(archive_module, "_copy_database", copy):
            self.create()
        self.assertEqual(len(calls), 2)

    def test_missing_attachment_fails_and_leaves_nothing(self) -> None:
        self.blob(PRIVATE_NAME).unlink()
        error = self.assert_fails("attachment_missing")
        self.assertIn(
            f"č. {self.attachments[PRIVATE_NAME].pk}", str(error)
        )
        self.assertEqual(self.nas_files(), [])

    def test_damaged_source_attachment_fails(self) -> None:
        blob = self.blob("foto.png")
        content = bytearray(blob.read_bytes())
        content[-1] ^= 1
        blob.write_bytes(content)
        self.assert_fails("attachment_damaged")
        self.assertEqual(self.nas_files(), [])

    def test_attachment_not_available_may_be_absent(self) -> None:
        self.blob("foto.png").unlink()
        self.execute(
            "UPDATE materials_attachment SET file_status='missing' "
            f"WHERE id={self.attachments['foto.png'].pk}"
        )
        self.assertEqual(self.create().manifest.attachment_count, 1)

    def test_target_without_marker_or_missing(self) -> None:
        (self.nas / MARKER_NAME).unlink()
        self.assert_fails("marker_missing")
        self.assertEqual(self.nas_files(), [])
        shutil.rmtree(self.nas)
        self.assert_fails("target_unavailable")
        self.assertFalse(self.nas.exists())
        self.assert_fails(
            "target_not_configured",
            lambda: create_backup(target=None, paths=self.paths),
        )

    def test_low_space(self) -> None:
        with patch(
            "backups.common.shutil.disk_usage",
            return_value=SimpleNamespace(free=1024),
        ):
            self.assert_fails("low_space")
        self.assertEqual(self.nas_files(), [])

    def test_disk_full_while_writing(self) -> None:
        with patch.object(
            archive_module,
            "flush_to_disk",
            side_effect=OSError(28, "No space", str(self.blob(PRIVATE_NAME))),
        ):
            self.assert_fails("low_space")
        self.assertEqual(self.nas_files(), [])

    def test_missing_database_is_not_created(self) -> None:
        self.paths.database.unlink()
        self.assert_fails("database_missing")
        self.assertFalse(self.paths.database.exists())

    def test_running_backup_blocks_another_one(self) -> None:
        with backup_lock(self.paths.work):
            self.assert_fails("already_running")
        self.create()

    def test_lock_of_a_crashed_process_does_not_block(self) -> None:
        # ``os._exit`` skončí bez úklidu, stejně jako zabitý proces.
        code = (
            "import os, sys; from pathlib import Path;"
            "from backups.common import backup_lock\n"
            "with backup_lock(Path(sys.argv[1])):\n"
            "    print('zamceno', flush=True)\n"
            "    sys.stdin.readline(); os._exit(9)"
        )
        process = subprocess.Popen(
            [sys.executable, "-c", code, str(self.paths.work)],
            cwd=settings.BASE_DIR,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        try:
            self.assertEqual(process.stdout.readline().strip(), b"zamceno")
            self.assert_fails("already_running")
        finally:
            process.communicate(b"konec\n", timeout=30)
        self.assertEqual(process.returncode, 9)
        self.assertTrue((self.paths.work / "zaloha.lock").exists())
        # Windows zámek mrtvého procesu uvolní s malým zpožděním.
        deadline = time.monotonic() + 5
        while (
            backup_is_running(self.paths.work) and time.monotonic() < deadline
        ):
            time.sleep(0.05)
        self.create()

    def test_unverified_backup_never_gets_a_valid_name(self) -> None:
        original = archive_module._write_archive

        def damage(*, handle, **kwargs):
            original(handle=handle, **kwargs)
            handle.seek(200)
            handle.write(b"\xff\x00\xff")

        with patch.object(archive_module, "_write_archive", damage):
            self.assert_fails("backup_damaged")
        self.assertEqual(self.nas_files(), [])

    def test_leftovers_are_cleaned_but_backups_stay(self) -> None:
        self.paths.work.mkdir()
        (self.paths.work / ".stemma-zbytek").mkdir()
        old = self.nas / ".stemma-2020-01-01_000000.zip.cast"
        fresh = self.nas / ".stemma-2020-01-02_000000.zip.cast"
        backup = self.nas / "stemma-2020-01-01_000000.zip"
        for path in (old, fresh, backup):
            path.write_bytes(b"x")
        for path in (old, backup):
            os.utime(path, (time.time() - 3 * 86400,) * 2)
        self.create()
        self.assertFalse((self.paths.work / ".stemma-zbytek").exists())
        self.assertFalse(old.exists())
        self.assertTrue(fresh.exists())
        self.assertTrue(backup.exists())

    def test_two_backups_in_one_second_do_not_overwrite(self) -> None:
        self.assertNotEqual(self.create().name, self.create().name)
        self.assertEqual(len(self.nas_files()), 2)

    def test_download_needs_no_marker_and_is_open(self) -> None:
        backup, handle = create_download(paths=self.paths)
        with handle:
            self.assertEqual(handle.read(), backup.path.read_bytes())
        self.assertEqual(self.nas_files(), [])


class VerifyBackupTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.backup = create_backup(target=self.nas, paths=self.paths)
        self.changed = self.root / "zmenena.zip"

    def verify(self, path: Path):
        return verify_backup(path, work=self.paths.work)

    def assert_rejected(self, code: str, change) -> None:
        self.changed.unlink(missing_ok=True)
        rewrite_zip(self.backup.path, self.changed, change, self.key)
        with self.assertRaises(BackupError) as caught:
            self.verify(self.changed)
        self.assertEqual(caught.exception.code, code)

    def blob_name(self, content) -> str:
        return next(name for name in content if name.startswith("prilohy/"))

    def test_untouched_copy_is_valid(self) -> None:
        rewrite_zip(
            self.backup.path, self.changed, lambda content: None, self.key
        )
        self.assertEqual(self.verify(self.changed).manifest.attachment_count, 2)

    def test_not_a_zip_truncated_and_flipped_byte(self) -> None:
        data = self.backup.path.read_bytes()
        with pyzipper.AESZipFile(self.backup.path) as archive:
            entry = archive.infolist()[1]
        # Za hlavičkou, názvem a šifrovací hlavičkou, uvnitř obsahu.
        position = entry.header_offset + 30 + len(entry.filename) + 60
        for damaged in (
            b"",
            b"neni to zip",
            data[: len(data) // 2],
            data[:position] + bytes([data[position] ^ 1]) + data[position + 1 :],
        ):
            with self.subTest(size=len(damaged)):
                self.changed.write_bytes(damaged)
                with self.assertRaises(BackupError) as caught:
                    self.verify(self.changed)
                self.assertEqual(caught.exception.code, "backup_damaged")

    def test_changed_attachment_with_valid_crc(self) -> None:
        def change(content):
            name = self.blob_name(content)
            content[name] = content[name][:-1] + b"?"

        self.assert_rejected("backup_damaged", change)

    def test_missing_attachment(self) -> None:
        self.assert_rejected(
            "backup_damaged",
            lambda content: content.pop(self.blob_name(content)),
        )

        def drop_everywhere(content):
            name = self.blob_name(content)
            del content[name]
            change_manifest(
                content,
                lambda manifest: manifest.update(
                    files=[
                        item
                        for item in manifest["files"]
                        if item["path"] != name
                    ]
                ),
            )

        self.assert_rejected("attachment_mismatch", drop_everywhere)

    def test_unexpected_paths_and_entries(self) -> None:
        key = "ab" + "0" * 62
        for name in (
            "../unik.txt",
            "/etc/unik",
            "C:/unik",
            "prilohy/../../unik",
            f"prilohy/vaults/1/cd/{key}",
            f"prilohy/vaults/01/ab/{key}",
            f"prilohy/vaults/1/ab/{key}\n",
            f"prilohy/vaults/999/ab/{key}",
            "navic.txt",
        ):
            with self.subTest(name=name):
                self.assert_rejected(
                    "backup_damaged",
                    lambda content: content.update({name: b"x"}),
                )

    def test_compressed_bomb_is_rejected_before_reading(self) -> None:
        write_zip(
            self.changed,
            {"soupis.json": b"{}", "databaze.sqlite3": b"\0" * 50_000_000},
            self.key,
            pyzipper.ZIP_DEFLATED,
        )
        with patch.object(archive_module, "_read_manifest") as read:
            with self.assertRaises(BackupError) as caught:
                self.verify(self.changed)
        self.assertEqual(caught.exception.code, "backup_damaged")
        read.assert_not_called()

    def test_malformed_manifest(self) -> None:
        for data in (b"", b"[]", b"{}", b"\xff", b"[" * 100_000):
            with self.subTest(data=data[:5]):
                self.assert_rejected(
                    "backup_damaged",
                    lambda content: content.update({"soupis.json": data}),
                )
        for change in (
            {"format": "jine"},
            {"format_version": "2"},
            {"format_version": 1},
            {"created_at": "2026-01-01"},
            {"migrations": []},
            {"migrations": {"people": ["0001_initial"]}},
            {"files": []},
        ):
            with self.subTest(change=change):
                self.assert_rejected(
                    "backup_damaged",
                    lambda content: change_manifest(
                        content, lambda manifest: manifest.update(change)
                    ),
                )

    def test_newer_format(self) -> None:
        self.assert_rejected(
            "backup_newer",
            lambda content: change_manifest(
                content, lambda manifest: manifest.update(format_version=3)
            ),
        )

    def test_broken_foreign_key_in_source_database(self) -> None:
        self.execute("DELETE FROM materials_vault")
        with self.assertRaises(BackupError) as caught:
            create_backup(target=self.nas, paths=self.paths)
        self.assertEqual(caught.exception.code, "database_damaged")
        self.assertEqual(self.nas_files(), [self.backup.name])


class PrepareTargetTests(BackupTestCase):
    def test_same_disk_needs_an_explicit_switch(self) -> None:
        folder = self.root / "cil"
        with self.assertRaises(BackupError) as caught:
            prepare_target(folder, paths=self.paths)
        self.assertEqual(caught.exception.code, "target_unavailable")
        folder.mkdir()
        with self.assertRaises(BackupError) as caught:
            prepare_target(folder, paths=self.paths)
        self.assertEqual(caught.exception.code, "target_on_data_disk")
        self.assertEqual(list(folder.iterdir()), [])
        prepare_target(folder, local_disk=True, paths=self.paths)
        create_backup(target=folder, paths=self.paths)

    def test_other_disk_is_accepted_repeatedly(self) -> None:
        folder = self.root / "cil"
        folder.mkdir()
        with patch("backups.targets.same_device", return_value=False):
            for _ in range(2):
                marker = prepare_target(folder, paths=self.paths)
        self.assertEqual(marker.name, MARKER_NAME)


class BackupCommandTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch(
            "backups.common.DataPaths.from_settings", return_value=self.paths
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_command(self, *args, **options) -> str:
        output = StringIO()
        call_command(*args, stdout=output, stderr=output, **options)
        return output.getvalue()

    def test_create_and_verify_do_not_reveal_attachment_names(self) -> None:
        with self.assertNoLogs():
            output = self.run_command("create_backup", target=self.nas)
            backup = self.nas / self.nas_files()[0]
            output += self.run_command("verify_backup", str(backup))
        self.assertIn("hotová a ověřená", output)
        self.assertIn("Záloha je v pořádku", output)
        for attachment in self.attachments.values():
            self.assertNotIn(attachment.original_filename, output)
            self.assertNotIn(attachment.storage_key, output)

    def test_failure_is_a_plain_command_error(self) -> None:
        (self.nas / MARKER_NAME).unlink()
        with self.assertRaisesMessage(CommandError, MARKER_NAME):
            self.run_command("create_backup", target=self.nas)
        with self.assertRaisesMessage(CommandError, "neexistuje"):
            self.run_command("verify_backup", str(self.root / "nic.zip"))

    def test_prepare_target_command(self) -> None:
        folder = self.root / "cil"
        folder.mkdir()
        with self.assertRaisesMessage(CommandError, "--local-disk"):
            self.run_command("prepare_backup_target", str(folder))
        self.run_command(
            "prepare_backup_target", str(folder), local_disk=True
        )
        self.assertTrue((folder / MARKER_NAME).is_file())
