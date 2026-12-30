"""Abstract base class for cloud model providers."""

from abc import ABC

from backend.app.llm.base import LLMProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)


class CloudProvider(LLMProvider, ABC):

    def __init__(
        self,
        config: CloudProviderConfig
    ) -> None:

        if not isinstance(
            config,
            CloudProviderConfig
        ):

            raise TypeError(
                "Invalid cloud provider configuration"
            )

        self.config = config

    @property
    def provider_id(self) -> str:

        return self.config.provider_id

    @property
    def model(self) -> str:

        return self.config.model_name

    @property
    def is_cloud(self) -> bool:

        return True
