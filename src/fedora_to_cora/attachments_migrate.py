from typing import Tuple
import xml.etree.ElementTree as ET
import copy
import logging
from cora_python_client import CoraClient, CoraRecord, CoraError
from fedora_to_cora.binary_migrate import migrate_binary
from fedora_to_cora.transform.get_validation_type import (
    get_validation_type_from_fedora_record,
)
from fedora_to_cora.transform.binary.binary_record_transform import (
    binary_record_transform,
)
from fedora_to_cora.transform.attachment_transform import attachment_transform
from common.xml_utils import (
    append_if_value,
    create_group,
    create_text,
    pretty_print_xml,
)

logger = logging.getLogger(__name__)


def attachments_migrate(
    source_record: ET.Element,
    cora_record: CoraRecord,
    cora_client: CoraClient,
    *,
    fedora_url: str | None = "",
) -> Tuple[bool, list[str] | None]:
    created_binary_records: list[CoraRecord] = []
    record_to_update = copy.deepcopy(cora_record)
    output = record_to_update.data_group
    cora_record_id = cora_record.id
    assert cora_record_id is not None, "CORA record ID not found in output record"
    assert output is not None, "Output element not found in created record"

    errors = []
    attachments = source_record.findall("./attachments/attachment")
    if len(attachments) > 0:
        attachments_group = ET.SubElement(output, "attachments")
        append_if_value(attachments_group, _create_reviewed(source_record))
        append_if_value(attachments_group, _create_note(source_record))
        host_record = _create_host_record(cora_record_id)
        for attachment in _sort_by_order(attachments):
            if attachment.findtext("./deleted") == "true":
                logger.info(
                    f"🗑️ Skipping deleted attachment {attachment.findtext('./fileName')} for record with old id {source_record.findtext('./pid')}"
                )
                continue

            attachment, error = _migrate_attachment(
                attachment,
                cora_client,
                created_binary_records,
                source_record,
                host_record,
                fedora_url=fedora_url,
            )
            if attachment is not None:
                attachments_group.append(attachment)
            if error is not None:
                errors.append(error)

        if not errors and len(attachments_group.findall("./attachment")) > 0:
            try:
                cora_client.update_record(record_to_update)
                logger.info(
                    f"✅ Successfully migrated {len(attachments_group.findall('./attachment'))} attachments for record with old id {source_record.findtext('./pid')}"
                )
            except CoraError as e:
                logger.error(
                    f"❌ Failed to update record with attachments for record with old id {source_record.findtext('./pid')}: {str(e)}\nUpdate request body:\n{pretty_print_xml(record_to_update.xml)}"
                )
                errors.append(str(e))
                _roll_back_binary_records(created_binary_records, cora_client)
        else:
            logger.error(
                "❌ Errors occurred during attachment migration, rolling back created binary records."
            )
            _roll_back_binary_records(created_binary_records, cora_client)

    success = len(errors) == 0
    errors = errors if errors else None

    return success, errors


def _roll_back_binary_records(
    created_binary_records: list[CoraRecord], cora_client: CoraClient
):
    for binary_record in created_binary_records:
        cora_client.delete_record(binary_record)


def _migrate_attachment(
    attachment: ET.Element,
    cora_client: CoraClient,
    created_binary_records: list[CoraRecord],
    source_record: ET.Element,
    host_record: ET.Element,
    *,
    fedora_url: str | None = "",
) -> Tuple[ET.Element | None, str | None]:
    pid = source_record.findtext("./pid")
    file_name = attachment.findtext("./fileName")
    assert pid is not None and file_name is not None

    binary_record = binary_record_transform(attachment, host_record)

    try:
        created_binary_record = cora_client.create_record(
            binary_record,
            record_type="binary",
        )
    except CoraError as e:
        logger.error(
            f"❌ Failed to create binary record for attachment {attachment.findtext('./name')}: {str(e)}\nCreate request body:\n{pretty_print_xml(binary_record)}"
        )
        return None, str(e)

    created_binary_records.append(created_binary_record)

    try:
        migrate_binary(
            created_binary_record.xml,
            pid=pid,
            file_name=file_name,
            cora_client=cora_client,
            fedora_url=fedora_url,
        )
    except Exception as e:
        logger.error(f"🥵 [PID {pid}] Error migrating binary: {e}")
        return None, str(e)

    validation_type = get_validation_type_from_fedora_record(source_record)
    assert validation_type is not None

    cora_attachment = attachment_transform(
        attachment,
        validation_type=validation_type,
        binary_record_id=created_binary_record.id,
    )
    return cora_attachment, None


def _sort_by_order(attachments: list[ET.Element]) -> list[ET.Element]:
    return sorted(
        attachments, key=lambda attachment: attachment.findtext("./order") or ""
    )


def _create_host_record(cora_record_id: str) -> ET.Element:
    host_record = create_group(
        "hostRecord",
        children=[
            create_text("linkedRecordType", value="diva-output"),
            create_text("linkedRecordId", value=cora_record_id),
        ],
    )
    assert host_record is not None
    return host_record


def _create_note(source_record: ET.Element) -> ET.Element | None:
    file_upload_message = source_record.findtext(
        "./administrativeInfo/fileUploadMessage"
    )
    if file_upload_message is not None and file_upload_message.strip() != "":
        return create_text(
            "note",
            type="attachment",
            value=file_upload_message,
        )


def _create_reviewed(source_record: ET.Element) -> ET.Element | None:
    attachments = source_record.findall("./attachments/attachment")

    is_waiting_for_review = any(
        _is_attachment_waiting_for_review(attachment) for attachment in attachments
    )

    return create_text("reviewed", "false" if is_waiting_for_review else "true")


def _is_attachment_waiting_for_review(attachment: ET.Element) -> bool:
    to_be_published = attachment.findtext("./toBePublished")
    to_be_archived = attachment.findtext("./toBeArchived")
    temp_available_from = attachment.findtext("./tempAvailableFrom")

    return (
        to_be_published == "true"
        or to_be_archived == "true"
        or temp_available_from is not None
    )
