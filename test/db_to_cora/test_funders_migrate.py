from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET
from common.test_helper import assert_equal_for_xml_and_xml_string
from cora_python_client import CoraClient, CoraRecord
from db_to_cora.funders_migrate import funders_migrate


@patch("db_to_cora.funders_migrate.get_funders")
def test_migrate_a_funder(mock_get_funders):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.base_url = "http://cora.example"
    mock_get_funders.return_value = ET.fromstring(
        """
            <SELECT>
                <DATA_RECORD>
                    <old_id>1234</old_id>
                    <name_swe>Ett namn</name_swe>
                    <name_eng>A name</name_eng>
                </DATA_RECORD>
            </SELECT>
    """
    )

    mock_cora_client.create_record.return_value = CoraRecord(
        ET.fromstring(
            """
              <record>
                <data>
                    <funder><recordInfo><id>diva-funder:1234</id><oldId>1234</oldId></recordInfo></funder>
                </data> 
              </record>                   
            """
        )
    )

    number_of_records = funders_migrate(
        mock_cora_client, "localhost", 5432, "auradb", "db_user", "db_password"
    )

    assert number_of_records == 1
    mock_cora_client.create_record.assert_called_once()
    created_record = mock_cora_client.create_record.call_args.args[0]

    assert_equal_for_xml_and_xml_string(
        created_record,
        """
            <funder>
                <recordInfo>
                    <validationType>
                        <linkedRecordType>validationType</linkedRecordType>
                        <linkedRecordId>diva-funder</linkedRecordId>
                    </validationType>
                    <dataDivider>
                        <linkedRecordType>system</linkedRecordType>
                        <linkedRecordId>divaData</linkedRecordId>
                    </dataDivider>
                    <oldId>1234</oldId>
                </recordInfo>
                <authority lang="swe" repeatId="swe">
                    <name type="corporate">
                        <namePart>Ett namn</namePart>
                    </name>
                </authority>
                <authority lang="eng" repeatId="eng">
                    <name type="corporate">
                        <namePart>A name</namePart>
                    </name>
                </authority>
            </funder>
            """,
    )
