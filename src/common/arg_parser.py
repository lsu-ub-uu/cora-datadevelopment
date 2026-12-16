import argparse
import os
from typing import TypedDict, Any, Literal

from common.environment import load_environment


class RequiredArgumentConfig(TypedDict):
    """Required fields for argument configuration."""

    help: str


class ArgumentConfig(RequiredArgumentConfig, total=False):
    """Configuration for a single command-line argument."""

    default: Any
    type: type
    required: bool
    action: Literal[
        "store_true",
        "store_false",
        "store",
        "store_const",
        "append",
        "append_const",
        "count",
        "version",
    ]
    default_env: str


class ArgParserSpec(TypedDict):
    """Specification for argument parser configuration."""

    arguments: dict[str, ArgumentConfig]
    description: str


def create_argument_parser(
    description: str, arguments: dict[str, ArgumentConfig]
) -> argparse.ArgumentParser:
    load_environment()

    """Create and configure argument parser declaratively."""
    parser = argparse.ArgumentParser(description=description)

    for name, config in arguments.items():
        config = config.copy()
        default_env_name = config.pop("default_env", None)
        if default_env_name is not None:
            env_default = os.getenv(default_env_name)
            config["default"] = env_default
            if env_default is not None:
                config["required"] = False
        if (
            name != "--app-token"
            and "default" in config
            and config.get("action") != "store_true"
        ):
            config["help"] += f" (default: {config['default']})"
        parser.add_argument(name, **config)

    return parser


common_arguments: dict[str, ArgumentConfig] = {
    "--xml-path": {
        "help": "Path to the XML file containing source data",
        "required": False,
        "default_env": "XML_PATH",
    },
    "--cora-url": {
        "help": "Base URL for the target Cora system",
        "required": True,
        "default_env": "CORA_URL",
    },
    "--login-id": {
        "help": "Login ID for authentication",
        "default_env": "CORA_LOGIN_ID",
    },
    "--app-token": {
        "help": "Application token for authentication",
        "default_env": "CORA_APP_TOKEN",
    },
    "--apply": {
        "help": "Apply changes to the Cora system (dry run if not present)",
        "action": "store_true",
    },
    "--workers": {
        "help": "Number of worker threads for processing",
        "type": int,
        "default": 16,
        "default_env": "CORA_WORKERS",
    },
}

cora_url_argument: dict[str, ArgumentConfig] = {
    "--cora-url": common_arguments["--cora-url"],
}

classic_arguments: dict[str, ArgumentConfig] = {
    "--fedora-url": {
        "help": "Base URL for Classic Fedora service",
        "default_env": "FEDORA_URL",
    },
    "--solr-url": {
        "help": "Base URL for Classic Solr service",
        "default_env": "SOLR_URL",
    },
    "--db-host": {
        "help": "Classic database host",
        "default_env": "DB_HOST",
    },
    "--db-port": {
        "help": "Classic database port",
        "type": int,
        "default_env": "DB_PORT",
    },
    "--db-name": {
        "help": "Classic database name",
        "default_env": "DB_NAME",
    },
    "--db-user": {
        "help": "Classic database user",
        "default_env": "DB_USER",
    },
    "--db-password": {
        "help": "Classic database password",
        "default_env": "DB_PASSWORD",
    },
}
