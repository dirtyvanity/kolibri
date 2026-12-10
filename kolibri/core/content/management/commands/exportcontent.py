import logging
import os

from django.core.management.base import CommandError

from kolibri.core.content.models import ChannelMetadata
from kolibri.core.content.utils.content_manifest import ContentManifest
from kolibri.core.content.utils.content_manifest import ContentManifestParseError
from kolibri.core.content.utils.resource_export import DiskChannelResourceExportManager
from kolibri.core.tasks.management.base import AsyncCommand
from kolibri.utils.uuids import uuid_arg
from kolibri.utils.uuids import uuid_list_arg

from ...utils import paths

logger = logging.getLogger(__name__)


class Command(AsyncCommand):
    exported_size = 0
    total_resources = 0

    def add_arguments(self, parser):
        node_ids_help_text = """
        Specify one or more node IDs to import. Only the files associated to those node IDs will be imported.
        Make sure to call this near the end of the argument list.

        e.g.

        kolibri manage importcontent network <channel id> --node_ids <id1>,<id2>, [<ids>,...]
        """
        parser.add_argument(
            "--node_ids",
            "-n",
            # Split the comma separated string we get, into a list of strings
            type=lambda x: uuid_list_arg(x) if x else [],
            default=None,
            required=False,
            dest="node_ids",
            help=node_ids_help_text,
        )

        exclude_node_ids_help_text = """
        Specify one or more node IDs to exclude. Files associated to those node IDs will be not be imported.
        Make sure to call this near the end of the argument list.

        e.g.

        kolibri manage importcontent network <channel id> --exclude_node_ids <id1>,<id2>, [<ids>,...]
        """
        parser.add_argument(
            "--exclude_node_ids",
            type=lambda x: uuid_list_arg(x) if x else [],
            default=None,
            required=False,
            dest="exclude_node_ids",
            help=exclude_node_ids_help_text,
        )

        parser.add_argument("channel_id", type=uuid_arg)
        parser.add_argument("destination", type=str)
        parser.add_argument(
            "--manifest-only",
            action="store_true",
            default=False,
            help="Generate only the manifest.json file",
        )

    def handle_async(self, *args, **options):
        if paths.using_remote_storage():
            raise CommandError("Cannot export files when using remote file storage")
        channel_id = options["channel_id"]
        destination = options["destination"]
        node_ids = options["node_ids"]
        exclude_node_ids = options["exclude_node_ids"]
        manifest_only = options["manifest_only"]

        if not ChannelMetadata.objects.filter(id=channel_id).exists():
            raise CommandError(f"No channel found with id {channel_id}")

        # The export adds to an existing manifest.json at the destination, so
        # check that it can be read before copying any files.
        manifest_path = os.path.join(destination, "content", "manifest.json")
        try:
            ContentManifest().read(manifest_path)
        except ContentManifestParseError as e:
            raise CommandError(f"Invalid manifest file {manifest_path}: {e}") from e

        manager = DiskChannelResourceExportManager(
            channel_id,
            destination,
            node_ids=node_ids,
            exclude_node_ids=exclude_node_ids,
            export_channel_database=False,
            export_content=True,
            manifest_only=manifest_only,
        )
        manager.run()
