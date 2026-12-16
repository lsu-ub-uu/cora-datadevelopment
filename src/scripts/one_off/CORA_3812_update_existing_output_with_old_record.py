import xml.etree.ElementTree as ET
import logging
from pathlib import Path
from common.common_data import create_record_link, read_source_xml
from common.environment import load_environment
from common.logging_config import configure_logging
from common.arg_parser import create_argument_parser, common_arguments
from common.threads import run_with_threads
from common.xml_utils import pretty_print_xml
from cora_python_client import CoraClient, CoraError, CoraRecord
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from fedora_to_cora.migrate_old_record import (
    old_record_migrate,
)

logger = logging.getLogger(__name__)


def main():
    """Update existing in prod environment output with oldRecord."""
    load_environment()
    args = _parse_args()
    configure_logging()
    logger.info("==== Begin updating diva-output with oldRecord recordLink ====")
    if not args.apply:
        logger.info("Running in dry-run mode (no changes will be applied)")

    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)
    logger.info(f"==== Cora URL={args.cora_url} ====")

    fix_records(
        cora_client, apply=args.apply, xml_dir=args.xml_dir, workers=args.workers
    )


def fix_records(cora_client: CoraClient, apply: bool, xml_dir: str, workers: int):
    output_record_list = cora_client.list_records(record_type="diva-output")
    logger.info(f"Number of diva-output records: {len(output_record_list.records)}")

    results = run_with_threads(
        output_record_list.records,
        lambda record: fix_record(record, cora_client, apply, xml_dir),
        workers,
        "Updating diva-output records",
    )
    _log_summary(
        len(output_record_list.records),
        updated=results.count("updated"),
        failed=results.count("failed"),
        skipped=results.count("skipped"),
        apply=apply,
    )


def fix_record(
    record: CoraRecord, cora_client: CoraClient, apply: bool, xml_dir: str
) -> str:
    output = record.data_group

    old_id = output.findtext("./recordInfo/oldId")
    if old_id is None:
        logger.info(
            f"old_id is missing in the output record with id "
            f"{output.findtext('./recordInfo/id')}"
        )
        return "skipped"

    try:
        old_record_xml = _get_old_record_xml(old_id, xml_dir)
    except FileNotFoundError:
        logger.warning(
            f"Skipping output {old_id}: old record XML not found at {Path(xml_dir) / f'{old_id}.xml'}"
        )
        return "skipped"

    if not apply:
        logger.info(
            f"Dry-run mode: would create an old record and link it to output {old_id}"
        )
        return "updated"

    migration_result = old_record_migrate(old_record_xml, cora_client)
    if migration_result.status == "FAILED":
        logger.error(
            f"Failed to create old record for {old_id}: {migration_result.error}"
        )
        return "failed"
    record_id = migration_result.cora_old_record_id
    if migration_result.status == "SKIPPED":
        record_id = get_cora_id_by_old_id(
            old_id, record_type="diva-oldRecord", cora_client=cora_client
        )
    assert record_id is not None, "Created old record should have an ID"

    update_record_info_with_old_record_link(record_id, output)
    try:
        cora_client.update_record(record)
    except CoraError as error:
        logger.error(
            f"Failed to update record {old_id} with data\n\n: "
            f"{pretty_print_xml(record.xml)}\nError: {error}"
        )
        return "failed"

    logger.info(f"Updated output {old_id} with old record {record_id}")
    return "updated"


def _log_summary(total: int, updated: int, failed: int, skipped: int, apply: bool):
    logger.info("==================== Summary ====================")
    logger.info(f"Total diva-output records: {total}")
    logger.info(
        f"Not updated (dry-run mode): {updated}" if not apply else f"Updated: {updated}"
    )
    logger.info(f"Failed: {failed}")
    logger.info(f"Skipped: {skipped}")
    logger.info("================================================")

    print("==================== Summary ====================")
    print(f"Total diva-output records: {total}")
    print(
        f"Not updated (dry-run mode): {updated}" if not apply else f"Updated: {updated}"
    )
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")
    print("================================================")


def update_record_info_with_old_record_link(
    cora_old_record_id: str, output: ET.Element
):
    assert output is not None, "record should not be None"
    assert cora_old_record_id is not None, "pid should not be None"

    record_info = output.find("./recordInfo")
    assert record_info is not None, "recordInfo should not be None"
    old_record_tag = create_record_link(
        "oldRecord", "diva-oldRecord", cora_old_record_id
    )
    assert old_record_tag is not None, "old_record_tag should not be None"
    record_info.append(old_record_tag)


def _get_old_record_xml(old_id: str, xml_dir: str) -> ET.Element:
    old_record_path = Path(xml_dir) / f"{old_id}.xml"
    return read_source_xml(old_record_path)


def _parse_args():
    parser = create_argument_parser(
        description="Processes fedora XML publication files for a domain, transforms them to Cora format and imports them to the specified Cora system",
        arguments={
            "--xml-dir": {
                "help": "Directory containing XML files to process",
                "required": True,
            },
            **common_arguments,
        },
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
