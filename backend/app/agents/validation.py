"""Strict validation for a restricted tool schema subset."""

import math


ALLOWED_TYPES = {
    "string",
    "integer",
    "number",
    "boolean"
}


def is_number(value):

    return (
        type(value) is int
        or (
            type(value) is float
            and math.isfinite(value)
        )
    )


def validate_tool_schema(schema: dict) -> None:

    if not isinstance(schema, dict):

        raise TypeError("Schema must be an object")

    allowed = {
        "type",
        "properties",
        "required",
        "additionalProperties"
    }

    if set(schema) - allowed:

        raise ValueError(
            "Unsupported schema keyword"
        )

    if schema.get("type") != "object":

        raise ValueError(
            "Schema must describe an object"
        )

    if schema.get("additionalProperties") is not False:

        raise ValueError(
            "Additional properties must be disabled"
        )

    properties = schema.get("properties", {})

    required = schema.get("required", [])

    if not isinstance(properties, dict):

        raise TypeError("Invalid properties")

    if (
        not isinstance(required, list)
        or not all(
            isinstance(name, str)
            for name in required
        )
    ):

        raise TypeError("Invalid required fields")

    if len(set(required)) != len(required):

        raise ValueError("Duplicate required fields")

    if not set(required).issubset(properties):

        raise ValueError(
            "Required field is not defined"
        )

    for name, rules in properties.items():

        if (
            not isinstance(name, str)
            or not name.strip()
        ):

            raise ValueError("Invalid property name")

        if not isinstance(rules, dict):

            raise TypeError("Invalid property rules")

        value_type = rules.get("type")

        if (
            not isinstance(value_type, str)
            or value_type not in ALLOWED_TYPES
        ):

            raise ValueError(
                "Unsupported property type"
            )

        permitted = {"type", "description"}

        if value_type in ("number", "integer"):

            permitted.update(
                {"minimum", "maximum"}
            )

            for key in ("minimum", "maximum"):

                if (
                    key in rules
                    and not is_number(rules[key])
                ):

                    raise ValueError(
                        "Invalid numeric constraint"
                    )

            if (
                "minimum" in rules
                and "maximum" in rules
                and rules["minimum"] > rules["maximum"]
            ):

                raise ValueError(
                    "Invalid numeric range"
                )

        if value_type == "string":

            permitted.update(
                {"minLength", "maxLength"}
            )

            for key in ("minLength", "maxLength"):

                if key in rules:

                    if (
                        type(rules[key]) is not int
                        or rules[key] < 0
                    ):

                        raise ValueError(
                            "Invalid string length constraint"
                        )

            if (
                "minLength" in rules
                and "maxLength" in rules
                and rules["minLength"] > rules["maxLength"]
            ):

                raise ValueError(
                    "Invalid string length range"
                )

        if set(rules) - permitted:

            raise ValueError(
                "Unsupported property constraint"
            )


def validate_tool_arguments(
    schema: dict,
    arguments: dict
) -> None:

    validate_tool_schema(schema)

    if not isinstance(arguments, dict):

        raise TypeError(
            "Arguments must be an object"
        )

    properties = schema.get("properties", {})

    required = schema.get("required", [])

    for field in required:

        if field not in arguments:

            raise ValueError(
                "Missing required argument"
            )

    for field, value in arguments.items():

        if field not in properties:

            raise ValueError(
                "Unknown tool argument"
            )

        rules = properties[field]

        value_type = rules["type"]

        valid = False

        if value_type == "string":

            valid = type(value) is str

        elif value_type == "integer":

            valid = type(value) is int

        elif value_type == "number":

            valid = is_number(value)

        elif value_type == "boolean":

            valid = type(value) is bool

        if not valid:

            raise ValueError(
                "Invalid argument type"
            )

        if value_type in ("integer", "number"):

            if (
                "minimum" in rules
                and value < rules["minimum"]
            ):

                raise ValueError(
                    "Argument is below minimum"
                )

            if (
                "maximum" in rules
                and value > rules["maximum"]
            ):

                raise ValueError(
                    "Argument exceeds maximum"
                )

        if value_type == "string":

            if (
                "minLength" in rules
                and len(value) < rules["minLength"]
            ):

                raise ValueError(
                    "Argument is too short"
                )

            if (
                "maxLength" in rules
                and len(value) > rules["maxLength"]
            ):

                raise ValueError(
                    "Argument is too long"
                )
