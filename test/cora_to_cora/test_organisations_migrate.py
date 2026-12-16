from cora_to_cora.organisations_migrate import organisations_migrate
import pytest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
import json
import os
import runpy
from cora_to_cora.organisations_migrate import _get_old_cora_organisations
from scripts.organisations_migrate import main
from cora_python_client import CoraClient, CoraConflictError, CoraRecord
from unittest.mock import Mock
import xml.etree.ElementTree as ET

SEARCH_URL = "https://cora.diva-portal.org/diva/rest/record/searchResult/publicOrganisationSearch"


def _search_data(request):
    return json.loads(parse_qs(urlparse(request.url).query)["searchData"][0])


@pytest.mark.parametrize("total", [0, 1000, 1001, 2000, 6015])
@pytest.mark.parametrize("domain", [None, 'Test_"Domain&'])
def test_fetches_every_page(requests_mock, total, domain):
    template = _read_json_file("data/old_cora_search_result_two_organisations.json")[
        "dataList"
    ]["data"][0]
    records = [{**template, "page_test_id": index} for index in range(total)]

    def respond(request, response_context):
        search = _search_data(request)
        children = {child["name"]: child for child in search["children"]}
        assert search["name"] == "search"
        assert children["rows"]["value"] == "1000"
        if domain is None:
            assert children["include"]["children"] == [
                {
                    "name": "includePart",
                    "children": [
                        {"name": "organisationGeneralSearchTerm", "value": "*"}
                    ],
                }
            ]
        else:
            assert children["include"]["children"] == [
                {
                    "name": "includePart",
                    "children": [
                        {"name": "divaOrganisationDomainSearchTerm", "value": domain}
                    ],
                }
            ]
        start = int(children["start"]["value"])
        return {
            "dataList": {
                "totalNo": str(total),
                "data": records[start - 1 : start + 999],
            }
        }

    requests_mock.get(SEARCH_URL, json=respond)

    assert _get_old_cora_organisations(domain) == records
    starts = [
        next(
            child["value"]
            for child in _search_data(request)["children"]
            if child["name"] == "start"
        )
        for request in requests_mock.request_history
    ]
    assert starts == [str(start) for start in range(1, max(total, 1) + 1, 1000)]


@pytest.mark.parametrize("failure", ["http", "empty"])
def test_later_page_failure_aborts_before_creation(requests_mock, failure):
    record = _read_json_file("data/old_cora_search_result_two_organisations.json")[
        "dataList"
    ]["data"][0]
    first_page = {"dataList": {"totalNo": "1001", "data": [record] * 1000}}
    if failure == "http":
        second_page = {"status_code": 503, "text": "Unavailable"}
        message = "Failed to fetch organisations from old Cora: 503 Unavailable"
    else:
        second_page = {"json": {"dataList": {"totalNo": "1001", "data": []}}}
        message = "Empty organisation page at start 1001"
    requests_mock.get(SEARCH_URL, [{"json": first_page}, second_page])

    mock_cora_client = Mock(CoraClient)
    with pytest.raises(Exception, match=message):
        organisations_migrate(mock_cora_client)
    mock_cora_client.create_record.assert_not_called()


def test_migrates_pages_and_filters_roots_before_updating_relations(
    requests_mock, mock_run_with_threads
):
    records = _read_json_file(
        "data/old_cora_search_result_two_organisations_and_root.json"
    )["dataList"]["data"]
    root = next(
        record for record in records if "rootOrganisation" in json.dumps(record)
    )
    organisation = next(record for record in records if record != root)
    requests_mock.get(
        SEARCH_URL,
        [
            {
                "json": {
                    "dataList": {
                        "totalNo": "1002",
                        "data": [root] * 999 + [organisation],
                    }
                }
            },
            {"json": {"dataList": {"totalNo": "1002", "data": [root, organisation]}}},
        ],
    )
    created = create_organisation_record("new")
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = created

    with (
        patch(
            "cora_to_cora.organisations_migrate.transform_organisation",
            return_value=ET.Element("organisation"),
        ) as transform_mock,
        patch(
            "cora_to_cora.organisations_migrate.update_organisation_relations"
        ) as relations_mock,
    ):
        assert organisations_migrate(mock_cora_client) == 2
        assert transform_mock.call_count == 2
        assert mock_cora_client.create_record.call_count == 2
        relations_mock.assert_called_once_with(
            [(organisation, created), (organisation, created)],
            mock_cora_client,
            1,
        )
    assert requests_mock.call_count == 2


def test_omits_organisations_with_invalid_domains(requests_mock):
    records = _read_json_file("data/old_cora_search_result_two_organisations.json")[
        "dataList"
    ]["data"]
    valid_record, invalid_record = records
    invalid_record_info = next(
        child
        for child in invalid_record["record"]["data"]["children"]
        if child["name"] == "recordInfo"
    )
    invalid_domain = next(
        child for child in invalid_record_info["children"] if child["name"] == "domain"
    )
    invalid_domain["value"] = "not-a-valid-domain"

    requests_mock.get(
        SEARCH_URL,
        json={"dataList": {"totalNo": "2", "data": records}},
    )

    assert _get_old_cora_organisations() == [valid_record]


@pytest.fixture
def mock_run_with_threads():
    """Fixture to mock run_with_threads to simply iterate instead of using threads."""
    with patch("cora_to_cora.organisations_migrate.run_with_threads") as mock:
        mock.side_effect = lambda items, func, workers, desc: [
            func(item) for item in items
        ]
        yield mock


@patch("cora_to_cora.organisations_migrate.update_organisation_relations")
def test_organisations_migrate_apply_with_zero_results(
    update_organisation_relations_mock,
    mock_run_with_threads,
    requests_mock,
    caplog,
):
    mock_cora_client = Mock(CoraClient)
    domain = "test_domain"

    requests_mock.get(
        SEARCH_URL,
        status_code=200,
        text='{"dataList": {"data":[], "fromNo": "0", "totalNo": "0", "containDataOfType": "mix", "toNo": "0"}}',
    )

    organisations_migrate(mock_cora_client, domain)

    assert requests_mock.call_count == 1
    assert "No organisations found to migrate from old Cora system." in caplog.messages
    mock_cora_client.create_record.assert_not_called()
    update_organisation_relations_mock.assert_not_called()


def test_get_old_organisations_failed(requests_mock):
    mock_cora_client = Mock(CoraClient)
    domain = "test_domain"

    requests_mock.get(
        SEARCH_URL,
        status_code=404,
        text="Some Cora Error",
    )

    with pytest.raises(
        Exception,
        match="Failed to fetch organisations from old Cora: 404 Some Cora Error",
    ):
        organisations_migrate(mock_cora_client, domain)


@patch("cora_to_cora.organisations_migrate.update_organisation_relations")
@patch("cora_to_cora.organisations_migrate.transform_organisation")
def test_creates_transformed_record_when_apply_and_two_results(
    transform_organisation_mock,
    update_organisation_relations_mock,
    mock_run_with_threads,
    requests_mock,
    caplog,
):
    mock_cora_client = Mock(CoraClient)
    domain = "test_domain"

    # Load test data from JSON file
    test_data = _read_json_file("data/old_cora_search_result_two_organisations.json")

    requests_mock.get(
        SEARCH_URL,
        status_code=200,
        json=test_data,
    )

    transform_organisation_mock.return_value = ET.Element("organisation")

    # Set up create_record_mock to return success results
    created_org_1 = create_organisation_record("new_id_1")
    created_org_2 = create_organisation_record("new_id_2")
    mock_cora_client.create_record.side_effect = [created_org_1, created_org_2]

    organisations_migrate(mock_cora_client, domain)

    assert requests_mock.call_count == 1
    assert "Found 2 organisations to migrate from old Cora system." in caplog.messages
    assert transform_organisation_mock.call_count == 2
    assert mock_cora_client.create_record.call_count == 2
    assert update_organisation_relations_mock.call_count == 1

    call_args = update_organisation_relations_mock.call_args.args[0]
    assert len(call_args) == 2

    old_org_1, relation_org_1 = call_args[0]
    assert old_org_1 == test_data["dataList"]["data"][0]
    assert relation_org_1 is created_org_1

    old_org_2, relation_org_2 = call_args[1]
    assert old_org_2 == test_data["dataList"]["data"][1]
    assert relation_org_2 is created_org_2


@patch("cora_to_cora.organisations_migrate.update_organisation_relations")
@patch("cora_to_cora.organisations_migrate.transform_organisation")
def test_ignores_root_organisation(
    transform_organisation_mock,
    update_organisation_relations_mock,
    mock_run_with_threads,
    requests_mock,
    caplog,
):
    mock_cora_client = Mock(CoraClient)
    mock_cora_client.create_record.return_value = create_organisation_record("new")
    domain = "test_domain"

    # Load test data from JSON file
    test_data = _read_json_file(
        "data/old_cora_search_result_two_organisations_and_root.json"
    )

    requests_mock.get(
        SEARCH_URL,
        status_code=200,
        json=test_data,
    )

    transform_organisation_mock.return_value = ET.Element("organisation")

    organisations_migrate(mock_cora_client, domain)
    assert requests_mock.call_count == 1
    assert "Found 1 organisations to migrate from old Cora system." in caplog.messages
    assert transform_organisation_mock.call_count == 1
    assert mock_cora_client.create_record.call_count == 1
    assert update_organisation_relations_mock.call_count == 1


@patch("cora_to_cora.organisations_migrate.update_organisation_relations")
@patch("cora_to_cora.organisations_migrate.transform_organisation")
def test_skips_migrate_for_existing_organisation(
    transform_organisation_mock,
    update_organisation_relations_mock,
    mock_run_with_threads,
    requests_mock,
    caplog,
):
    mock_cora_client = Mock(CoraClient)
    domain = "test_domain"

    # Load test data from JSON file
    test_data = _read_json_file("data/old_cora_search_result_two_organisations.json")

    requests_mock.get(
        SEARCH_URL,
        status_code=200,
        json=test_data,
    )

    created_org = create_organisation_record("new_id_2", "16205")
    mock_cora_client.create_record.side_effect = [
        CoraConflictError(
            409,
            "A record matching the unique rule with [key: oldId, value: 16205] already exists in the system",
        ),
        created_org,
    ]

    transform_organisation_mock.return_value = ET.Element("organisation")

    organisations_migrate(mock_cora_client, domain)

    assert requests_mock.call_count == 1
    assert "Found 2 organisations to migrate from old Cora system." in caplog.messages
    assert transform_organisation_mock.call_count == 2
    assert mock_cora_client.create_record.call_count == 2
    assert update_organisation_relations_mock.call_count == 1

    call_args = update_organisation_relations_mock.call_args.args[0]
    assert len(call_args) == 1

    old_org, relation_org = call_args[0]
    assert old_org == test_data["dataList"]["data"][1]
    assert relation_org is created_org


def create_organisation_record(record_id: str, old_id: str = "old-id") -> CoraRecord:
    return CoraRecord(ET.fromstring(f"""
        <record>
            <data>
                <organisation>
                    <recordInfo>
                        <id>{record_id}</id>
                        <oldId>{old_id}</oldId>
                    </recordInfo>
                </organisation>
            </data>
        </record>
    """))


def _read_json_file(filename):
    with open(os.path.join(os.path.dirname(__file__), filename), "r") as f:
        return json.load(f)
