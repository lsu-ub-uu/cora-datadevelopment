import xml.etree.ElementTree as ET
from common.common_data import create_record_link
from common.xml_utils import create_group, create_text
from cora_python_client import CoraClient
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id


def create_name_type_corporate_othertype_funder(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    funder_infos = source_record.findall("./funderInfos/funderInfo")
    if funder_infos is None:
        return []

    return [
        _create_funder(funder_info, cora_client, index)
        for index, funder_info in enumerate(funder_infos)
        if funder_info is not None and len(funder_info) > 0
    ]


def _create_funder(funder_info: ET.Element, cora_client: CoraClient, index: int):
    return create_group(
        "name",
        type="corporate",
        otherType="funder",
        repeatId=str(index),
        children=[
            _create_funder_link(funder_info, cora_client),
            create_group("role", [create_text("roleTerm", "fnd")]),
        ],
    )


def _create_funder_link(
    funder_info: ET.Element, cora_client: CoraClient
) -> ET.Element | None:
    funder_old_id = funder_info.findtext("./funder/funderId")

    if funder_old_id is None:
        return None
    funder_cora_id = get_cora_id_by_old_id(
        old_id=funder_old_id,
        cora_client=cora_client,
        record_type="diva-funder",
    )
    return create_record_link(
        "funder",
        "diva-funder",
        funder_cora_id,
    )


def _create_project_identifier(funder_info: ET.Element) -> ET.Element | None:
    return create_text(
        "identifier", type="project", value=funder_info.findtext("./projectNumber")
    )
