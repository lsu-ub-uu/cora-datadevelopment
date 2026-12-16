import xml.etree.ElementTree as ET

import pytest
from db_to_cora.update_relations import (
    RelationMapping,
    update_relations,
)
from unittest.mock import Mock
from common.test_helper import assert_equal_for_xml_and_xml_string
from cora_python_client import CoraClient, CoraError, CoraRecord


def test_update_relations_update_failed():
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.update_record.side_effect = CoraError("Update failed")

    old_child, new_child = _create_mock_record("1", "100", parents=["2"])
    old_parent, new_parent = _create_mock_record("2", "200")

    record_mapping: list[tuple[ET.Element, CoraRecord | None]] = [
        (old_child, new_child),
        (old_parent, new_parent),
    ]

    relation_mappings = [
        RelationMapping(
            old_relation_tag="parent_id",
            new_relation_link="foo",
            new_relation_type="parent",
        ),
    ]

    with pytest.raises(CoraError, match="Update failed"):
        update_relations(
            record_mapping, relation_mappings, "diva-foo", mock_cora_client
        )


def test_update_relations():
    mock_cora_client = Mock(CoraClient)
    old_child, new_child = _create_mock_record("1", "100", parents=["2"])
    old_parent, new_parent = _create_mock_record("2", "200")

    record_mapping: list[tuple[ET.Element, CoraRecord | None]] = [
        (old_child, new_child),
        (old_parent, new_parent),
    ]

    relation_mappings = [
        RelationMapping(
            old_relation_tag="parent_id",
            new_relation_link="foo",
            new_relation_type="parent",
        ),
    ]

    update_relations(record_mapping, relation_mappings, "diva-foo", mock_cora_client)

    assert mock_cora_client.update_record.call_count == 1
    updated_record_xml = mock_cora_client.update_record.call_args.args[0].xml

    assert_equal_for_xml_and_xml_string(
        updated_record_xml,
        """
             <record>
                <data>
                    <foo>
                        <recordInfo>
                            <id>100</id>
                            <oldId>1</oldId>
                        </recordInfo>
                        <related type="parent" repeatId="0">
                            <foo>
                                <linkedRecordType>diva-foo</linkedRecordType>
                                <linkedRecordId>200</linkedRecordId>
                            </foo>
                        </related>
                    </foo>
                </data>
            </record>
        """,
    )


def test_update_relations_multiple():
    mock_cora_client = Mock(CoraClient)
    old_child, new_child = _create_mock_record(
        "1", "100", parents=["2"], earlier=["3", "4"]
    )
    old_earlier1, new_earlier1 = _create_mock_record("3", "300")
    old_earlier2, new_earlier2 = _create_mock_record("4", "400")
    old_parent, new_parent = _create_mock_record("2", "200")

    record_mapping: list[tuple[ET.Element, CoraRecord | None]] = [
        (old_child, new_child),
        (old_earlier1, new_earlier1),
        (old_earlier2, new_earlier2),
        (old_parent, new_parent),
    ]

    relation_mappings = [
        RelationMapping(
            old_relation_tag="parent_id",
            new_relation_link="foo",
            new_relation_type="parent",
        ),
        RelationMapping(
            old_relation_tag="earlier_id",
            new_relation_link="foo",
            new_relation_type="earlier",
        ),
    ]

    update_relations(record_mapping, relation_mappings, "diva-foo", mock_cora_client)

    assert mock_cora_client.update_record.call_count == 1
    updated_record_xml = mock_cora_client.update_record.call_args.args[0].xml

    assert_equal_for_xml_and_xml_string(
        updated_record_xml,
        """
        <record>
            <data>
                <foo>
                    <recordInfo>
                        <id>100</id>
                        <oldId>1</oldId>
                    </recordInfo>
                        <related type="parent" repeatId="0">
                            <foo>
                                <linkedRecordType>diva-foo</linkedRecordType>
                                <linkedRecordId>200</linkedRecordId>
                            </foo>
                        </related>
                        <related type="earlier" repeatId="0">
                            <foo>
                                <linkedRecordType>diva-foo</linkedRecordType>
                                <linkedRecordId>300</linkedRecordId>
                            </foo>
                        </related>
                        <related type="earlier" repeatId="1">
                            <foo>
                                <linkedRecordType>diva-foo</linkedRecordType>
                                <linkedRecordId>400</linkedRecordId>
                            </foo>
                        </related>
                    </foo>
                </data>
            </record>
        """,
    )


def _create_mock_record(
    old_id: str,
    new_id: str,
    parents: list[str] = [],
    earlier: list[str] = [],
) -> tuple[ET.Element, CoraRecord]:
    old = ET.fromstring(f"""
        <record>
            <old_id>{old_id}</old_id>
        </record>
    """)

    if len(parents) > 0:
        parent_org = ET.Element("parent_id")
        parent_org.text = ",".join(parents)
        old.append(parent_org)

    if len(earlier) > 0:
        earlier_org = ET.Element("earlier_id")
        earlier_org.text = ",".join(earlier)
        old.append(earlier_org)

    new = CoraRecord(
        ET.fromstring(f"""
            <record>
                <data>
                    <foo>
                        <recordInfo>
                            <id>{new_id}</id>
                            <oldId>{old_id}</oldId>
                        </recordInfo>
                    </foo>
                </data>
            </record>
        """)
    )

    return old, new
