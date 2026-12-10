import io
import json
import os
import shutil
import sqlite3
import tempfile
import uuid
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from kolibri.core.auth.management.commands.fullfacilitysync import (
    Command as FullFacilitySyncCommand,
)
from kolibri.core.auth.models import Facility
from kolibri.core.content.utils.content_manifest import ContentManifest
from kolibri.core.content.utils.content_manifest import ContentManifestParseError
from kolibri.core.content.utils.paths import get_content_database_dir_path

UNKNOWN_ID = "6199dde695db4ee4ab392222d5af1e5c"

MALFORMED_MANIFESTS = [[], "x", {"channels": 5}, {"channels": ["x"]}]


class TempDirMixin:
    def make_temp_dir(self):
        path = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


class UnknownIdTestCase(TempDirMixin, TestCase):
    def test_exportlogs_unknown_facility(self):
        with self.assertRaisesRegex(CommandError, UNKNOWN_ID):
            call_command(
                "exportlogs",
                "--facility",
                UNKNOWN_ID,
                "--start_date",
                "2024-01-01",
                "--end_date",
                "2024-01-02",
            )

    def test_exportchannel_unknown_channel(self):
        with self.assertRaisesRegex(CommandError, UNKNOWN_ID):
            call_command("exportchannel", UNKNOWN_ID, self.make_temp_dir())

    def test_exportcontent_unknown_channel(self):
        with self.assertRaisesRegex(CommandError, UNKNOWN_ID):
            call_command("exportcontent", UNKNOWN_ID, self.make_temp_dir())

    def test_deletechannel_unknown_channel(self):
        with self.assertRaisesRegex(CommandError, UNKNOWN_ID):
            call_command("deletechannel", UNKNOWN_ID)

    def test_deletecontent_unknown_channel(self):
        with self.assertRaisesRegex(CommandError, UNKNOWN_ID):
            call_command("deletecontent", UNKNOWN_ID)


class BadArgumentTestCase(TestCase):
    def test_exportlogs_requires_dates(self):
        for missing in ("start_date", "end_date"):
            args = {"start_date": "2024-01-01", "end_date": "2024-01-02"}
            del args[missing]
            flags = [x for k, v in args.items() for x in (f"--{k}", v)]
            with self.assertRaisesRegex(CommandError, f"--{missing}"):
                call_command("exportlogs", *flags)

    def test_exportlogs_overflowing_date(self):
        facility = Facility.objects.create(name="Test")
        with self.assertRaisesRegex(CommandError, "start_date"):
            call_command(
                "exportlogs",
                "--facility",
                facility.id,
                "--start_date",
                "99999999999999999999",
                "--end_date",
                "2024-01-02",
            )

    def test_flushsyncsessions_bad_before_date(self):
        with self.assertRaisesRegex(CommandError, "garbage"):
            call_command("flushsyncsessions", "--before-date", "garbage")

    def test_ping_bad_interval(self):
        for flag in ("--interval", "--checkrate"):
            with self.assertRaisesRegex(CommandError, "abc"):
                call_command("ping", flag, "abc")

    def test_fullfacilitysync_non_numeric_facility_choice(self):
        facilities = [{"name": "A", "dataset": "a"}, {"name": "B", "dataset": "b"}]
        client = mock.Mock()
        client.get.return_value.json.return_value = facilities
        with mock.patch(
            "kolibri.core.auth.management.commands.fullfacilitysync.NetworkClient"
        ) as network_client, mock.patch("builtins.input", return_value="abc"):
            network_client.discover_from_address.return_value = client
            with self.assertRaisesRegex(CommandError, "abc"):
                FullFacilitySyncCommand().get_dataset_id("http://localhost", None)


class ManifestFileTestCase(TempDirMixin, TestCase):
    def _destination_with_manifest(self, data):
        destination = self.make_temp_dir()
        os.makedirs(os.path.join(destination, "content"))
        manifest_path = os.path.join(destination, "content", "manifest.json")
        with open(manifest_path, "w") as f:
            json.dump(data, f)
        return destination, manifest_path

    def test_content_manifest_rejects_malformed_data(self):
        for data in MALFORMED_MANIFESTS:
            with self.subTest(data=data):
                with self.assertRaises(ContentManifestParseError):
                    ContentManifest().read_file(io.StringIO(json.dumps(data)))

    @mock.patch(
        "kolibri.core.content.management.commands.exportcontent.ChannelMetadata"
    )
    @mock.patch(
        "kolibri.core.content.management.commands.exportcontent.DiskChannelResourceExportManager"
    )
    def test_exportcontent_malformed_manifest(self, manager, channel_metadata):
        for data in MALFORMED_MANIFESTS:
            with self.subTest(data=data):
                destination, manifest_path = self._destination_with_manifest(data)
                with self.assertRaisesRegex(CommandError, manifest_path):
                    call_command("exportcontent", UNKNOWN_ID, destination)
        # No files are copied when the manifest can't be read.
        manager.assert_not_called()

    @mock.patch(
        "kolibri.core.content.management.commands.importcontent.ChannelMetadata"
    )
    def test_importcontent_malformed_manifest(self, channel_metadata):
        for data in MALFORMED_MANIFESTS:
            with self.subTest(data=data):
                destination, manifest_path = self._destination_with_manifest(data)
                with self.assertRaisesRegex(CommandError, manifest_path):
                    call_command("importcontent", "disk", UNKNOWN_ID, destination)
                with self.assertRaisesRegex(CommandError, manifest_path):
                    call_command(
                        "importcontent",
                        "--manifest",
                        manifest_path,
                        "disk",
                        UNKNOWN_ID,
                    )

    def test_scanforcontent_unknown_schema(self):
        db_dir = get_content_database_dir_path()
        os.makedirs(db_dir, exist_ok=True)
        db_path = os.path.join(db_dir, f"{uuid.uuid4().hex}.sqlite3")
        connection = sqlite3.connect(db_path)
        connection.execute("CREATE TABLE something_else (id INTEGER)")
        connection.commit()
        connection.close()
        self.addCleanup(os.remove, db_path)
        with self.assertRaisesRegex(CommandError, db_path):
            call_command("scanforcontent")
