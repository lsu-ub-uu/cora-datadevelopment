import logging
from common.threads import run_with_threads
from common.xml_utils import create_text, pretty_print_xml, create_group
from common.logging_config import configure_logging
from common.environment import load_environment
from cora_python_client import CoraClient, CoraError, CoraRecord
from common.arg_parser import create_argument_parser, common_arguments

logger = logging.getLogger(__name__)


def main():
    """
    Updates subject elements with authority 'diva' in diva-output records according to change model.

    Removes the original subject element and creates new subject elements
    for each topic under the original subject.
    """
    load_environment()
    args = _parse_args()
    configure_logging()

    logger.info("==== Begin updating diva-output subject authority model ====")
    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)
    logger.info(f"==== Cora URL={args.cora_url} ====")

    fix_records(cora_client, workers=args.workers)


def fix_records(cora_client: CoraClient, workers: int):
    output_record_list = cora_client.list_records(record_type="diva-output")
    logger.info(f"Number of diva-output records: {len(output_record_list.records)}")

    results = run_with_threads(
        output_record_list.records,
        lambda record: _fix_record(record, cora_client),
        workers,
        "Updating diva-output records",
    )

    _log_summary(
        len(output_record_list.records),
        updated=results.count("updated"),
        failed=results.count("failed"),
        skipped=results.count("skipped"),
    )


def _fix_record(record: CoraRecord, cora_client: CoraClient):
    record_id = record.id
    output = record.data_group

    subject = output.find("./subject[@authority='diva']")
    if subject is None:
        logger.info(f"Skipped record {record_id}: no subject with authority diva")
        return "skipped"

    if subject.attrib.get("repeatId") is not None:
        logger.info(f"Skipped already migrated record {record_id}")
        return "skipped"

    topics = output.findall("./subject[@authority='diva']/topic")

    output.remove(subject)

    for i, topic in enumerate(topics):
        linked_record_id = topic.findtext("./linkedRecordId")
        new_subject = create_group(
            "subject",
            authority="diva",
            repeatId=str(i),
            children=[
                create_group(
                    "topic",
                    children=[
                        create_text("linkedRecordType", "diva-subject"),
                        create_text("linkedRecordId", linked_record_id),
                    ],
                )
            ],
        )
        assert new_subject is not None, "Failed to create new subject element"
        output.append(new_subject)

    logger.debug(f"Transformed record {record_id}: {pretty_print_xml(record.xml)}")
    try:
        cora_client.update_record(record)
        return "updated"
    except CoraError as error:
        logger.error(f"Failed to update record {record_id}: {error}")
        return "failed"


def _log_summary(total: int, updated: int, failed: int, skipped: int):
    logger.info("==================== Summary ====================")
    logger.info(f"Total diva-output records: {total}")
    logger.info(f"Updated: {updated}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Skipped: {skipped}")
    logger.info("================================================")


def _parse_args():
    parser = create_argument_parser(
        description="Processes fedora XML publication files for a domain, transforms them to Cora format and imports them to the specified Cora system",
        arguments=common_arguments,
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
