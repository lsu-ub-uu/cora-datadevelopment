from freezegun import freeze_time
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch
from cora_python_client import CoraClient, CoraError, CoraRecord
import pytest

from common.test_helper import assert_equal_for_xml_and_xml_string
from cora.upload import UploadError
from fedora_to_cora.attachments_migrate import attachments_migrate


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_attachments_migrate(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    mock_cora_client.update_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment

    source_record = ET.fromstring("""
        <publication>
        <publicationType>
            <publicationTypeCode>report</publicationTypeCode>
        </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    
                    <fileName>test.pdf</fileName>
                </attachment>
                 <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test2.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    assert binary_record_transform_mock.call_count == 2
    assert mock_cora_client.create_record.call_count == 2
    assert migrate_binary_mock.call_count == 2
    assert attachments_transform_mock.call_count == 2
    assert mock_cora_client.update_record.call_count == 1

    assert len(mock_cora_client.update_record.mock_calls) == 1
    updated_cora_record = mock_cora_client.update_record.mock_calls[0].args[0]
    assert_equal_for_xml_and_xml_string(
        updated_cora_record.xml,
        """
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                    <attachments>
                        <reviewed>true</reviewed>
                        <attachment repeatId="test.pdf">
                            <attachmentFile>
                                <linkedRecordType>binary</linkedRecordType>
                                <linkedRecordId>binary:12345</linkedRecordId>
                            </attachmentFile>
                            <type>fullText</type>
                            <adminInfo>
                                <availability>availableNow</availability>
                            </adminInfo>
                        </attachment>
                        <attachment repeatId="test2.pdf">
                            <attachmentFile>
                                <linkedRecordType>binary</linkedRecordType>
                                <linkedRecordId>binary:12345</linkedRecordId>
                            </attachmentFile>
                            <type>fullText</type>
                            <adminInfo>
                                <availability>availableNow</availability>
                            </adminInfo>
                        </attachment>
                    </attachments>
                </output>
            </data>
        </record>
        """,
    )


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_failed_to_create_binary_record(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.side_effect = CoraError(
        "Failed to create binary record"
    )
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment

    source_record = ET.fromstring("""
        <publication>
            <pid>pid:123</pid>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    success, errors = attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    assert binary_record_transform_mock.call_count == 1
    assert mock_cora_client.create_record.call_count == 1
    assert migrate_binary_mock.call_count == 0
    assert attachments_transform_mock.call_count == 0
    mock_cora_client.update_record.assert_not_called()

    assert not success
    assert errors is not None
    assert len(errors) == 1
    assert errors[0] == "CoraError: Failed to create binary record"


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_failed_to_migrate_binary(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    migrate_binary_mock.side_effect = Exception("Failed to migrate binary")
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")
    delete_record_mock = mock_cora_client.delete_record

    source_record = ET.fromstring("""
        <publication>
            <pid>pid:123</pid>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    success, errors = attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    assert binary_record_transform_mock.call_count == 1
    assert mock_cora_client.create_record.call_count == 1
    assert migrate_binary_mock.call_count == 1
    assert attachments_transform_mock.call_count == 0
    mock_cora_client.update_record.assert_not_called()
    assert delete_record_mock.call_count == 1

    assert not success
    assert errors is not None
    assert len(errors) == 1
    assert errors[0] == "Failed to migrate binary"


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_failed_to_update_record(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    mock_cora_client.update_record.side_effect = CoraError("Failed to update record")
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment
    delete_record_mock = mock_cora_client.delete_record

    source_record = ET.fromstring("""
        <publication>
            <pid>pid:123</pid>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    success, errors = attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    assert binary_record_transform_mock.call_count == 1
    assert mock_cora_client.create_record.call_count == 1
    assert migrate_binary_mock.call_count == 1
    assert attachments_transform_mock.call_count == 1
    assert mock_cora_client.update_record.call_count == 1
    assert delete_record_mock.call_count == 1

    assert not success
    assert errors is not None
    assert len(errors) == 1
    assert errors[0] == "CoraError: Failed to update record"


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_roll_back_binary_records_when_something_fails(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    migrate_binary_mock.side_effect = [None, UploadError("Failed to upload binary")]

    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment
    delete_record_mock = mock_cora_client.delete_record

    source_record = ET.fromstring("""
        <publication>
            <pid>pid:123</pid>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test.pdf</fileName>
                </attachment>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test2.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    success, errors = attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    assert binary_record_transform_mock.call_count == 2
    assert mock_cora_client.create_record.call_count == 2
    assert migrate_binary_mock.call_count == 2
    assert attachments_transform_mock.call_count == 1
    mock_cora_client.update_record.assert_not_called()
    assert delete_record_mock.call_count == 2

    assert not success
    assert errors is not None
    assert len(errors) == 1
    assert errors[0] == "UploadError: Failed to upload binary"


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_respects_attachment_order(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment

    source_record = ET.fromstring("""
        <publication>
        <publicationType>
            <publicationTypeCode>report</publicationTypeCode>
        </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <reviewed>false</reviewed>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                </attachment>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>3</order>
                    <fileName>test2.pdf</fileName>
                </attachment>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>1</order>
                    <fileName>test3.pdf</fileName>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    updated_cora_record = mock_cora_client.update_record.mock_calls[0].args[0].xml
    assert_equal_for_xml_and_xml_string(
        updated_cora_record,
        """
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                    <attachments>
                        <reviewed>true</reviewed>
                        <attachment repeatId="test3.pdf">
                            <attachmentFile>
                                <linkedRecordType>binary</linkedRecordType>
                                <linkedRecordId>binary:12345</linkedRecordId>
                            </attachmentFile>
                            <type>fullText</type>
                            <adminInfo>
                                <availability>availableNow</availability>
                            </adminInfo>
                        </attachment>
                        <attachment repeatId="test1.pdf">
                            <attachmentFile>
                                <linkedRecordType>binary</linkedRecordType>
                                <linkedRecordId>binary:12345</linkedRecordId>
                            </attachmentFile>
                            <type>fullText</type>
                            <adminInfo>
                                <availability>availableNow</availability>
                            </adminInfo>
                        </attachment>
                        <attachment repeatId="test2.pdf">
                            <attachmentFile>
                                <linkedRecordType>binary</linkedRecordType>
                                <linkedRecordId>binary:12345</linkedRecordId>
                            </attachmentFile>
                            <type>fullText</type>
                            <adminInfo>
                                <availability>availableNow</availability>
                            </adminInfo>
                        </attachment>
                    </attachments>
                </output>
            </data>
        </record>
        """,
    )


@patch("fedora_to_cora.attachments_migrate.attachment_transform")
@patch("fedora_to_cora.attachments_migrate.binary_record_transform")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_attachments_note(
    migrate_binary_mock, binary_record_transform_mock, attachments_transform_mock
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record
    binary_record_transform_mock.return_value = ET.Element("binaryRecord")

    def transform_attachment(source_attachment, validation_type, binary_record_id):
        file_name = source_attachment.findtext("./fileName")
        return ET.fromstring(f"""
            <attachment repeatId="{file_name}">
                <attachmentFile>
                    <linkedRecordType>binary</linkedRecordType>
                    <linkedRecordId>binary:12345</linkedRecordId>
                </attachmentFile>
                <type>fullText</type>
                <adminInfo>
                    <availability>availableNow</availability>
                </adminInfo>
            </attachment>
        """)

    attachments_transform_mock.side_effect = transform_attachment

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    
                    <fileName>test.pdf</fileName>
                </attachment>
                <attachment>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <fileName>test2.pdf</fileName>
                </attachment>
            </attachments>
            <administrativeInfo>
                <fileUploadMessage>Some note about the attachments</fileUploadMessage>
            </administrativeInfo>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(
        source_record,
        cora_record,
        mock_cora_client,
    )

    updated_cora_record = update_record_mock.mock_calls[0].args[0].xml

    assert (
        updated_cora_record.findtext(
            "./data/output/attachments/note[@type='attachment']"
        )
        == "Some note about the attachments"
    )


# 1.1
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_waiting_to_be_published(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>true</toBePublished>
                    <toBeArchived>false</toBeArchived>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_unpublished is None
    assert actual_date_to_be_published is None


# 1.2
@freeze_time("2023-01-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_published(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "published"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_published is None
    assert actual_date_to_be_unpublished is None


# 2.1
@freeze_time("2023-01-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_publish_date(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <tempAvailableFrom>2023-01-03T12:00:00+00:00</tempAvailableFrom>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "published" == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_published,
        """
       <dateToBePublished>
            <year>2023</year>
            <month>01</month>
            <day>03</day>
        </dateToBePublished>                                 
    """,
    )
    assert actual_date_to_be_unpublished is None


# 2.2
@freeze_time("2023-01-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_publish_date_approved_by_admin(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-03T12:00:00+00:00</availableFrom>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_published,
        """
       <dateToBePublished>
            <year>2023</year>
            <month>01</month>
            <day>03</day>
        </dateToBePublished>                                 
    """,
    )
    assert actual_date_to_be_unpublished is None


# 2.3
@freeze_time("2023-01-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_publish_date_has_passed(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "published"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_published is None
    assert actual_date_to_be_unpublished is None


# 3.1
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_waiting_to_be_archived(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>true</toBeArchived>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "unpublished"
    assert actual_date_to_be_published is None
    assert actual_date_to_be_unpublished is None


# 3.2
@freeze_time("2023-01-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_archived(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <archiveOnly>true</archiveOnly>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "unpublished"
    assert actual_date_to_be_published is None
    assert actual_date_to_be_unpublished is None


# 4.1
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_waiting_for_future_available_until(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>true</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableUntil>2024-01-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output>
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_published is None
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2024</year>
            <month>01</month>
            <day>01</day>
        </dateToBeUnpublished>                                 
    """,
    )


# 4.2
@freeze_time("2023-02-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_unpublish_date_approved_by_admin(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                    <availableUntil>2023-03-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml
    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "published"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>03</month>
            <day>01</day>
        </dateToBeUnpublished>                                 
    """,
    )
    assert actual_date_to_be_published is None


# 4.3
@freeze_time("2023-03-01T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_unpublish_date_has_passed(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-01-01T12:00:00+00:00</availableFrom>
                    <availableUntil>2023-02-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>02</month>
            <day>01</day>
        </dateToBeUnpublished>                                 
    """,
    )
    assert actual_date_to_be_published is None


# 5.1
@freeze_time("2023-01-01T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_wished_publish_and_unpublish(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <tempAvailableFrom>2023-02-02T12:00:00+00:00</tempAvailableFrom>
                    <availableUntil>2023-03-03T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_published,
        """
       <dateToBePublished>
            <year>2023</year>
            <month>02</month>
            <day>02</day>
        </dateToBePublished>                                 
    """,
    )
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>03</month>
            <day>03</day>
        </dateToBeUnpublished>                                 
    """,
    )


# 5.2
@freeze_time("2023-01-01T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_future_publish_and_unpublish_approved_by_admin(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-02-01T12:00:00+00:00</availableFrom>
                    <availableUntil>2023-03-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_published,
        """
       <dateToBePublished>
            <year>2023</year>
            <month>02</month>
            <day>01</day>
        </dateToBePublished>                                 
    """,
    )
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>03</month>
            <day>01</day>
        </dateToBeUnpublished>
    """,
    )


# 5.3
@freeze_time("2023-02-02T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_past_publish_and_future_unpublish(
    _migrate_binary_mock,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-02-01T12:00:00+00:00</availableFrom>
                    <availableUntil>2023-03-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "published"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_published is None
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>03</month>
            <day>01</day>
        </dateToBeUnpublished>
    """,
    )


# 5.4
@freeze_time("2023-04-01T12:00:00+00:00")
@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_migrate_attachment_past_publish_and_unpublish(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <availableFrom>2023-02-01T12:00:00+00:00</availableFrom>
                    <availableUntil>2023-03-01T12:00:00+00:00</availableUntil>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "published"
    assert actual_date_to_be_published is None
    assert_equal_for_xml_and_xml_string(
        actual_date_to_be_unpublished,
        """
       <dateToBeUnpublished>
            <year>2023</year>
            <month>03</month>
            <day>01</day>
        </dateToBeUnpublished>
    """,
    )


@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_secrecy(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>false</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <secrecyInfo>
                        <secrecy>true</secrecy>
                    </secrecyInfo>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "true"
    assert actual_requested_visibility == "confidential"
    assert actual_date_to_be_unpublished is None
    assert actual_date_to_be_published is None


@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_secrecy_with_to_be_published(_migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <toBePublished>true</toBePublished>
                    <toBeArchived>false</toBeArchived>
                    <secrecyInfo>
                        <secrecy>true</secrecy>
                    </secrecyInfo>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    created_binary_record = create_record_mock.call_args.args[0]
    updated_output_record = update_record_mock.call_args.args[0].xml

    actual_visibility = created_binary_record.findtext("./recordInfo/visibility")
    actual_reviewed = updated_output_record.findtext(
        "./data/output/attachments/reviewed"
    )
    actual_requested_visibility = updated_output_record.findtext(
        "./data/output/attachments/attachment/requestedVisibility"
    )
    actual_date_to_be_unpublished = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBeUnpublished"
    )
    actual_date_to_be_published = updated_output_record.find(
        "./data/output/attachments/attachment/dateToBePublished"
    )

    assert actual_visibility == "unpublished"
    assert actual_reviewed == "false"
    assert actual_requested_visibility == "confidential"
    assert actual_date_to_be_unpublished is None
    assert actual_date_to_be_published is None


@patch("fedora_to_cora.attachments_migrate.migrate_binary")
def test_skips_deleted_attachment(migrate_binary_mock):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            "<record><data><binary><recordInfo><id>binary:12345</id></recordInfo></binary></data></record>"
        )
    )
    create_record_mock = mock_cora_client.create_record
    update_record_mock = mock_cora_client.update_record

    source_record = ET.fromstring("""
        <publication>
            <publicationType>
                <publicationTypeCode>report</publicationTypeCode>
            </publicationType>
            <pid>pid:123</pid>
            <attachments>
                <attachment>
                    <fileLabel>
                        <fileLabelId>50</fileLabelId>
                    </fileLabel>
                    <order>2</order>
                    <fileName>test1.pdf</fileName>
                    <deleted>true</deleted>
                </attachment>
            </attachments>
        </publication>
        """)

    cora_record = CoraRecord(ET.fromstring("""
        <record>
            <data>
                <output> 
                    <recordInfo>
                        <id>test-output</id>
                    </recordInfo>
                </output>
            </data>
        </record>
        """))

    attachments_migrate(source_record, cora_record, mock_cora_client)

    create_record_mock.assert_not_called()
    migrate_binary_mock.assert_not_called()
    update_record_mock.assert_not_called()
