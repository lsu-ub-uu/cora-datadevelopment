import logging
from common.environment import load_environment
from common.logging_config import configure_logging
from common.arg_parser import create_argument_parser, common_arguments
from common.threads import run_with_threads
from cora_python_client import CoraClient, CoraError, CoraRecord

logger = logging.getLogger(__name__)


def main():
    """Update existing in prod environment output with oldRecord."""
    load_environment()
    args = _parse_args()
    configure_logging()
    logger.info("==== Begin updating diva-oldRecord with oldRecord recordLink ====")

    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)
    logger.info(f"==== Cora URL={args.cora_url} ====")

    fix_records(cora_client, workers=args.workers)


def fix_records(cora_client: CoraClient, workers: int):
    old_record_list = cora_client.list_records(record_type="diva-oldRecord")
    logger.info(f"Number of diva-oldRecord records: {len(old_record_list.records)}")

    results = run_with_threads(
        old_record_list.records,
        lambda record: fix_record(record, cora_client),
        workers,
        "Updating diva-oldRecord records",
    )
    _log_summary(
        len(old_record_list.records),
        updated=results.count("updated"),
        failed=results.count("failed"),
        skipped=results.count("skipped"),
    )


def fix_record(record: CoraRecord, cora_client: CoraClient) -> str:

    binary_record_id = record.data_group.findtext("./record/linkedRecordId")
    if not binary_record_id:
        logger.warning("Skipping record: linkedRecordId is missing")
        return "skipped"

    try:
        binary = cora_client.get_record(
            record_type="binary", record_id=binary_record_id
        )
    except CoraError as e:
        logger.error(f"Failed to get binary record: {e}")
        return "failed"

    visibility = binary.data_group.find("./recordInfo/visibility")
    assert visibility is not None, "visibility should not be None"
    visibility.text = "unpublished"

    try:
        cora_client.update_record(binary)
    except CoraError as error:
        logger.error(f"Failed to update binary record: {error}")
        return "failed"

    return "updated"


def _log_summary(total: int, updated: int, failed: int, skipped: int):
    logger.info("==================== Summary ====================")
    logger.info(f"Total diva-oldRecord records: {total}")
    logger.info(f"Updated: {updated}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Skipped: {skipped}")
    logger.info("================================================")

    print("==================== Summary ====================")
    print(f"Total diva-oldRecord records: {total}")
    print(f"Updated: {updated}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")
    print("================================================")


def _parse_args():
    parser = create_argument_parser(
        description="Update old record binaries to unpublished",
        arguments=common_arguments,
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
