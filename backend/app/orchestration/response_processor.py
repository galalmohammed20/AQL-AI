"""Model response processing for AQL AI."""

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    InvalidProviderResponseError,
)

from backend.app.orchestration.schemas import (
    OrchestrationResponse,
)


class ResponseProcessor:
    """Validate model responses without altering their content."""

    def process(
        self,
        response: object
    ) -> OrchestrationResponse:

        if not isinstance(response, Message):

            raise InvalidProviderResponseError(
                "Provider must return a Message"
            )

        if response.role != "assistant":

            raise InvalidProviderResponseError(
                "Provider response must have assistant role"
            )

        return OrchestrationResponse(
            message=response
        )
