import re
import subprocess
from pathlib import Path
from unittest import skipUnless

from django.conf import settings
from django.test import SimpleTestCase

ROOT = Path(settings.BASE_DIR)


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


@skipUnless((ROOT / "compose.yaml").exists(), "Obraz soubory nasazení nemá.")
class DeploymentFileTests(SimpleTestCase):
    def test_compose_variables_are_documented_without_secrets(self) -> None:
        example = dict(
            line.split("=", 1)
            for line in read(".env.example").splitlines()
            if line and not line.startswith("#")
        )
        used = set(re.findall(r"\$\{(STEMMA_\w+)", read("compose.yaml")))
        # Commit doplňuje nasadit.sh, do .env nepatří.
        self.assertEqual(used - {"STEMMA_COMMIT"}, set(example))
        self.assertEqual(example["STEMMA_SECRET_KEY"], "")
        self.assertEqual(example["STEMMA_ALLOWED_HOSTS"], "")
        self.assertEqual(example["STEMMA_PORT"], "8095")

    def test_nas_is_propagated_and_runs_without_root(self) -> None:
        compose = read("compose.yaml")
        self.assertIn("propagation: rslave", compose)
        self.assertIn("restart: unless-stopped", compose)
        self.assertIn("max-size:", compose)
        self.assertIn("/stav/", compose)
        self.assertRegex(read("Dockerfile"), r"(?m)^USER 1000:1000$")

    def test_private_files_stay_out_of_the_image(self) -> None:
        ignored = read(".dockerignore").splitlines()
        for name in (
            ".git",
            ".env",
            ".env.*",
            "**/*.klic",
            "**/*.sqlite3*",
            "private_data",
            "config/settings_local.py",
        ):
            self.assertIn(name, ignored)

    def test_request_limit_allows_long_backups(self) -> None:
        values: dict[str, object] = {}
        exec(read("gunicorn.conf.py"), values)
        self.assertGreaterEqual(values["timeout"], 3600)
        self.assertEqual(values["worker_class"], "gthread")

    def test_script_checks_the_key_before_any_change(self) -> None:
        script = read("nasadit.sh")
        self.assertIn("create_backup_key", script)
        check = script.split("zkontroluj() {")[1].split("\n}\n")[0]
        self.assertIn("zkontroluj_klic", check)
        main = script.split("main() {")[1]
        self.assertLess(main.index("zkontroluj\n"), main.index("zalohuj\n"))
        self.assertLess(main.index("zalohuj\n"), main.index("nasad\n"))

    def test_script_has_unix_line_endings(self) -> None:
        self.assertNotIn(b"\r", (ROOT / "nasadit.sh").read_bytes())
        self.assertIn("*.sh text eol=lf", read(".gitattributes"))

    @skipUnless((ROOT / ".git").exists(), "Není to pracovní kopie gitu.")
    def test_script_is_executable_in_git(self) -> None:
        result = subprocess.run(
            ["git", "ls-files", "--stage", "nasadit.sh"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertTrue(result.stdout.startswith("100755"), result.stdout)
