from cora_python_client import CoraClient, CoraRecord
from common.threads import run_with_threads
from common.arg_parser import create_argument_parser, common_arguments
from common.environment import load_environment
from common.logging_config import configure_logging


def main():
    load_environment()
    argparser = create_argument_parser(
        description=f"Remove all records of a record type from Cora",
        arguments={
            **common_arguments,
            "--record-type": {
                "help": "Type of records to remove (e.g., 'diva-output', 'diva-person', 'diva-organisation')",
                "type": str,
            },
        },
    )

    args = argparser.parse_args()

    configure_logging()
    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)

    record_list = cora_client.list_records(record_type=args.record_type)

    if not args.apply:
        print(
            f"Found {len(record_list.records)} records of type {args.record_type}. Run the script with --apply to delete them."
        )
        return

    # Extra confirmation prompt
    print(
        f"WARNING: You are about to delete {len(record_list.records)} records of type {args.record_type} in the Cora system at [{args.cora_url}]."
    )
    confirmation = input("Are you sure you want to proceed? (yes/no): ").strip().lower()
    if confirmation not in ["yes", "y"]:
        print("Deletion cancelled.")
        return

    def delete_record(record: CoraRecord):
        cora_client.delete_record(record)

    run_with_threads(
        record_list.records, delete_record, args.workers, "Deleting records"
    )
    print(f"Deleted {len(record_list.records)} records of type {args.record_type}.")


if __name__ == "__main__":
    main()
