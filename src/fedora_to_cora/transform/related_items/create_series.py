import xml.etree.ElementTree as ET

from cora_python_client import CoraClient
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from common.common_data import create_record_link
from fedora_to_cora.transform.identifiers.create_identifier import create_identifier
from common.xml_utils import append_if_value, create_group, create_text


def create_related_item_type_series(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element]:
    """
    Create relatedItem elements of type series from the source record.

    Creates links to series for seriesInfo elements with seriesId and fills data from uncontrolledSeriesInfo.
    """
    controlled_items = _create_related_items_from_controlled_series(
        source_record, cora_client
    )
    uncontrolled_items = _create_related_items_from_uncontrolled_series(source_record)

    return [item for item in controlled_items + uncontrolled_items if item is not None]


def _create_related_items_from_controlled_series(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    controlled_series_infos = source_record.findall("./seriesInfos/seriesInfo")
    return [
        _create_controlled_series(series_info, f"controlled{i}", cora_client)
        for i, series_info in enumerate(controlled_series_infos)
        if series_info.findtext("series/seriesId") is not None
    ]


def _create_controlled_series(
    series_info: ET.Element, repeat_id: str, cora_client: CoraClient
) -> ET.Element | None:
    """
    Create a relatedItem element of type series with a controlled series link.
    """
    series_id = series_info.findtext("series/seriesId")
    assert series_id is not None

    series_cora_id = get_cora_id_by_old_id(
        series_id, record_type="diva-series", cora_client=cora_client
    )

    return create_group(
        "relatedItem",
        [
            create_record_link(
                name_in_data="series",
                record_type="diva-series",
                record_id=series_cora_id,
            ),
            create_text("partNumber", series_info.findtext("numberInSeries")),
        ],
        type="series",
        otherType="link",
        repeatId=repeat_id,
    )


def _create_related_items_from_uncontrolled_series(
    source_record: ET.Element,
) -> list[ET.Element | None]:
    uncontrolled_series_infos = source_record.findall("./uncontrolledSeriesInfo")

    return [
        _create_uncontrolled_series(uncontrolled_series_info, f"uncontrolled{i}")
        for i, uncontrolled_series_info in enumerate(uncontrolled_series_infos)
    ]


def _create_uncontrolled_series(
    uncontrolled_series_info: ET.Element, repeat_id: str
) -> ET.Element | None:
    return create_group(
        "relatedItem",
        [
            _create_title_info(uncontrolled_series_info),
            create_identifier(
                source_record=uncontrolled_series_info,
                type="issn",
                source_selector="./series/issn",
                displayLabel="pissn",
            ),
            create_identifier(
                source_record=uncontrolled_series_info,
                type="issn",
                source_selector="./series/eissn",
                displayLabel="eissn",
            ),
            create_text(
                "partNumber", uncontrolled_series_info.findtext("numberInSeries")
            ),
        ],
        type="series",
        otherType="text",
        repeatId=repeat_id,
    )


def _create_title_info(uncontrolled_series_info: ET.Element) -> ET.Element | None:
    series_name_uncontrolled = uncontrolled_series_info.findtext(
        "./series/seriesNameUncontrolled"
    )
    series_title = uncontrolled_series_info.find("./series/seriesTitle")

    if series_name_uncontrolled is not None:
        return create_group(
            "titleInfo",
            children=[
                create_text(
                    "title",
                    series_name_uncontrolled,
                )
            ],
        )
    elif series_title is not None:
        return create_group(
            "titleInfo",
            children=[
                create_text(
                    "title",
                    series_title.findtext("mainTitle"),
                ),
                create_text(
                    "subtitle",
                    series_title.findtext("subTitle"),
                ),
            ],
        )
