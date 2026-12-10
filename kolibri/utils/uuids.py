import argparse
import uuid


def is_valid_uuid(uuid_to_test, version=None):
    """
    Check if uuid_to_test is a valid UUID.

    :param uuid_to_test: str
    :param version: int {1, 2, 3, 4} or None
    :return: True if uuid_to_test is from a valid UUID
    """
    try:
        if version:
            uuid_obj = uuid.UUID(uuid_to_test, version=version)
        else:
            uuid_obj = uuid.UUID(uuid_to_test)
    except (ValueError, AttributeError, TypeError):
        return False

    return uuid_obj.hex == uuid_to_test


def uuid_arg(value):
    """
    argparse type for an id argument: returns the value when it is a valid
    hex UUID, else raises ArgumentTypeError so the command exits with a
    usage error before it runs.
    """
    if not is_valid_uuid(value):
        raise argparse.ArgumentTypeError(
            f"'{value}' is not a valid id (expected 32 hexadecimal characters)"
        )
    return value


def uuid_list_arg(value):
    """
    argparse type for a comma separated list of ids, each checked by uuid_arg.
    An empty string gives an empty list.
    """
    return [uuid_arg(item) for item in value.split(",")] if value else []
