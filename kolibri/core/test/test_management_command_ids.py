import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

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
        ("exportcontent", [MALFORMED, "/tmp"]),
        ("exportcontent", [CHANNEL_ID, "/tmp", "--node_ids", MALFORMED]),
        ("deletechannel", [MALFORMED]),
        ("deletecontent", [MALFORMED]),
        ("deletecontent", [CHANNEL_ID, "--node_ids", MALFORMED]),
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
