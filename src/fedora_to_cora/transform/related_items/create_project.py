import xml.etree.ElementTree as ET

from cora_python_client import CoraClient
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from common.common_data import create_record_link
from fedora_to_cora.transform.identifiers.create_identifier import create_identifier
from common.xml_utils import append_if_value, create_group, create_text


def create_related_item_type_project(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    """
    Create relatedItem elements of type project from the source record.

    Creates links to project for projectRelations elements with pd and fills data from projects.
    """
    controlled_items = _create_related_items_from_controlled_projects(
        source_record, cora_client
    )
    uncontrolled_items = _create_related_items_from_uncontrolled_projects(source_record)
    project_id_items = _create_related_items_from_funder_project_ids(source_record)

    return controlled_items + uncontrolled_items + project_id_items


def _create_related_items_from_controlled_projects(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    controlled_project_ids = source_record.findall(
        "./projectRelations/projectRelation/pid"
    )
    return [
        _create_controlled_project_link(pid.text, f"controlled{i}", cora_client)
        for i, pid in enumerate(controlled_project_ids)
        if pid.text
    ]


def _create_controlled_project_link(
    pid: str, repeat_id: str, cora_client: CoraClient
) -> ET.Element | None:
    """
    Create a relatedItem element of type project with a controlled project link.
    """

    project_cora_id = get_cora_id_by_old_id(
        pid, record_type="diva-project", cora_client=cora_client
    )

    return create_group(
        "relatedItem",
        type="project",
        otherType="link",
        repeatId=repeat_id,
        children=[
            create_record_link(
                name_in_data="project",
                record_type="diva-project",
                record_id=project_cora_id,
            )
        ],
    )


def _create_related_items_from_uncontrolled_projects(
    source_record: ET.Element,
) -> list[ET.Element | None]:
    uncontrolled_project_ids = source_record.findall("./projects/project/projectName")

    return [
        _create_uncontrolled_project(project_xml, f"uncontrolled{i}")
        for i, project_xml in enumerate(uncontrolled_project_ids)
    ]


def _create_uncontrolled_project(
    source_project: ET.Element, repeat_id: str
) -> ET.Element | None:
    """
    Create a relatedItem element of type project with an uncontrolled project link.
    """
    return create_group(
        "relatedItem",
        type="project",
        otherType="text",
        repeatId=repeat_id,
        children=[_create_title_info(source_project.text)],
    )


def _create_title_info(title: str | None):
    return create_group("titleInfo", children=[create_text("title", title)])


def _create_related_items_from_funder_project_ids(source_record):
    project_ids = source_record.findall("./funderInfos/funderInfo/projectNumber")
    return [
        _create_funder_project_id_link(project_id.text, f"funderProjectId{i}")
        for i, project_id in enumerate(project_ids)
        if project_id.text
    ]


def _create_funder_project_id_link(project_id: str, repeat_id: str):
    return create_group(
        "relatedItem",
        type="project",
        otherType="text",
        repeatId=repeat_id,
        children=[create_text("identifier", type="project", value=project_id)],
    )
