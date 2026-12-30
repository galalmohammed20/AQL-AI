"""Central registry of model metadata."""

from collections.abc import Iterable
from types import MappingProxyType

from backend.app.routing.capabilities import (
    Capability,
    validate_capabilities,
)

from backend.app.routing.models import (
    ModelSpec,
    ModelLocation,
)


class ModelRegistry:

    def __init__(
        self,
        models: Iterable[ModelSpec] = (),
    ) -> None:

        records: dict[str, ModelSpec] = {}

        for model in models:

            if not isinstance(model, ModelSpec):

                raise TypeError(
                    "Registry requires ModelSpec objects"
                )

            if model.model_id in records:

                raise ValueError(
                    f"Duplicate model ID: {model.model_id}"
                )

            records[model.model_id] = model

        self._models = MappingProxyType(records)

    def get(self, model_id: str) -> ModelSpec:

        if model_id not in self._models:

            raise KeyError("Model not found")

        return self._models[model_id]

    def list_models(
        self,
        *,
        location: ModelLocation | None = None,
        enabled_only: bool = True,

        required_capabilities: frozenset[Capability] = frozenset(),
    ) -> tuple[ModelSpec, ...]:

        if location not in (
            None,
            "local",
            "cloud"
        ):

            raise ValueError("Invalid model location")

        validate_capabilities(
            required_capabilities,
            allow_empty=True
        )

        return tuple(
            model
            for model in self._models.values()
            if (
                location is None
                or model.location == location
            )
            and (
                not enabled_only
                or model.enabled
            )
            and model.capabilities.issuperset(
                required_capabilities
            )
        )

    def __len__(self) -> int:

        return len(self._models)

    def __contains__(self, model_id: str) -> bool:

        return model_id in self._models
