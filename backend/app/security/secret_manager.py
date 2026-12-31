"""Runtime secret handling for AQL AI."""

import os

from collections.abc import Mapping


class SecretValue:

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:

        if (
            not isinstance(value, str)
            or not value.strip()
        ):

            raise ValueError("Invalid secret value")

        self._value = value

    def reveal(self) -> str:

        return self._value

    def appears_in(self, content: str) -> bool:

        return self._value in content

    def __str__(self) -> str:

        return "[REDACTED]"

    def __repr__(self) -> str:

        return "SecretValue([REDACTED])"


class SecretManager:

    def __init__(
        self,
        secrets: Mapping[str, str] | None = None
    ) -> None:

        self._secrets: dict[str, SecretValue] = {}

        if secrets is not None:

            for name, value in secrets.items():

                self.register(name, value)

    def register(
        self,
        name: str,
        value: str
    ) -> None:

        if not isinstance(name, str) or not name.strip():

            raise ValueError("Invalid secret name")

        if name in self._secrets:

            raise ValueError("Secret already registered")

        self._secrets[name] = SecretValue(value)

    def get(self, name: str) -> SecretValue:

        if name not in self._secrets:

            raise KeyError("Secret is not registered")

        return self._secrets[name]

    def contains_secret(self, content: str) -> bool:

        return any(
            secret.appears_in(content)

            for secret in self._secrets.values()
        )

    @classmethod
    def from_environment(
        cls,
        names: tuple[str, ...]
    ) -> "SecretManager":

        values = {}

        for name in names:

            value = os.environ.get(name)

            if value is None or not value.strip():

                raise ValueError(
                    "Required environment secret is missing"
                )

            values[name] = value

        return cls(values)

    def __repr__(self) -> str:

        return (
            f"SecretManager("
            f"registered={len(self._secrets)})"
        )
