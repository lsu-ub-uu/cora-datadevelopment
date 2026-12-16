from db_to_cora.records_import import records_import
import xml.etree.ElementTree as ET
from unittest.mock import MagicMock, Mock, patch
import pytest
from cora_python_client import (
    CoraClient,
    CoraConflictError,
    CoraTransportError,
    CoraValidationError,
)

from db_to_cora.update_relations import RelationMapping


@patch("builtins.print")
def test_dry_run_all_valid(mock_print):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_source_records = [
        ET.fromstring("<source><old_id>1</old_id><field>value1</field></source>"),
        ET.fromstring("<source><old_id>2</old_id><field>value2</field></source>"),
    ]
    mock_transform_function = MagicMock()

    records_import(
        mock_cora_client,
        "test-type",
        mock_source_records,
        mock_transform_function,
        None,
        apply=False,
    )

    assert mock_transform_function.call_count == 2
    assert mock_cora_client.validate_record.call_count == 2
    mock_cora_client.create_record.assert_not_called()
    mock_print.assert_any_call("✅ 2 valid")


@patch("builtins.print")
def test_dry_run_one_invalid(mock_print):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_source_records = [
        ET.fromstring("<source><old_id>1</old_id><field>value1</field></source>"),
        ET.fromstring("<source><old_id>2</old_id><field>value2</field></source>"),
    ]
    mock_transform_function = MagicMock()

    mock_cora_client.validate_record.side_effect = [
        None,
        CoraValidationError(["Invalid"]),
    ]

    records_import(
        mock_cora_client,
        "test-type",
        mock_source_records,
        mock_transform_function,
        None,
        apply=False,
    )

    assert mock_transform_function.call_count == 2
    assert mock_cora_client.validate_record.call_count == 2
    mock_cora_client.create_record.assert_not_called()

    mock_print.assert_any_call("✅ 1 valid")
    mock_print.assert_any_call("❌ 1 invalid")


def test_records_import_no_relations():
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_source_records = [
        ET.fromstring("<source><old_id>1</old_id><field>value1</field></source>"),
        ET.fromstring("<source><old_id>2</old_id><field>value2</field></source>"),
    ]
    mock_transform_function = MagicMock()

    records_import(
        mock_cora_client,
        "test-type",
        mock_source_records,
        mock_transform_function,
        None,
        apply=True,
    )

    mock_cora_client.validate_record.assert_not_called()
    assert mock_cora_client.create_record.call_count == 2


@patch("db_to_cora.records_import.update_relations")
def test_records_import_with_relations(
    mock_update_relations,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_source_records = [
        ET.fromstring("<source><old_id>1</old_id><field>value1</field></source>"),
        ET.fromstring("<source><old_id>2</old_id><field>value2</field></source>"),
    ]
    mock_transform_function = MagicMock()

    records_import(
        mock_cora_client,
        "test-type",
        mock_source_records,
        mock_transform_function,
        [
            RelationMapping(
                old_relation_tag="parent_id",
                new_relation_link="test",
                new_relation_type="parent",
            )
        ],
        apply=True,
    )

    mock_cora_client.validate_record.assert_not_called()
    assert mock_cora_client.create_record.call_count == 2
    assert mock_update_relations.call_count == 1


def test_records_import_raises_non_duplicate_conflict():
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_cora_client.create_record.side_effect = CoraConflictError(
        409, "Another unique constraint failed"
    )
    source_record = ET.fromstring("<source><old_id>1</old_id></source>")

    with pytest.raises(CoraConflictError):
        records_import(
            mock_cora_client,
            "test-type",
            [source_record],
            MagicMock(return_value=ET.Element("test")),
            apply=True,
        )


def test_dry_run_reports_transport_error_as_invalid():
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_cora_client.validate_record.side_effect = CoraTransportError(
        "Connection failed"
    )

    with patch("builtins.print") as mock_print:
        records_import(
            mock_cora_client,
            "test-type",
            [ET.fromstring("<source><old_id>1</old_id></source>")],
            MagicMock(return_value=ET.Element("test")),
            apply=False,
        )

    mock_print.assert_any_call("❌ 1 invalid")
