import xml.etree.ElementTree as ET

from cora_python_client import CoraClient
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from common.common_data import create_record_link
from common.xml_utils import append_if_value, create_group, create_text
from fedora_to_cora.transform.identifiers.create_identifier import create_identifier

DIVA_JOURNAL_RECORD_TYPE = "diva-journal"


def create_related_item_type_journal(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element]:

    journals = []

    controlled_journal = _create_controlled_journal(source_record, cora_client)
    uncontrolled_journal = _create_uncontrolled_journal(source_record)

    if controlled_journal is not None:
        append_if_value(controlled_journal, _create_part(source_record))
        journals.append(controlled_journal)

    if uncontrolled_journal is not None:
        append_if_value(uncontrolled_journal, _create_part(source_record))
        journals.append(uncontrolled_journal)

    return journals


def _create_uncontrolled_journal(source_record: ET.Element) -> ET.Element | None:
    uncontrolled_journal = source_record.find("./uncontrolledJournal")

    if uncontrolled_journal is None:
        return None

    journal_name_uncontrolled = uncontrolled_journal.findtext(
        "./journalNameUncontrolled"
    )
    printed_issn = uncontrolled_journal.findtext("./printedIssn")
    electronic_issn = uncontrolled_journal.findtext("./electronicIssn")

    return create_group(
        "relatedItem",
        type="journal",
        otherType="text",
        children=[
            create_group(
                "titleInfo", [create_text("title", journal_name_uncontrolled)]
            ),
            create_text("identifier", printed_issn, type="issn", displayLabel="pissn"),
            create_text(
                "identifier", electronic_issn, type="issn", displayLabel="eissn"
            ),
        ],
    )


def _create_controlled_journal(source_record: ET.Element, cora_client: CoraClient):
    journal_old_id = source_record.findtext("./journal/journalId")
    if journal_old_id is None or journal_old_id.strip() == "":
        return None

    return create_group(
        "relatedItem",
        type="journal",
        otherType="link",
        children=[
            create_record_link(
                name_in_data="journal",
                record_type=DIVA_JOURNAL_RECORD_TYPE,
                record_id=get_cora_id_by_old_id(
                    journal_old_id,
                    record_type=DIVA_JOURNAL_RECORD_TYPE,
                    cora_client=cora_client,
                ),
            )
        ],
    )


def _create_part(source_record: ET.Element) -> ET.Element | None:

    return create_group(
        "part",
        [
            create_group(
                "detail",
                type="volume",
                children=[
                    create_text("number", value=source_record.findtext("./volume"))
                ],
            ),
            create_group(
                "detail",
                type="issue",
                children=[
                    create_text("number", value=source_record.findtext("./issueNumber"))
                ],
            ),
            create_group(
                "detail",
                type="artNo",
                children=[
                    create_text("number", value=source_record.findtext("./articleId"))
                ],
            ),
            create_group(
                "extent",
                children=[
                    create_text("start", value=source_record.findtext("./startPage")),
                    create_text("end", value=source_record.findtext("./endPage")),
                ],
            ),
        ],
    )
