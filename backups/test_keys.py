import hashlib
import logging
import os
import secrets
import shutil
import struct
import zipfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pyzipper
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from .archive import create_backup, create_download, verify_backup
from .common import MARKER_NAME, BackupError, DataPaths
from .keys import create_key, load_key, parse_key
from .restore import restore_backup
from .testing import PRIVATE_NAME, BackupTestCase, read_zip, tree, write_zip

OTHER_KEY = parse_key("0" * 51 + "1")


class KeyTextTests(SimpleTestCase):
    def test_retyped_key_is_the_same_password(self) -> None:
        key = parse_key("1" + "0" * 50 + "Z")
        self.assertEqual(key.text, "1000-" + "0000-" * 11 + "000Z")
        for text in (
            key.text.lower(),
            key.text.replace("-", " "),
            key.text.replace("-", "–"),
            f"\n {key.text}\r\n",
            key.text.replace("0", "O").replace("1", "l"),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_key(text), key)

    def test_malformed_key_is_refused_without_repeating_it(self) -> None:
        for text in ("", "ABCD", "0" * 51, "0" * 53, "0" * 51 + "U", "Z" * 52):
            with self.subTest(text=text):
                with self.assertRaises(BackupError) as caught:
                    parse_key(text)
                self.assertEqual(caught.exception.code, "key_format")
                if text:
                    self.assertNotIn(text, str(caught.exception))

    def test_repr_hides_the_key(self) -> None:
        self.assertNotIn("0000", repr(OTHER_KEY))


class KeyFileTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.file = self.root / "data" / "zaloha.klic"

    def test_file_holds_the_key_and_is_private(self) -> None:
        self.assertRegex(
            self.key.text, r"^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){12}$"
        )
        self.assertEqual(self.file.read_bytes(), self.key.password + b"\n")
        self.assertEqual(load_key(), self.key)
        if os.name != "nt":
            self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

    def test_every_key_is_random_and_the_first_is_never_replaced(self) -> None:
        with self.assertRaises(BackupError) as caught:
            create_key()
        self.assertEqual(caught.exception.code, "key_exists")
        self.assertEqual(load_key(), self.key)
        self.file.write_bytes(b"")
        with self.assertRaises(BackupError):
            create_key()
        self.assertEqual(self.file.read_bytes(), b"")
        self.file.unlink()
        self.assertNotEqual(create_key(), self.key)

    def test_unfinished_write_leaves_no_file(self) -> None:
        self.file.unlink()
        with patch("backups.keys.flush_to_disk", side_effect=OSError(28, "x")):
            with self.assertRaises(BackupError) as caught:
                create_key()
        self.assertEqual(caught.exception.code, "low_space")
        self.assertFalse(self.file.exists())

    def test_missing_or_damaged_key_stops_the_backup(self) -> None:
        for content, code in (
            (None, "key_missing"),
            (b"", "key_invalid"),
            (b"\xff\xfe", "key_invalid"),
            (self.key.password[:-1], "key_invalid"),
        ):
            if content is None:
                self.file.unlink()
            else:
                self.file.write_bytes(content)
            for action in (
                lambda: create_backup(target=self.nas, paths=self.paths),
                lambda: create_download(paths=self.paths),
            ):
                with self.subTest(content=content):
                    with self.assertRaises(BackupError) as caught:
                        action()
                    self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.nas_files(), [])
        self.assertFalse(self.paths.work.exists())


class EncryptionTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.backup = create_backup(target=self.nas, paths=self.paths)
        self.changed = self.root / "zmenena.zip"

    def assert_rejected(self, code: str, path: Path, key=None) -> None:
        with self.assertRaises(BackupError) as caught:
            verify_backup(path, work=self.paths.work, key=key)
        self.assertEqual(caught.exception.code, code)

    def test_no_entry_is_stored_in_plain(self) -> None:
        backup, handle = create_download(paths=self.paths)
        with handle:
            files = [self.backup.path.read_bytes(), handle.read()]
        for data in files:
            for plain in (
                *self.contents.values(),
                b"SQLite format 3",
                b"format_version",
                "Nováková".encode(),
            ):
                self.assertNotIn(plain, data)
        # Nezávisle na použité knihovně: hlavičky čte modul zipfile.
        for path in (self.backup.path, backup.path):
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                self.assertEqual(len(entries), 4)
                for info in entries:
                    self.assertTrue(info.flag_bits & 1)
                    self.assertEqual(info.compress_type, 99)
                    self.assertEqual(info.CRC, 0)
                    self.assertIn(
                        struct.pack("<HHH2sBH", 0x9901, 7, 2, b"AE", 3, 0),
                        info.extra,
                    )

    def test_plain_zip_is_refused(self) -> None:
        content = read_zip(self.backup.path, self.key)
        with zipfile.ZipFile(self.changed, "w") as archive:
            for name, data in content.items():
                archive.writestr(name, data)
        self.assert_rejected("backup_not_encrypted", self.changed)

    def test_single_plain_entry_is_refused(self) -> None:
        content = read_zip(self.backup.path, self.key)
        database = content.pop("databaze.sqlite3")
        write_zip(self.changed, content, self.key)
        with zipfile.ZipFile(self.changed, "a") as archive:
            archive.writestr("databaze.sqlite3", database)
        self.assert_rejected("backup_not_encrypted", self.changed)

    def test_weaker_encryption_is_refused(self) -> None:
        content = read_zip(self.backup.path, self.key)
        for options in (
            {"nbits": 128},
            {"nbits": 192},
            {"force_wz_aes_version": 1},
        ):
            with self.subTest(options=options):
                write_zip(self.changed, content, self.key, **options)
                self.assert_rejected("backup_damaged", self.changed)

    def test_wrong_key_differs_from_damage(self) -> None:
        self.assert_rejected("wrong_key", self.backup.path, OTHER_KEY)

    def test_changed_byte_anywhere_is_found(self) -> None:
        data = self.backup.path.read_bytes()
        with pyzipper.AESZipFile(self.backup.path) as archive:
            entries = archive.infolist()
        for info in entries:
            name, extra = struct.unpack_from(
                "<HH", data, info.header_offset + 26
            )
            start = info.header_offset + 30 + name + extra
            for place, offset in {
                "sůl": 0,
                "ověření hesla": 16,
                "obsah": 18,
                "kontrolní kód": info.compress_size - 1,
            }.items():
                with self.subTest(entry=info.filename[:12], place=place):
                    damaged = bytearray(data)
                    damaged[start + offset] ^= 1
                    self.changed.write_bytes(damaged)
                    self.assert_rejected("backup_damaged", self.changed)

    def test_damaged_directory_never_escapes_as_another_error(self) -> None:
        data = self.backup.path.read_bytes()
        directory = data.index(b"PK\x01\x02")
        for position in range(directory, len(data)):
            damaged = bytearray(data)
            damaged[position] ^= 0xFF
            self.changed.write_bytes(damaged)
            try:
                verify_backup(self.changed, work=self.paths.work)
            except BackupError:
                pass

    def test_circle_with_a_retyped_key_on_a_clean_machine(self) -> None:
        clean = self.root / "cisty"
        paths = DataPaths(
            database=clean / "db.sqlite3",
            attachments=clean / "attachments",
            work=clean / "pracovni",
        )
        key_file = clean / "zaloha.klic"
        command = ("restore_backup", str(self.backup.path))
        output = StringIO()
        with (
            override_settings(
                BACKUP_KEY_FILE=key_file, BACKUP_WORK_DIR=paths.work
            ),
            patch("backups.common.DataPaths.from_settings", return_value=paths),
        ):
            with self.assertRaisesMessage(CommandError, "--ask-key"):
                call_command(*command)
            with patch("backups.keys.getpass", return_value=OTHER_KEY.text):
                with self.assertRaisesMessage(CommandError, "nepatří"):
                    call_command(*command, "--ask-key")
            self.assertFalse(paths.database.exists())
            with patch(
                "backups.keys.getpass", return_value=self.key.text.lower()
            ):
                call_command(
                    "verify_backup", *command[1:], "--ask-key", stdout=output
                )
                call_command(*command, "--ask-key", stdout=output)
        self.assertEqual(tree(paths.attachments), tree(self.paths.attachments))
        self.assertEqual(
            self.query("SELECT first_name FROM people_person", paths.database),
            [("Anna",)],
        )
        self.assertFalse(key_file.exists())

    def test_attachment_over_25_mb(self) -> None:
        content = secrets.token_bytes(1024) * (26 * 1024) + b"konec"
        self.assertGreater(len(content), 25 * 1024 * 1024)
        self.blob(PRIVATE_NAME).write_bytes(content)
        self.execute(
            f"UPDATE materials_attachment SET size_bytes={len(content)}, "
            f"sha256='{hashlib.sha256(content).hexdigest()}' "
            f"WHERE id={self.attachments[PRIVATE_NAME].pk}"
        )
        backup = create_backup(target=self.nas, paths=self.paths)
        paths = DataPaths(
            database=self.root / "nova" / "db.sqlite3",
            attachments=self.root / "nova" / "attachments",
            work=self.root / "nova-pracovni",
        )
        restore_backup(backup.path, paths=paths)
        self.assertTrue(
            self.blob(PRIVATE_NAME, paths.attachments).read_bytes() == content
        )


class KeyCommandTests(BackupTestCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch(
            "backups.common.DataPaths.from_settings", return_value=self.paths
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_command(self, *args, typed: str | BaseException = "") -> str:
        """Vrať celý výstup příkazu včetně textu chyby."""

        output = StringIO()
        with patch(
            "backups.keys.getpass",
            side_effect=[typed],
        ):
            try:
                call_command(*args, stdout=output, stderr=output)
            except CommandError as error:
                output.write(f"CHYBA: {error}")
        return output.getvalue()

    def test_key_is_printed_once(self) -> None:
        self.assertNotIn(self.key.text, self.run_command("create_backup_key"))
        (self.root / "data" / "zaloha.klic").unlink()
        output = self.run_command("create_backup_key")
        self.assertEqual(output.count(load_key().text), 1)
        self.assertIn("mimo Funbox i NAS", output)
        again = self.run_command("create_backup_key")
        self.assertIn("už existuje", again)
        self.assertNotIn(load_key().text, again)

    def test_retyped_key_is_compared(self) -> None:
        for typed, text in (
            (self.key.text.lower(), "souhlasí"),
            (OTHER_KEY.text, "CHYBA: Klíč nesouhlasí"),
            ("abc", "CHYBA: Klíč není zapsaný správně"),
            (EOFError(), "CHYBA: Klíč nebyl zadán"),
            (KeyboardInterrupt(), "CHYBA: Klíč nebyl zadán"),
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.run_command("check_backup_key", typed=typed))

    def test_missing_file_is_reported_before_typing_the_key(self) -> None:
        output = self.run_command(
            "verify_backup", "nic.zip", "--ask-key", typed=AssertionError()
        )
        self.assertIn("Soubor zálohy neexistuje", output)

    def test_key_is_in_no_other_output(self) -> None:
        superuser = get_user_model().objects.create_superuser(
            username="majitel", password="Heslo-Majitele-481"
        )
        self.client.force_login(superuser)
        post = {"password": "Heslo-Majitele-481"}
        key = self.key.text
        with self.assertLogs(level=logging.DEBUG) as logs:
            logging.getLogger("test").warning("aspoň jeden záznam")
            text = self.run_command("create_backup")
            path = str(self.nas / self.nas_files()[0])
            for args, typed in (
                (("check_backup_key",), key),
                (("check_backup_key",), key[:-1]),
                (("verify_backup", path), ""),
                (("verify_backup", path, "--ask-key"), key),
                (("restore_backup", path), ""),
                (
                    ("restore_backup", path, "--replace-existing", "--ask-key"),
                    key,
                ),
            ):
                text += self.run_command(*args, typed=typed)
            for response in (
                self.client.post("/zalohy/nas/", follow=True),
                self.client.post("/zalohy/stahnout/", post),
                self.client.get("/zalohy/"),
                self.client.get("/"),
            ):
                text += str(response.headers)
                text += b"".join(response).decode("latin-1")
            key_file = self.root / "data" / "zaloha.klic"
            shutil.move(key_file, self.root / "odlozeno")
            for response in (
                self.client.post("/zalohy/nas/"),
                self.client.post("/zalohy/stahnout/", post),
            ):
                self.assertContains(
                    response, "create_backup_key", status_code=409
                )
        for path in (self.root / "data").rglob("*"):
            if path.is_file():
                text += path.read_bytes().decode("latin-1")
        text += " ".join(logs.output)
        self.assertIn("hotová a ověřená", text)
        self.assertNotIn(key, text)
        self.assertNotIn(key.replace("-", ""), text)
        self.assertTrue((self.nas / MARKER_NAME).exists())

    def test_key_cannot_be_passed_as_an_argument(self) -> None:
        for name in ("check_backup_key", "create_backup_key"):
            with self.assertRaises(CommandError):
                call_command(name, self.key.text)
