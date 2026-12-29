"""Command-line interface for AQL AI."""

import argparse

from backend.app.core.config import BASE_DIR, load_settings
from backend.app.core.container import (
    ApplicationContainer,
    build_container,
)
from backend.app.core.logger import configure_logging, get_logger
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
)
from backend.app.memory.store import JsonConversationRepository


logger = get_logger("cli")


def run_chat(
    app: ApplicationContainer,
    conversation_id: str | None = None,
    input_func=input,
    output_func=print,
) -> str:

    identifier = conversation_id or app.repository.create()
    conversation = app.repository.get(identifier)

    output_func("Welcome to AQL AI")
    provider_name = type(app.chat_service.provider).__name__

    if provider_name == "EchoProvider":
        provider_name = "Echo (development mode)"

    output_func(f"Provider: {provider_name}")
    output_func(f"Conversation ID: {identifier}")
    output_func("Type exit to quit.")

    if conversation_id:
        for message in conversation.messages:
            output_func(f"{message.role}: {message.content}")

    while True:

        try:
            text = input_func("You: ")

        except (EOFError, KeyboardInterrupt):
            break

        if text.strip().lower() == "exit":
            break

        previous_history = conversation.messages.copy()

        try:
            response = app.chat_service.send(
                conversation,
                text
            )

        except InvalidMessageError:
            output_func("Error: Please enter a valid message.")
            continue

        except AQLAIError:
            output_func("Error: Unable to process the request.")
            continue

        try:
            app.repository.save(identifier, conversation)

        except (OSError, ValueError, KeyError):
            conversation.messages[:] = previous_history

            logger.error("conversation_save_failed")

            output_func("Error: Unable to save conversation.")
            continue

        output_func(f"AQL AI: {response.content}")

    output_func("Goodbye!")

    return identifier


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(
        description="AQL AI Command Line Assistant"
    )

    parser.add_argument(
        "--resume",
        help="Resume an existing conversation"
    )

    args = parser.parse_args(argv)

    try:
        settings = load_settings()

        configure_logging(debug=settings["debug"])

        repository = JsonConversationRepository(
            BASE_DIR / "data" / "conversations"
        )

        app = build_container(repository=repository)

        run_chat(app, conversation_id=args.resume)

        return 0

    except (AQLAIError, ValueError, KeyError, OSError):
        logger.error("application_execution_failed")
        print("Error: Unable to open the application or conversation.")
        return 1

    except KeyboardInterrupt:
        print("\nGoodbye!")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
