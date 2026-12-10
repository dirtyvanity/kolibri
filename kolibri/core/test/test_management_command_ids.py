import argparse
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from kolibri.utils.uuids import uuid_arg
from kolibri.utils.uuids import uuid_list_arg

MALFORMED = "notauuid"
CHANNEL_ID = "6199dde695db4ee4ab392222d5af1e5c"


@pytest.mark.parametrize(
    "command,args",
    [
        ("deletefacility", ["--facility", MALFORMED, "--noninteractive"]),
        ("deleteuser", ["someone", "--facility", MALFORMED]),
        ("recreatefacility", ["--facility", MALFORMED, "--noninteractive"]),
        ("sync", ["--facility", MALFORMED, "--noninteractive"]),
        ("registerfacility", ["token", "--facility", MALFORMED, "--noninteractive"]),
        ("exportlogs", ["--facility", MALFORMED]),
        ("exportchannel", [MALFORMED, "/tmp"]),
        ("exportcontent", [MALFORMED, "/tmp"]),
        ("exportcontent", [CHANNEL_ID, "/tmp", "--node_ids", MALFORMED]),
        ("deletechannel", [MALFORMED]),
        ("deletecontent", [MALFORMED]),
        ("deletecontent", [CHANNEL_ID, "--node_ids", MALFORMED]),
        ("deletecontent", [CHANNEL_ID, "--exclude_node_ids", MALFORMED]),
    ],
)
def test_malformed_id_is_a_usage_error(command, args):
    # call_command raises CommandError where the command line would print a
    # usage error and exit, before handle() runs and touches the database.
    with pytest.raises(CommandError, match=MALFORMED):
        call_command(command, *args)


@pytest.mark.parametrize("flag", ["--no-push", "--no-pull"])
def test_fullfacilitysync_flags_take_no_value(flag):
    with pytest.raises(CommandError, match="unrecognized arguments: False"):
        call_command("fullfacilitysync", flag, "False")


@pytest.mark.parametrize(
    "value",
    [
        CHANNEL_ID,
        CHANNEL_ID.upper(),
        "6199dde6-95db-4ee4-ab39-2222d5af1e5c",
    ],
)
def test_uuid_arg_gives_lowercase_hex(value):
    # Model lookups accept the dashed and uppercase spellings of an id, so
    # the argument type does too, and hands on the form the database stores.
    assert uuid_arg(value) == CHANNEL_ID


@pytest.mark.parametrize(
    "value", ["", " ", MALFORMED, CHANNEL_ID[:-1], CHANNEL_ID + "0", "g" * 32]
)
def test_uuid_arg_rejects_malformed_id(value):
    with pytest.raises(argparse.ArgumentTypeError):
        uuid_arg(value)


def test_uuid_list_arg():
    other = "a" * 32
    assert uuid_list_arg(CHANNEL_ID) == [CHANNEL_ID]
    assert uuid_list_arg(f"{CHANNEL_ID},{other.upper()}") == [CHANNEL_ID, other]
    for value in ("", f"{CHANNEL_ID},", f"{CHANNEL_ID}, {other}"):
        with pytest.raises(argparse.ArgumentTypeError):
            uuid_list_arg(value)


@pytest.mark.parametrize("flag", ["--node_ids", "--exclude_node_ids"])
def test_deletecontent_empty_node_ids_is_a_usage_error(flag):
    # With no node ids the whole channel is deleted, so an empty value (an
    # unset shell variable, say) must not be read as "no node ids given".
    with mock.patch(
        "kolibri.core.content.management.commands.deletecontent.delete_content"
    ) as delete_content:
        with pytest.raises(CommandError, match="not a valid id"):
            call_command("deletecontent", CHANNEL_ID, flag, "")
    delete_content.assert_not_called()


@mock.patch("kolibri.core.content.management.commands.exportcontent.ChannelMetadata")
@mock.patch(
    "kolibri.core.content.management.commands.exportcontent.DiskChannelResourceExportManager"
)
def test_exportcontent_empty_node_ids_selects_nothing(
    manager, channel_metadata, tmp_path
):
    # exportcontent has always read an empty value as an empty list, which
    # exports no nodes (None exports them all).
    call_command(
        "exportcontent",
        CHANNEL_ID,
        str(tmp_path),
        "--node_ids",
        "",
        "--exclude_node_ids",
        "",
    )
    assert manager.call_args.kwargs["node_ids"] == []
    assert manager.call_args.kwargs["exclude_node_ids"] == []
