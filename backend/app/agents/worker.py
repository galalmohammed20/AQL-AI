"""Restricted worker for predefined offline operations."""

import ipaddress
import json
import resource
import sys


def configure_limits():

    soft, hard = resource.getrlimit(
        resource.RLIMIT_NOFILE
    )

    limit = min(
        value
        for value in (32, soft, hard)
        if value != resource.RLIM_INFINITY
    )

    resource.setrlimit(
        resource.RLIMIT_NOFILE,
        (limit, limit)
    )

    _, hard_limit = resource.getrlimit(
        resource.RLIMIT_NOFILE
    )

    limit = (
        32
        if hard_limit == resource.RLIM_INFINITY
        else min(32, hard_limit)
    )

    resource.setrlimit(
        resource.RLIMIT_NOFILE,
        (limit, limit)
    )


    resource.setrlimit(
        resource.RLIMIT_CPU,
        (2, 2)
    )

    resource.setrlimit(
        resource.RLIMIT_AS,
        (128 * 1024 * 1024, 128 * 1024 * 1024)
    )

    resource.setrlimit(
        resource.RLIMIT_CORE,
        (0, 0)
    )

    resource.setrlimit(
        resource.RLIMIT_FSIZE,
        (0, 0)
    )


def add_numbers(arguments):

    if set(arguments) != {"a", "b"}:

        raise ValueError("Invalid arguments")

    a = arguments["a"]
    b = arguments["b"]

    if (
        type(a) is not int
        or type(b) is not int
        or abs(a) > 1000000
        or abs(b) > 1000000
    ):

        raise ValueError("Invalid numbers")

    return {"result": a + b}


def network_info(arguments):

    if set(arguments) != {"network"}:

        raise ValueError("Invalid arguments")

    value = arguments["network"]

    if not isinstance(value, str) or len(value) > 64:

        raise ValueError("Invalid network")

    network = ipaddress.ip_network(
        value,
        strict=False
    )

    return {
        "network": str(network),
        "version": network.version,
        "network_address": str(
            network.network_address
        ),
        "prefix_length": network.prefixlen,
        "netmask": str(network.netmask),
        "total_addresses": network.num_addresses
    }


OPERATIONS = {
    "add_numbers": add_numbers,
    "network_info": network_info
}


def main():

    try:

        configure_limits()

        raw = sys.stdin.buffer.read(8193)

        if len(raw) > 8192:

            raise ValueError("Input too large")

        request = json.loads(raw)

        if set(request) != {
            "operation",
            "arguments"
        }:

            raise ValueError("Invalid request")

        operation = request["operation"]

        if operation not in OPERATIONS:

            raise ValueError("Operation denied")

        arguments = request["arguments"]

        if not isinstance(arguments, dict):

            raise ValueError("Invalid arguments")

        result = OPERATIONS[operation](arguments)

        print(
            json.dumps(
                result,
                allow_nan=False
            )
        )

        return 0

    except Exception:

        print(
            "Worker operation failed",
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    sys.exit(main())
