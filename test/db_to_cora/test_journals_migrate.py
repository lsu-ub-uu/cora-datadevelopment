from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET
from common.test_helper import assert_equal_for_xml_and_xml_string
from cora_python_client import CoraClient, CoraRecord
from db_to_cora.journals_migrate import journals_migrate


@patch("db_to_cora.journals_migrate.get_journals")
def test_migrate_a_journal(mock_get_journals):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_get_journals.return_value = ET.fromstring(
        """
            <SELECT>
                <DATA_RECORD>
                    <old_id>1234</old_id>
                    <title>Some journal title</title>
                    <subtitle>Some subtitle</subtitle>
                </DATA_RECORD>
            </SELECT>
    """
    )

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            """
              <record>
                <data>
                    <journal><recordInfo><id>diva-journal:1234</id><oldId>1234</oldId></recordInfo></journal>
                </data> 
              </record>                   
            """
        )
    )

    number_of_records = journals_migrate(
        mock_cora_client, "localhost", 5432, "auradb", "db_user", "db_password"
    )

    assert number_of_records == 1
    mock_cora_client.create_record.assert_called_once()
    created_record = mock_cora_client.create_record.call_args.args[0]

    assert_equal_for_xml_and_xml_string(
        created_record,
        """
            <journal>
                <recordInfo>
                    <validationType>
                        <linkedRecordType>validationType</linkedRecordType>
                        <linkedRecordId>diva-journal</linkedRecordId>
                    </validationType>
                    <dataDivider>
                        <linkedRecordType>system</linkedRecordType>
                        <linkedRecordId>divaData</linkedRecordId>
                    </dataDivider>
                    <oldId>1234</oldId>
                </recordInfo>
                <titleInfo>
                    <title>Some journal title</title>
                    <subtitle>Some subtitle</subtitle>
                </titleInfo>
            </journal>
            """,
    )
