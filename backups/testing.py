"""Sdílený základ testů záloh. Vše běží jen v dočasných složkách."""

import json
import shutil
import sqlite3
import tempfile
from contextlib import closing
from io import BytesIO
from pathlib import Path

import pyzipper
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, override_settings
from PIL import Image

from materials.choices import AttachmentPrivacyStatus
from materials.models import Attachment, AttachmentCategory
from materials.upload_services import AttachmentUploadInput, upload_attachment
from people.models import Person

from .common import MARKER_NAME, DataPaths
from .keys import BackupKey, create_key

PRIVATE_NAME = "tajna-zavet-babicky.png"


def png(color: str) -> bytes:
    stream = BytesIO()
    Image.new("RGB", (4, 4), color).save(stream, "PNG")
    return stream.getvalue()


def tree(folder: Path) -> dict[str, bytes]:
    """Obsah složky pro porovnání před a po."""

    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def read_zip(source, key: BackupKey) -> dict[str, bytes]:
    with pyzipper.AESZipFile(source) as archive:
        archive.setpassword(key.password)
        return {name: archive.read(name) for name in archive.namelist()}


def write_zip(
    destination: Path,
    content: dict[str, bytes],
    key: BackupKey,
    compression: int = pyzipper.ZIP_STORED,
    **encryption,
) -> Path:
    with pyzipper.AESZipFile(
        destination,
        "w",
        compression,
        encryption=pyzipper.WZ_AES,
        encryption_kwargs=encryption,
    ) as archive:
        archive.setpassword(key.password)
        for name, data in content.items():
            archive.writestr(name, data)
    return destination


def rewrite_zip(
    source: Path, destination: Path, change, key: BackupKey
) -> Path:
    """Přepiš archiv; ``change`` dostane slovník název → obsah."""

    content = read_zip(source, key)
    change(content)
    return write_zip(destination, content, key)


def change_manifest(content: dict[str, bytes], change) -> None:
    manifest = json.loads(content["soupis.json"])
    change(manifest)
    content["soupis.json"] = json.dumps(manifest).encode()


class BackupTestCase(TestCase):
    """Data s veřejnou a soukromou přílohou uložená do souborové databáze."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="stemma-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.paths = DataPaths(
            database=self.root / "data" / "db.sqlite3",
            attachments=self.root / "data" / "attachments",
            work=self.root / "data" / "pracovni",
        )
        self.paths.attachments.mkdir(parents=True)
        self.nas = self.root / "nas"
        self.nas.mkdir()
        (self.nas / MARKER_NAME).touch()
        overrides = override_settings(
            PROTECTED_ATTACHMENTS_ROOT=self.paths.attachments,
            BACKUP_WORK_DIR=self.paths.work,
            BACKUP_TARGET_DIR=self.nas,
            BACKUP_KEY_FILE=self.root / "data" / "zaloha.klic",
            APP_COMMIT="abc1234",
        )
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.key = create_key()

        self.owner = get_user_model().objects.create_user(username="babicka")
        self.person = Person.objects.create(
            first_name="Anna", last_name="Nováková"
        )
        self.category = AttachmentCategory.objects.create(
            code="backup-test", name="Zkouška"
        )
        self.contents = {
            "foto.png": png("red"),
            PRIVATE_NAME: png("blue"),
        }
        self.attachments = {
            name: self.upload(name, content)
            for name, content in self.contents.items()
        }
        self.save_database()

    def upload(self, name: str, content: bytes) -> Attachment:
        return upload_attachment(
            actor=self.owner,
            data=AttachmentUploadInput(
                category=self.category,
                original_filename=name,
                declared_mime_type="image/png",
                privacy_status=(
                    AttachmentPrivacyStatus.PRIVATE
                    if name == PRIVATE_NAME
                    else AttachmentPrivacyStatus.STANDARD
                ),
            ),
            stream=BytesIO(content),
        )

    def save_database(self) -> None:
        connection.ensure_connection()
        self.paths.database.write_bytes(connection.connection.serialize())

    def blob(self, name: str, root: Path | None = None) -> Path:
        attachment = self.attachments[name]
        key = attachment.storage_key
        return (
            (root or self.paths.attachments)
            / "vaults"
            / str(attachment.vault_id)
            / key[:2]
            / key
        )

    def query(self, sql: str, database: Path | None = None) -> list[tuple]:
        with closing(
            sqlite3.connect(database or self.paths.database)
        ) as handle:
            return handle.execute(sql).fetchall()

    def execute(self, sql: str) -> None:
        with closing(sqlite3.connect(self.paths.database)) as handle:
            with handle:
                handle.execute(sql)

    def nas_files(self) -> list[str]:
        return sorted(
            path.name for path in self.nas.iterdir() if path.name != MARKER_NAME
        )
