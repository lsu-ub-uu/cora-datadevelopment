from cora_python_client import CoraClient, CoraError, CoraRecord, CoraRecordList
from common.test_helper import assert_equal_for_xml_and_xml_string
from fedora_to_cora.output_migration_result import OutputMigrationResult, OutputRelation
from fedora_to_cora.output_relations_migrate import (
    migrate_output_relations,
)
from cora.get_cora_id_by_old_id import _cache
from unittest.mock import Mock
import xml.etree.ElementTree as ET


def create_output_record(record_id: str = "123") -> CoraRecord:
    return CoraRecord(ET.fromstring(f"""
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>{record_id}</id>
                    </recordInfo>
                </output>
            </data>
        </record>
    """))


def create_search_response(record_id: str) -> CoraRecordList:
    return CoraRecordList([CoraRecord(ET.fromstring(f"""
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>{record_id}</id>
                    </recordInfo>
                </output>
            </data>
        </record>
    """))])


def test_no_relations():
    mock_cora_client = Mock(CoraClient)
    output_migration_result = OutputMigrationResult(
        status="SUCCESS", pid="diva2:123456", cora_id="123", errors=[], relations=[]
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "NO_RELATIONS"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"


def test_migrates_output_related_relation():
    _cache.clear()
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.return_value = create_output_record()
    mock_cora_client.search_records.return_value = create_search_response("456")

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[OutputRelation(type="related", pid="diva2:654321")],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "UPDATED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"
    mock_cora_client.get_record.assert_called_once_with(
        record_type="diva-output", record_id="123"
    )
    mock_cora_client.search_records.assert_called_once()
    mock_cora_client.update_record.assert_called_once()

    updated_record = mock_cora_client.update_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        updated_record.xml,
        """
            <record>
                <data>
                    <output>
                        <recordInfo>
                            <id>123</id>
                        </recordInfo>
                        <related repeatId="0">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>456</linkedRecordId>
                            </output>
                        </related>
                    </output>
                </data>
            </record>
    """,
    )


def test_migrates_output_constituent_relation():
    _cache.clear()
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.return_value = create_output_record()
    mock_cora_client.search_records.return_value = create_search_response("456")

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[OutputRelation(type="constituent", pid="diva2:654321")],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "UPDATED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"

    mock_cora_client.get_record.assert_called_once_with(
        record_type="diva-output", record_id="123"
    )
    mock_cora_client.search_records.assert_called_once()
    mock_cora_client.update_record.assert_called_once()

    updated_record = mock_cora_client.update_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        updated_record.xml,
        """
            <record>
                <data>
                    <output>
                        <recordInfo>
                            <id>123</id>
                        </recordInfo>
                        <related type="constituent" repeatId="0">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>456</linkedRecordId>
                            </output>
                        </related>
                    </output>
                </data>
            </record>
    """,
    )


def test_migrates_multiple_relations():
    _cache.clear()
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.return_value = create_output_record()

    relation_ids = {
        "diva2:222222": "222",
        "diva2:333333": "333",
        "diva2:444444": "444",
        "diva2:555555": "555",
    }

    def search_relation(*, search_id, search_data):
        generic_id = search_data.findtext(".//genericIdSearchTerm")
        old_id = next(
            old_id for old_id in relation_ids if old_id.replace(":", "?") == generic_id
        )
        return create_search_response(relation_ids[old_id])

    mock_cora_client.search_records.side_effect = search_relation

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[
            OutputRelation(type="constituent", pid="diva2:222222"),
            OutputRelation(type="constituent", pid="diva2:333333"),
            OutputRelation(type="related", pid="diva2:444444"),
            OutputRelation(type="related", pid="diva2:555555"),
        ],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "UPDATED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"
    mock_cora_client.get_record.assert_called_once()
    assert mock_cora_client.search_records.call_count == 4
    mock_cora_client.update_record.assert_called_once()

    updated_record = mock_cora_client.update_record.call_args.args[0]
    assert_equal_for_xml_and_xml_string(
        updated_record.xml,
        """
            <record>
                <data>
                    <output>
                        <recordInfo>
                            <id>123</id>
                        </recordInfo>
                        <related type="constituent" repeatId="0">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>222</linkedRecordId>
                            </output>
                        </related>
                        <related type="constituent" repeatId="1">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>333</linkedRecordId>
                            </output>
                        </related>
                        <related repeatId="2">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>444</linkedRecordId>
                            </output>
                        </related>
                        <related repeatId="3">
                            <output>
                                <linkedRecordType>diva-output</linkedRecordType>
                                <linkedRecordId>555</linkedRecordId>
                            </output>
                        </related>
                    </output>
                </data>
            </record>
    """,
    )


def test_failed_to_get_cora_record():
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.side_effect = CoraError(
        "An error occurred while fetching record diva-output with id 123: Failed to get Cora record"
    )

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[OutputRelation(type="related", pid="diva2:654321")],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "FAILED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"
    assert (
        result.error
        == "CoraError: An error occurred while fetching record diva-output with id 123: Failed to get Cora record"
    )
    mock_cora_client.get_record.assert_called_once()
    mock_cora_client.search_records.assert_not_called()
    mock_cora_client.update_record.assert_not_called()


def test_failed_to_get_cora_id_by_old_id():
    _cache.clear()
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.return_value = create_output_record()
    mock_cora_client.search_records.side_effect = CoraError(
        "Failed to get id by old id"
    )

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[OutputRelation(type="related", pid="diva2:654321")],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "FAILED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"
    assert result.error == "CoraError: Failed to get id by old id"
    mock_cora_client.get_record.assert_called_once()
    mock_cora_client.search_records.assert_called_once()
    mock_cora_client.update_record.assert_not_called()


def test_failed_to_update_record():
    _cache.clear()
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.get_record.return_value = create_output_record()
    mock_cora_client.search_records.return_value = create_search_response("456")
    mock_cora_client.update_record.side_effect = CoraError("because reasons")

    output_migration_result = OutputMigrationResult(
        status="SUCCESS",
        pid="diva2:123456",
        cora_id="123",
        errors=[],
        relations=[OutputRelation(type="related", pid="diva2:654321")],
    )

    result = migrate_output_relations(output_migration_result, mock_cora_client)

    assert result.status == "FAILED"
    assert result.pid == "diva2:123456"
    assert result.cora_id == "123"
    assert result.error == "CoraError: because reasons"
    mock_cora_client.get_record.assert_called_once()
    mock_cora_client.search_records.assert_called_once()
    mock_cora_client.update_record.assert_called_once()
