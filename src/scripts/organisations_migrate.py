from common.arg_parser import create_argument_parser, common_arguments
from common.environment import load_environment
from common.logging_config import configure_logging
from cora.context import CoraContext
from cora_to_cora.organisations_migrate import organisations_migrate
from cora_python_client import CoraClient


def main():
    load_environment()
    parser = create_argument_parser(
        description="Import organistations from Classic Cora",
        arguments={
            **common_arguments,
            "--domain": {
                "help": "Domain to migrate organisations for (omit to migrate all domains)",
                "type": str,
                "required": False,
            },
        },
    )

    args = parser.parse_args()

    configure_logging()
    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)

    organisations_migrate(cora_client, domain=args.domain, workers=args.workers)


if __name__ == "__main__":
    main()
