"""AQL AI application entry point."""

from backend.app.core.config import load_settings
from backend.app.core.logger import configure_logging, get_logger

APP_NAME = "AQL AI"
APP_VERSION = "0.1.0"
APP_STATUS = "Development"


def main():
    settings = load_settings()
    configure_logging(debug=settings["debug"])
    get_logger("main").info("application_started")

    print("=" * 45)
    print(f"Welcome to {settings['app_name']}")
    print(f"Version: {APP_VERSION}")
    print(f"Status: {APP_STATUS}")
    print(f"Environment: {settings['app_env']}")
    print(f"API Host: {settings['api_host']}")
    print(f"API Port: {settings['api_port']}")
    print(f"Debug: {settings['debug']}")
    print(f"Cloud Enabled: {settings['cloud_enabled']}")
    print(f"Agents Enabled: {settings['agents_enabled']}")
    print("System initialized successfully.")
    print("=" * 45)


if __name__ == "__main__":
    main()
