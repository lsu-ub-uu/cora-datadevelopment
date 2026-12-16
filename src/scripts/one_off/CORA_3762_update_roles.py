import logging
import xml.etree.ElementTree as ET
from common.threads import run_with_threads
from common.xml_utils import create_text, pretty_print_xml, create_group
from common.logging_config import configure_logging
from common.environment import load_environment
from common.arg_parser import create_argument_parser, common_arguments
from cora_python_client import CoraClient, CoraError, CoraRecord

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
    if not args.apply:
        logger.info("Running in dry-run mode (no changes will be applied)")

    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)

    logger.info(f"==== cora system={args.cora_url} ====")

    fix_records(cora_client, apply=args.apply, workers=args.workers)


def fix_records(cora_client: CoraClient, apply: bool, workers: int):
    output_records = cora_client.list_records(record_type="diva-output")
    logger.info(f"Number of diva-output records: {len(output_records.records)}")

    role_terms_with_repeat_id = 0
    person_role_terms_with_repeat_id = 0
    for record in output_records.records:
        person_role_term_with_repeat_id = record.data_group.findall(
            "./name[@type='personal']/role/roleTerm[@repeatId]"
        )
        role_term_with_repeat_id = record.data_group.findall(
            ".//name/role/roleTerm[@repeatId]"
        )
        role_terms_with_repeat_id += len(role_term_with_repeat_id)
        person_role_terms_with_repeat_id += len(person_role_term_with_repeat_id)

    print(f"Number of role terms with repeatId: {role_terms_with_repeat_id}")
    print(
        f"Number of person role terms with repeatId: {person_role_terms_with_repeat_id}"
    )

    results = run_with_threads(
        output_records.records,
        lambda record: fix_record(record, cora_client, apply),
        workers,
        "Updating diva-output records",
    )

    _log_summary(
        len(output_records.records),
        updated=results.count("updated"),
        failed=results.count("failed"),
        skipped=results.count("skipped"),
        apply=apply,
    )


def fix_record(record: CoraRecord, cora_client: CoraClient, apply: bool):
    record_id = record.id

    persons = record.data_group.findall("./name[@type='personal']")

    if not persons:
        logger.info(f"Skipped record {record_id}: no personal name found")
        return "skipped"

    role_terms_with_repeat_id = record.data_group.findall(
        "./name[@type='personal']/role/roleTerm[@repeatId]"
    )
    if len(role_terms_with_repeat_id) == 0:
        logger.info(f"Skipped record without role terms to migrate {record_id}")
        return "skipped"

    record_changed = False

    for person in persons:
        roles = person.findall("./role")
        if len(roles) == 0:
            logger.info(f"Skipped person without rolesin record {record_id}")
            continue

        role_terms_with_repeat_id = person.findall("./role/roleTerm[@repeatId]")
        if len(role_terms_with_repeat_id) == 0:
            logger.info(
                f"Skipped person without role terms to migrate in record {record_id}"
            )
            continue

        if len(roles) > 1:
            logger.info(f"Skipped person with multiple roles in record {record_id}")
            continue

        role = roles[0]

        role_terms = person.findall("./role/roleTerm")

        person.remove(role)

        for role_term in role_terms:
            new_role = create_group(
                "role",
                repeatId=role_term.attrib.get("repeatId"),
                children=[
                    create_text("roleTerm", role_term.text),
                ],
            )
            assert new_role is not None, "Failed to create new role element"
            person.append(new_role)
            record_changed = True

    if record_changed:
        if apply:
            try:
                cora_client.update_record(record)
                return "updated"
            except CoraError as e:
                logger.error(
                    f"Failed to update record {record_id} with data\n\n: {pretty_print_xml(record.xml)}\nError: {e}"
                )
                return "failed"
        else:
            logger.info(
                f"Dry-run mode: would update record {record_id} with data\n\n: {pretty_print_xml(record.xml)}"
            )
            return "updated"
    else:
        logger.info(f"No changes made to record {record_id}")
        return "skipped"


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


def _parse_args():
    parser = create_argument_parser(
        description="Processes fedora XML publication files for a domain, transforms them to Cora format and imports them to the specified Cora system",
        arguments=common_arguments,
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
