import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch
import pytest
from common.test_helper import assert_equal_for_xml_and_xml_string
from common.xml_validate import XMLValidationError
from cora_python_client import (
    CoraClient,
    CoraConflictError,
    CoraError,
    CoraRecord,
    CoraTransportError,
    CoraValidationError,
)
from fedora_to_cora.output_migrate import (
    output_migrate,
)
from fedora_to_cora.output_migration_result import OutputRelation


@pytest.mark.parametrize("classic_quality", [False, True])
def test_old_record_link_exists_before_validation_and_creation(
    monkeypatch, classic_quality
):
    from fedora_to_cora import output_migrate as module

    mock_cora_client = Mock(CoraClient)
    source_record = ET.fromstring("<publication><pid>diva2:123</pid></publication>")
    transformed = ET.fromstring("""
        <output><recordInfo>
            <validationType><linkedRecordType>validationType</linkedRecordType><linkedRecordId>publication_report</linkedRecordId></validationType>
            <oldRecord><linkedRecordType>diva-oldRecord</linkedRecordType><linkedRecordId>existing-old-record</linkedRecordId></oldRecord>
        </recordInfo><dataQuality>2026</dataQuality></output>
    """)
    monkeypatch.setattr(module, "validate_xml", Mock())
    monkeypatch.setattr(
        module, "transform_to_cora_output", Mock(return_value=transformed)
    )
    if classic_quality:
        mock_cora_client.validate_record.side_effect = [
            CoraValidationError(["Invalid field"]),
            None,
        ]
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>output:123</id></recordInfo></output></data></record>"
        )
    )
    old_migrate = Mock(side_effect=AssertionError("Must not create old records"))
    monkeypatch.setattr(
        "fedora_to_cora.migrate_old_record.old_record_migrate", old_migrate
    )
    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == ("CLASSIC_QUALITY" if classic_quality else "SUCCESS")
    assert (
        mock_cora_client.validate_record.call_args_list[0]
        .args[0]
        .findtext("recordInfo/oldRecord/linkedRecordId")
        == "existing-old-record"
    )
    assert (
        mock_cora_client.create_record.call_args.args[0].findtext(
            "recordInfo/oldRecord/linkedRecordId"
        )
        == "existing-old-record"
    )
    assert (
        mock_cora_client.create_record.call_args.kwargs["record_type"] == "diva-output"
    )
    old_migrate.assert_not_called()
    mock_cora_client.update_record.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_with_apply_false(mock_validate_xml, mock_transform):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
            </recordInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    result = output_migrate(source_record, mock_cora_client, apply=False)

    assert result.status == "SUCCESS"
    assert result.cora_id is None
    assert result.relations == []
    assert result.errors is None

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_cora_client.create_record.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_success_migrate_with_apply_true_and_with_binaries_true(
    mock_validate_xml,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <titleInfo>Test Publication</titleInfo>
            <oldId>diva2:12345</oldId>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_created_record = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )
    mock_cora_client.create_record.return_value = mock_created_record

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=True
    )

    assert result.status == "SUCCESS"
    assert result.cora_id == "123"
    assert result.errors is None

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_cora_client.create_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_attachments_migrate.assert_called_once_with(
        source_record, mock_created_record, mock_cora_client, fedora_url=""
    )
    mock_cora_client.update_record.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.validate_xml")
@patch("fedora_to_cora.output_migrate.create_relations")
def test_success_migrate_with_apply_true_and_with_binaries_true_with_relations(
    mock_create_relations,
    mock_validate_xml,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <titleInfo>Test Publication</titleInfo>
            <oldId>diva2:12345</oldId>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_relations = [OutputRelation(type="constituent", pid="someOtherPid")]

    mock_create_relations.return_value = mock_relations

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=True
    )

    assert result.status == "SUCCESS"
    assert result.cora_id == "123"
    assert result.relations == mock_relations
    assert result.errors is None


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_success_migrate_with_apply_true_and_with_binaries_false(
    mock_validate_xml,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <titleInfo>Test Publication</titleInfo>
            <oldId>diva2:12345</oldId>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=False
    )

    assert result.status == "SUCCESS"
    assert result.cora_id == "123"
    assert result.relations == []
    assert result.errors is None

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_cora_client.create_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_attachments_migrate.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.validate_xml")
@patch("fedora_to_cora.output_migrate.create_relations")
def test_success_migrate_with_apply_true_and_with_binaries_false_with_relations(
    mock_create_relations,
    mock_validate_xml,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <titleInfo>Test Publication</titleInfo>
            <oldId>diva2:12345</oldId>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_relations = [OutputRelation(type="constituent", pid="diva2:12345")]
    mock_create_relations.return_value = mock_relations

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=False
    )

    assert result.status == "SUCCESS"
    assert result.cora_id == "123"
    assert result.relations == mock_relations
    assert result.errors is None


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_rollback_when_failed_to_migrate_attachment(
    mock_validate_xml,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <titleInfo>Test Publication</titleInfo>
            <oldId>diva2:12345</oldId>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_created_record = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )
    mock_cora_client.create_record.return_value = mock_created_record

    mock_attachments_migrate.return_value = (False, ["Failed to upload file"])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=True
    )

    assert result.status == "FAILED"
    assert result.cora_id == None
    assert result.relations == []
    assert result.errors == ["Failed to upload file"]
    mock_cora_client.delete_record.assert_called_once_with(mock_created_record)


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_output_migration_does_not_create_old_records(
    mock_validate_xml,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)
    source_record = ET.fromstring("<publication><pid>diva2:12345</pid></publication>")
    mock_transform.return_value = ET.Element("record")
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == "SUCCESS"
    assert result.errors is None


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_with_classic_quality_apply_false(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    expected_errors = ["Missing required field", "Invalid format"]
    mock_cora_client.validate_record.side_effect = [
        CoraValidationError(expected_errors),
        None,
    ]
    mock_pretty_print.return_value = "pretty printed xml"

    result = output_migrate(source_record, mock_cora_client, apply=False)

    assert result.status == "CLASSIC_QUALITY"
    assert result.errors == expected_errors
    assert result.cora_id == None
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    assert mock_cora_client.validate_record.call_count == 2

    mock_cora_client.create_record.assert_not_called()

    # Assert classic quality record was validated
    validated_output = mock_cora_client.validate_record.call_args_list[1].args[0]
    assert_equal_for_xml_and_xml_string(
        validated_output,
        """
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>classic_publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>classic</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.Record created with dataQuality "classic" due to validation errors during migration from DiVA Classic. Validation errors:- Missing required field- Invalid format</note>
            </adminInfo>
        </record>
        """,
    )


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_with_classic_quality_without_binaries(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    expected_errors = ["Missing required field", "Invalid format"]
    mock_cora_client.validate_record.side_effect = CoraValidationError(expected_errors)
    mock_pretty_print.return_value = "pretty printed xml"

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == "CLASSIC_QUALITY"
    assert result.errors == expected_errors
    assert result.cora_id == "123"
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    # Check that pretty_print_xml was called
    mock_pretty_print.assert_called_once()

    assert mock_cora_client.create_record.call_count == 1
    created_output = mock_cora_client.create_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        created_output,
        """
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>classic_publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>classic</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.Record created with dataQuality "classic" due to validation errors during migration from DiVA Classic. Validation errors:- Missing required field- Invalid format</note>
            </adminInfo>
        </record>
        """,
    )


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
@patch("fedora_to_cora.output_migrate.create_relations")
def test_migrate_with_classic_quality_without_binaries_with_relations(
    mock_create_relations,
    mock_validate_xml,
    mock_pretty_print,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    expected_errors = ["Missing required field", "Invalid format"]
    mock_cora_client.validate_record.side_effect = CoraValidationError(expected_errors)
    mock_pretty_print.return_value = "pretty printed xml"

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )

    mock_relations = [
        OutputRelation("constituent", "123"),
        OutputRelation("related", "456"),
    ]
    mock_create_relations.return_value = mock_relations

    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == "CLASSIC_QUALITY"
    assert result.errors == expected_errors
    assert result.cora_id == "123"
    assert result.relations == mock_relations


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_classic_quality_with_apply_true_and_with_binaries_true(
    mock_validate_xml,
    mock_pretty_print,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    expected_errors = ["Missing required field", "Invalid format"]
    mock_cora_client.validate_record.side_effect = CoraValidationError(expected_errors)

    mock_pretty_print.return_value = "pretty printed xml"

    mock_created_record = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )
    mock_cora_client.create_record.return_value = mock_created_record

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=True
    )

    assert result.status == "CLASSIC_QUALITY"
    assert result.errors == expected_errors
    assert result.cora_id == "123"
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    assert mock_cora_client.create_record.call_count == 1
    created_output = mock_cora_client.create_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        created_output,
        """
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>classic_publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>classic</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.Record created with dataQuality "classic" due to validation errors during migration from DiVA Classic. Validation errors:- Missing required field- Invalid format</note>
            </adminInfo>
        </record>
        """,
    )

    mock_attachments_migrate.assert_called_once_with(
        source_record, mock_created_record, mock_cora_client, fedora_url=""
    )


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_classic_quality_with_binaries_forwards_fedora_url(
    mock_validate_xml,
    mock_pretty_print,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)
    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:707087</pid>
        </publication>
        """)
    mock_transform.return_value = ET.fromstring("""
        <record>
            <recordInfo>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
        </record>
        """)
    mock_cora_client.validate_record.side_effect = CoraValidationError(
        ["Missing required field"]
    )
    mock_pretty_print.return_value = "pretty printed xml"
    mock_created_record = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )
    mock_cora_client.create_record.return_value = mock_created_record
    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record,
        mock_cora_client,
        apply=True,
        with_binaries=True,
        fedora_url="http://fedora.example:8088",
    )

    assert result.status == "CLASSIC_QUALITY"
    mock_attachments_migrate.assert_called_once_with(
        source_record,
        mock_created_record,
        mock_cora_client,
        fedora_url="http://fedora.example:8088",
    )


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.attachments_migrate")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
@patch("fedora_to_cora.output_migrate.create_relations")
def test_migrate_classic_quality_with_apply_true_and_with_binaries_true_with_relations(
    mock_create_relations,
    mock_validate_xml,
    mock_pretty_print,
    mock_attachments_migrate,
    mock_transform,
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>diva2:12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    expected_errors = ["Missing required field", "Invalid format"]
    mock_cora_client.validate_record.side_effect = CoraValidationError(expected_errors)

    mock_pretty_print.return_value = "pretty printed xml"

    mock_created_record = CoraRecord(
        ET.fromstring(
            "<record><data><output><recordInfo><id>123</id></recordInfo></output></data></record>"
        )
    )
    mock_cora_client.create_record.return_value = mock_created_record

    mock_relations = [OutputRelation("constituent", "456")]
    mock_create_relations.return_value = mock_relations

    mock_attachments_migrate.return_value = (True, [])

    result = output_migrate(
        source_record, mock_cora_client, apply=True, with_binaries=True
    )

    assert result.status == "CLASSIC_QUALITY"
    assert result.errors == expected_errors
    assert result.cora_id == "123"
    assert result.relations == mock_relations

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    assert mock_cora_client.create_record.call_count == 1
    created_output = mock_cora_client.create_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        created_output,
        """
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>classic_publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>classic</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.Record created with dataQuality "classic" due to validation errors during migration from DiVA Classic. Validation errors:- Missing required field- Invalid format</note>
            </adminInfo>
        </record>
        """,
    )

    mock_attachments_migrate.assert_called_once_with(
        source_record, mock_created_record, mock_cora_client, fedora_url=""
    )


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_with_classic_quality_failure(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_cora_client.validate_record.side_effect = CoraValidationError(
        ["Missing required field", "Invalid format"]
    )
    mock_pretty_print.return_value = "pretty printed xml"

    mock_cora_client.create_record.side_effect = CoraError("Failed to create record")

    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == "FAILED"
    assert result.errors == [
        "CoraError: Failed to create record",
    ]
    assert result.cora_id is None
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    assert mock_cora_client.create_record.call_count == 1


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_skip_due_to_duplicate(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_cora_client.validate_record.side_effect = CoraValidationError(
        [
            "A record matching the unique rule with [key: oldId, value: 12345] already exists in the system"
        ]
    )
    result = output_migrate(source_record, mock_cora_client, apply=False)

    assert result.status == "SKIPPED"
    assert result.errors == [
        "A record with the same oldId already exists in the system"
    ]
    assert result.cora_id is None
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    mock_cora_client.create_record.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_migrate_skip_due_to_duplicate_from_create_classic_quality(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    mock_cora_client.validate_record.side_effect = CoraValidationError(
        ["Some unrelated error"]
    )
    mock_cora_client.create_record.side_effect = CoraConflictError(
        409,
        "The record could not be created as it fails unique validation with the following 2 error messages: [A record matching the unique rule with [key: oldId, value: 12345] already exists in the system, A record matching the unique rule with [key: urn, value: urn:nbn:se:norden:org:diva-331] already exists in the system]",
    )

    result = output_migrate(source_record, mock_cora_client, apply=True)

    assert result.status == "SKIPPED"
    assert result.errors == [
        "A record with the same oldId already exists in the system"
    ]
    assert result.cora_id is None
    assert result.relations == []

    mock_transform.assert_called_once_with(source_record, mock_cora_client)

    mock_cora_client.validate_record.assert_called_once_with(
        mock_cora_output,
        record_type="diva-output",
    )

    assert mock_cora_client.create_record.call_count == 1


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.pretty_print_xml")
@patch(
    "fedora_to_cora.output_migrate.validate_xml",
)
def test_migrate_input_validation_failed(
    mock_validate_xml, mock_pretty_print, mock_transform
):
    mock_validate_xml.side_effect = XMLValidationError("invalid xml")

    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    mock_cora_output = ET.fromstring("""
        <record>
            <recordInfo>
                <id>test-id</id>
                <validationType>
                    <linkedRecordType>validationType</linkedRecordType>
                    <linkedRecordId>publication_report</linkedRecordId>
                </validationType>
            </recordInfo>
            <dataQuality>2026</dataQuality>
            <adminInfo>
                <note type="internal">Some internal note.</note>
            </adminInfo>
        </record>
        """)

    mock_transform.return_value = mock_cora_output

    result = output_migrate(source_record, mock_cora_client, apply=False)

    assert result.status == "INPUT_VALIDATION_FAILED"
    assert result.errors == ["invalid xml"]
    assert result.cora_id is None
    assert result.relations == []

    mock_transform.assert_not_called()
    mock_cora_client.validate_record.assert_not_called()
    mock_cora_client.create_record.assert_not_called()


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_returns_failure_when_transform_to_cora_raises_exception(
    mock_validate_xml, mock_transform
):
    mock_transform.side_effect = Exception("transform error")

    mock_cora_client = Mock(CoraClient)

    source_record = ET.fromstring("""
        <publication>
            <pid>12345</pid>
            <title>Test Publication</title>
        </publication>
        """)

    result = output_migrate(source_record, mock_cora_client, apply=False)

    assert result.status == "FAILED"
    assert result.errors == ["Failed to transform to cora output: transform error"]
    assert result.cora_id is None
    assert result.relations == []
    mock_transform.assert_called_once_with(source_record, mock_cora_client)


@patch("fedora_to_cora.output_migrate.transform_to_cora_output")
@patch("fedora_to_cora.output_migrate.validate_xml")
def test_returns_failure_when_validation_request_fails(
    mock_validate_xml, mock_transform
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.validate_record.side_effect = CoraTransportError(
        "Connection failed"
    )
    mock_transform.return_value = ET.Element("output")

    result = output_migrate(
        ET.fromstring("<publication><pid>pid:1</pid></publication>"),
        mock_cora_client,
    )

    assert result.status == "FAILED"
    assert result.errors == ["CoraTransportError: Connection failed"]
    mock_cora_client.create_record.assert_not_called()
