"""`manage.py test` never touches the real R2 bucket.

Before 17 Dec 2026 a local `.env` with the R2 keys filled in would have sent
every test upload into the live bucket: the gateway picks R2 whenever
R2_ACCOUNT_ID is set.
The check runs in a fresh Python so the settings load the way
`manage.py test` loads them, with R2 keys present in the environment.
"""

import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parent.parent

PROBE = """
import sys
sys.argv = ["manage.py", "test"]
import django
django.setup()
from django.conf import settings
from files.services.storage_gateway import StorageGateway
print(settings.R2_ACCOUNT_ID, settings.R2_BUCKET_NAME, StorageGateway.__module__)
"""


class TestsUseLocalStorageTest(SimpleTestCase):
    def test_a_test_run_ignores_r2_keys_in_the_environment(self):
        env = dict(
            os.environ,
            DJANGO_SETTINGS_MODULE="silvora_backend.settings",
            R2_ACCOUNT_ID="real-account",
            R2_BUCKET_NAME="real-bucket",
            R2_ACCESS_KEY_ID="real-key",
            R2_SECRET_ACCESS_KEY="real-secret",
        )
        done = subprocess.run(
            [sys.executable, "-c", PROBE],
            cwd=BASE_DIR, env=env, capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertEqual(
            done.stdout.split(),
            ["None", "None", "files.services.local_storage_gateway"],
        )
