from copy import deepcopy
from common.arg_parser import create_argument_parser, common_arguments
from common.environment import load_environment
from common.logging_config import configure_logging
from common.threads import run_with_threads
from cora_python_client import CoraClient, CoraError, CoraRecord

unique_constraint_paths = [
    "./data/*/recordInfo/oldId",
    "./data/organisation/identifier[@type='organisationNumber']",
]


def main():
    """
    This script is a one-off utility to fix records of a specified type that have an oldId of "0" by
    creating a new record with the same data but without the oldId, updating all incoming links from diva-output records to point to the new record,
    and then deleting the original record. It also handles removing and restoring unique constraint values to avoid conflicts during the process.
    """

    load_environment()
    print("Updating record links...")
    args = _parse_args()
    configure_logging()
    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)

    original_record = cora_client.get_record(
        record_type=args.record_type, record_id=args.old_record_id
    )
    record_copy = _copy_as_new_without_record_info_id(original_record)

    removed_unique_constraints = _remove_and_remember_unique_constraints(
        record_copy, unique_constraint_paths
    )
    old_id = original_record.data_group.findtext("./recordInfo/oldId")

    print(f"Fetched original record with old ID {old_id}")
    assert old_id is not None, "Old ID not found in original record"

    print("Creating copy of original record with new ID...")
    new_record_data = record_copy.data_group
    assert new_record_data is not None, "New record data not found"
    try:
        new_record = cora_client.create_record(
            new_record_data, record_type=args.record_type
        )
    except CoraError as error:
        print("Failed to create new record:", error)
        return

    print("New record created with ID:", new_record.id)
    new_record_id = new_record.id

    print("Fetching incoming links to the original record...")
    incoming_links = cora_client.get_incoming_links(original_record).records
    assert all(
        link.from_record_type == "diva-output"
        for link in incoming_links
    ), "Not all incoming links are diva-output"

    print("Found", len(incoming_links), "incoming links from diva-output records")

    output_record_ids = [
        link.from_record_id for link in incoming_links
    ]

    results = run_with_threads(
        output_record_ids,
        lambda record_id: _update_diva_output(
            cora_client,
            record_id,
            args.old_record_id,
            new_record_id,
            args.record_link_path,
        ),
        args.workers,
        "Updating diva-output records",
    )

    print(
        f"Finished updating links. {sum(error is None for _, error in results)} out of "
        f"{len(results)} records updated successfully."
    )

    for _, error in results:
        if error is not None:
            print("Failed to update diva-output record:", error)

    print("Deleting original record...")
    cora_client.delete_record(original_record)

    print("Restoring unique constraint values to new record...")
    new_record = cora_client.get_record(
        record_type=args.record_type, record_id=new_record_id
    )
    _restore_removed_unique_constraints(new_record, removed_unique_constraints)
    try:
        cora_client.update_record(new_record)
        print("Successfully updated new record with removed unique constraint values")
    except CoraError as error:
        print(
            "Failed to update new record with removed unique constraint values:",
            error,
        )

    print("Record link update process completed.")


def _update_diva_output(
    cora_client: CoraClient,
    output_id: str,
    old_record_id: str,
    new_record_id: str,
    record_link_path: str,
):
    record = cora_client.get_record(record_type="diva-output", record_id=output_id)
    for link in record.xml.findall(record_link_path):
        if link.text == old_record_id:
            link.text = new_record_id

    try:
        cora_client.update_record(record)
        return True, None
    except CoraError as error:
        return False, error


def _copy_as_new_without_record_info_id(record: CoraRecord) -> CoraRecord:
    record_copy = CoraRecord(deepcopy(record.xml))

    copied_record_info = record_copy.data_group.find("./recordInfo")
    assert copied_record_info is not None, "Copied record info not found"

    for tag in ("id", "type", "createdBy", "tsCreated", "updated"):
        element = copied_record_info.find(f"./{tag}")
        if element is not None:
            copied_record_info.remove(element)

    return record_copy


def _remove_and_remember_unique_constraints(record: CoraRecord, paths):
    removed_elements_by_path = {}

    for path in paths:
        parent_path, tag = path.rsplit("/", 1)
        removed_elements = []

        for parent_index, parent in enumerate(record.xml.findall(parent_path)):
            for element in list(parent.findall(tag)):
                removed_elements.append((parent_index, deepcopy(element)))
                parent.remove(element)

        removed_elements_by_path[path] = removed_elements

    return removed_elements_by_path


def _restore_removed_unique_constraints(record: CoraRecord, removed_elements_by_path):
    for path, removed_elements in removed_elements_by_path.items():
        if not removed_elements:
            continue

        parent_path, _ = path.rsplit("/", 1)
        parents = record.xml.findall(parent_path)
        assert parents, f"Parent path not found for restoring removed elements: {path}"

        for parent_index, element in removed_elements:
            assert parent_index < len(
                parents
            ), f"Parent index out of range while restoring path: {path}"
            parents[parent_index].append(deepcopy(element))


def _parse_args():
    parser = create_argument_parser(
        description="Processes fedora XML publication files for a domain, transforms them to Cora format and imports them to the specified Cora system",
        arguments={
            **common_arguments,
            "--record-type": {
                "help": "The type of record to update links for",
            },
            "--old-record-id": {
                "help": "The ID of the record to update links for",
            },
            "--record-link-path": {
                "default": "./data/output/subject/topic/linkedRecordId",
                "help": "The XML path to the record link elements in diva-output records",
            },
        },
    )
    # ./data/output/name/affiliation/organisation/linkedRecordId
    return parser.parse_args()


if __name__ == "__main__":
    main()
