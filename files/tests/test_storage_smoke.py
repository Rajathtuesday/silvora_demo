"""storage_smoke_test: the check for a real test bucket never touches the
live bucket, runs every gateway call the uploads use, and cleans up."""

import os
from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from files.management.commands.storage_smoke_test import run_checks
from files.services.local_storage_gateway import StorageGateway as LocalGateway

LIVE_LOOKING = dict(R2_ACCOUNT_ID="acct", R2_BUCKET_NAME="silvora-files",
                    R2_ACCESS_KEY_ID="k", R2_SECRET_ACCESS_KEY="s",
                    R2_ENDPOINT="https://acct.r2.cloudflarestorage.com")


def smoke_dirs():
    root = os.path.join(settings.BASE_DIR, "local_r2_storage", "smoke")
    return set(os.listdir(root)) if os.path.isdir(root) else set()


class StorageSmokeTest(SimpleTestCase):
    def test_every_check_passes_on_the_local_gateway_and_nothing_is_left(self):
        before = smoke_dirs()
        out = StringIO()
        call_command("storage_smoke_test", "--local", stdout=out)
        self.assertIn("All 8 storage checks passed on local disk.", out.getvalue())
        self.assertNotIn("FAIL", out.getvalue())
        self.assertEqual(smoke_dirs(), before)

    @override_settings(**LIVE_LOOKING)
    def test_a_bucket_without_test_in_its_name_is_refused_before_any_call(self):
        with mock.patch("boto3.client") as client:
            with self.assertRaisesMessage(CommandError, 'Refusing bucket "silvora-files"'):
                call_command("storage_smoke_test", stdout=StringIO())
        client.assert_not_called()

    @override_settings(R2_ACCOUNT_ID=None, R2_BUCKET_NAME=None)
    def test_no_r2_settings_says_so(self):
        with self.assertRaisesMessage(CommandError, "R2 is not configured"):
            call_command("storage_smoke_test", stdout=StringIO())

    @override_settings(**dict(LIVE_LOOKING, R2_BUCKET_NAME="silvora-TEST"))
    def test_a_test_bucket_goes_through_the_r2_adapter(self):
        local = LocalGateway()
        with mock.patch("files.services.r2_storage_adapter.R2StorageGateway", return_value=local) as r2:
            out = StringIO()
            call_command("storage_smoke_test", stdout=out)
        r2.assert_called_once()
        self.assertIn('passed on bucket "silvora-TEST"', out.getvalue())

    def test_a_gateway_that_returns_wrong_bytes_fails_and_still_cleans_up(self):
        class Corrupting(LocalGateway):
            def download_bytes(self, key):
                return b"not what was stored"

        before = smoke_dirs()
        with mock.patch("files.services.local_storage_gateway.StorageGateway", Corrupting):
            out = StringIO()
            with self.assertRaisesMessage(CommandError, "download gives back the same bytes"):
                call_command("storage_smoke_test", "--local", stdout=out)
        self.assertIn("FAIL  download gives back the same bytes", out.getvalue())
        self.assertEqual(smoke_dirs(), before)

    def test_the_checks_cover_every_gateway_call(self):
        gateway = mock.Mock(wraps=LocalGateway())
        run_checks(gateway, "smoke/coverage")
        called = {c[0] for c in gateway.method_calls}
        self.assertEqual(called, {
            "upload_bytes", "download_bytes", "exists", "list_chunks",
            "list_chunk_objects", "calculate_total_chunk_size", "delete_recursive",
        })
