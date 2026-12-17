"""Checks the R2 storage adapter end to end against a real TEST bucket.

Run it before deploying a boto3 upgrade, with the test bucket's keys in the
environment (never the live bucket's):

    R2_ACCOUNT_ID=... R2_BUCKET_NAME=silvora-test R2_ACCESS_KEY_ID=... \
    R2_SECRET_ACCESS_KEY=... python manage.py storage_smoke_test

It refuses any bucket whose name does not contain "test", so it can't write
into the live bucket by mistake. Everything it writes sits under
smoke/<random>/ and is deleted at the end, pass or fail.

`--local` runs the same checks on the local disk gateway.
"""

import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

# One full 2 MB chunk like the app sends, one short last chunk, one tiny one.
CHUNK_SIZES = (2 * 1024 * 1024, 1024, 10)


def run_checks(gateway, prefix):
    """Every gateway call the upload and download paths make, in order.
    Returns a list of (check, passed, detail)."""
    results = []

    def check(name, passed, detail=""):
        results.append((name, bool(passed), detail))

    chunks = {i: secrets.token_bytes(size) for i, size in enumerate(CHUNK_SIZES)}
    manifest_key = f"{prefix}/manifest.bin"
    manifest = secrets.token_bytes(64)

    for i, data in chunks.items():
        gateway.upload_bytes(data, f"{prefix}/chunks/chunk_{i}.bin")
    gateway.upload_bytes(manifest, manifest_key)
    check("upload 3 chunks and a manifest", True)

    same = all(
        gateway.download_bytes(f"{prefix}/chunks/chunk_{i}.bin") == data
        for i, data in chunks.items()
    ) and gateway.download_bytes(manifest_key) == manifest
    check("download gives back the same bytes", same)

    check("exists: a chunk that is there", gateway.exists(f"{prefix}/chunks/chunk_0.bin"))
    check("exists: a chunk that is not", not gateway.exists(f"{prefix}/chunks/chunk_99.bin"))

    listed = gateway.list_chunks(prefix)
    check("list_chunks", listed == sorted(chunks), f"got {listed}")

    objects = gateway.list_chunk_objects(prefix)
    sizes = [(idx, size) for idx, _key, size in objects]
    want = [(i, len(data)) for i, data in sorted(chunks.items())]
    check("list_chunk_objects sizes", sizes == want, f"got {sizes}")

    total = gateway.calculate_total_chunk_size(prefix)
    check("calculate_total_chunk_size", total == sum(CHUNK_SIZES), f"got {total}")

    gateway.delete_recursive(prefix)
    gone = gateway.list_chunks(prefix) == [] and not gateway.exists(manifest_key)
    check("delete_recursive removes everything", gone)
    return results


class Command(BaseCommand):
    help = "Check the R2 storage adapter against a TEST bucket (refuses a bucket without 'test' in its name)."

    def add_arguments(self, parser):
        parser.add_argument("--local", action="store_true", help="Run the checks on the local disk gateway.")

    def handle(self, *args, **options):
        if options["local"]:
            from files.services.local_storage_gateway import StorageGateway
            where = "local disk"
        else:
            bucket = settings.R2_BUCKET_NAME or ""
            if not settings.R2_ACCOUNT_ID:
                raise CommandError("R2 is not configured. Set the test bucket's R2_* variables, or use --local.")
            if "test" not in bucket.lower():
                raise CommandError(
                    f'Refusing bucket "{bucket}": its name has no "test" in it. '
                    "This check writes and deletes objects; point it at a test bucket."
                )
            from files.services.r2_storage_adapter import R2StorageGateway as StorageGateway
            where = f'bucket "{bucket}"'

        gateway = StorageGateway()
        prefix = f"smoke/{secrets.token_hex(8)}"
        try:
            results = run_checks(gateway, prefix)
        finally:
            try:
                gateway.delete_recursive(prefix)
            except Exception as e:  # report, but the checks' own result matters more
                self.stderr.write(f"Clean-up of {prefix} failed: {e}")

        for name, passed, detail in results:
            self.stdout.write(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not passed else ""))
        failed = [name for name, passed, _ in results if not passed]
        if failed:
            raise CommandError(f"{len(failed)} storage check(s) failed on {where}: {', '.join(failed)}")
        self.stdout.write(f"All {len(results)} storage checks passed on {where}.")
