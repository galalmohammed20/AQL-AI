"""Offline-first policies for hybrid AI."""

from dataclasses import replace
from enum import StrEnum

from backend.app.core.schemas import Message

from backend.app.routing.errors import (
    RoutingError,
)

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
    RoutingDecision,
)

from backend.app.routing.router import ModelRouter

from backend.app.routing.privacy import (
    CloudPrivacyPolicy,
    DataClassification,
)


class ConnectivityState(StrEnum):

    ONLINE = "online"

    OFFLINE = "offline"

    UNKNOWN = "unknown"


class OfflineModeError(RoutingError):
    """Cloud execution is disabled in offline mode."""


class OfflinePolicy:

    def constrain(
        self,
        request: RoutingRequest,
        connectivity: ConnectivityState
    ) -> RoutingRequest:

        if not isinstance(
            connectivity,
            ConnectivityState
        ):

            raise TypeError(
                "Invalid connectivity state"
            )

        if request.mode == RoutingMode.LOCAL:

            return replace(
                request,
                allow_cloud=False
            )

        if connectivity == ConnectivityState.OFFLINE:

            if request.mode == RoutingMode.CLOUD:

                raise OfflineModeError(
                    "Cloud unavailable in offline mode"
                )

            return replace(
                request,
                allow_cloud=False
            )

        if (
            connectivity == ConnectivityState.UNKNOWN
            and request.mode == RoutingMode.AUTO
        ):

            return replace(
                request,
                allow_cloud=False
            )

        return request


class OfflineFirstRouter:

    def __init__(
        self,
        router: ModelRouter
    ) -> None:

        self.router = router

        self.privacy = CloudPrivacyPolicy()

        self.offline = OfflinePolicy()

    def prepare_request(
        self,
        request: RoutingRequest,
        user_message: Message,
        *,
        connectivity: ConnectivityState = (
            ConnectivityState.UNKNOWN
        ),
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> RoutingRequest:

        constrained = self.privacy.constrain_request(
            request,
            user_message,
            classification=classification
        )

        return self.offline.constrain(
            constrained,
            connectivity
        )

    def route(
        self,
        request: RoutingRequest,
        user_message: Message,
        *,
        connectivity: ConnectivityState = (
            ConnectivityState.UNKNOWN
        ),
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> RoutingDecision:

        constrained = self.prepare_request(
            request,
            user_message,
            connectivity=connectivity,
            classification=classification
        )

        return self.router.route(constrained)
