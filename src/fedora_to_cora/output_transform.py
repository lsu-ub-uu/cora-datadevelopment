import xml.etree.ElementTree as ET

from cora_python_client import CoraClient
from common.xml_utils import append_if_value, create_group, create_text

from fedora_to_cora.transform.create_name_type_corporate import (
    create_name_type_corporate,
)
from fedora_to_cora.transform.patent.create_patent_country import create_patent_country
from fedora_to_cora.transform.patent.create_date_other_type_patent import (
    create_date_other_type_patent,
)
from fedora_to_cora.transform.create_note_type_publication_status import (
    create_note_type_publication_status,
)
from fedora_to_cora.transform.create_genre_type_subcategory import (
    create_genre_type_subcategory,
)
from fedora_to_cora.transform.create_admin_info import create_admin_info
from fedora_to_cora.transform.create_language import create_language
from fedora_to_cora.transform.create_record_info import create_record_info
from fedora_to_cora.transform.create_genre_type_content_type import (
    create_genre_type_content_type,
)
from fedora_to_cora.transform.create_subject_authority_diva import (
    create_subject_authority_diva,
)
from fedora_to_cora.transform.create_title_info import (
    create_title_info,
    create_title_info_type_alternative,
)
from fedora_to_cora.transform.create_subject import create_subjects
from fedora_to_cora.transform.create_artistic_work import create_artistic_work
from fedora_to_cora.transform.create_genre_type_output_type import (
    create_genre_type_output_type,
)
from fedora_to_cora.transform.create_name_type_personal import (
    create_degree_supervisor,
    create_name_type_personals,
    create_opponents,
    create_thesis_advisor,
)
from fedora_to_cora.transform.create_abstracts import create_abstracts

from fedora_to_cora.transform.create_type_of_resource import create_type_of_resource
from fedora_to_cora.transform.degree_project.create_academic_semester import (
    create_academic_semester,
)
from fedora_to_cora.transform.identifiers.create_doi_se_libr import (
    create_identifier_doi,
    create_identifier_se_libr,
)
from fedora_to_cora.transform.patent.create_patent_holder import create_patent_holder
from fedora_to_cora.transform.related_items.create_book import create_book
from fedora_to_cora.transform.related_items.create_conference import (
    create_related_item_type_conference,
)
from fedora_to_cora.transform.identifiers.create_isbn import create_identifier_type_isbn
from fedora_to_cora.transform.create_origin_info import create_origin_info
from fedora_to_cora.transform.create_physical_description import (
    create_physical_description,
)
from fedora_to_cora.transform.create_classification_authority_ssif import (
    create_classification_authority_ssif,
)
from fedora_to_cora.transform.identifiers.create_identifier import create_identifier
from fedora_to_cora.transform.create_note import create_note
from fedora_to_cora.transform.create_location import (
    create_locations,
    create_location_display_label_order_link,
)
from fedora_to_cora.transform.create_subject_authority_sdg import (
    create_subject_authority_sdg,
)
from fedora_to_cora.transform.related_items.create_funder import (
    create_name_type_corporate_othertype_funder,
)
from fedora_to_cora.transform.related_items.create_journal import (
    create_related_item_type_journal,
)
from fedora_to_cora.transform.related_items.create_proceeding import (
    create_related_item_type_proceeding,
)
from fedora_to_cora.transform.related_items.create_series import (
    create_related_item_type_series,
)

from fedora_to_cora.transform.degree_project.create_student_degree import (
    create_student_degrees,
)
from fedora_to_cora.transform.degree_project.create_external_collaboration import (
    create_external_collaborations,
)
from fedora_to_cora.transform.create_degree_granting_institution import (
    create_degree_granting_institution,
)

from fedora_to_cora.transform.related_items.create_project import (
    create_related_item_type_project,
)
from fedora_to_cora.transform.thesis.create_defence_or_presentation import (
    create_defence_or_presentation,
)
from fedora_to_cora.transform.artistic_output.create_artistic_output import (
    create_duration,
    create_note_type_context,
    create_techniques,
    create_materials,
    create_types,
)

from fedora_to_cora.transform.related_items.create_publication_channel import (
    create_publication_channel,
)
from fedora_to_cora.utils import (
    is_not_part_of_book_or_conference,
    is_part_of_book,
    is_part_of_conference,
)


def transform_to_cora_output(
    source_record: ET.Element, cora_client: CoraClient
) -> ET.Element:
    output = create_group(
        "output",
        children=[
            create_record_info(source_record, cora_client),
            create_text("dataQuality", "2026"),
            create_genre_type_output_type(source_record),
            create_genre_type_subcategory(source_record),
            create_language(source_record),
            create_note_type_publication_status(source_record),
            create_artistic_work(source_record),
            create_genre_type_content_type(source_record),
            create_title_info(source_record),
            create_name_type_personals(source_record, cora_client),
            create_name_type_corporate(source_record, cora_client),
            create_note(
                source_record, type="creatorCount", source_selector="./noOfContributors"
            ),
            create_type_of_resource(source_record),
            create_types(source_record),
            create_materials(source_record),
            create_techniques(source_record),
            create_duration(source_record),
            create_physical_description(source_record),
            create_note_type_context(source_record),
            create_abstracts(source_record),
            create_subjects(source_record),
            create_date_other_type_patent(source_record),
            create_patent_holder(source_record),
            create_patent_country(source_record),
            create_origin_info(source_record, cora_client),
            create_classification_authority_ssif(source_record),
            create_subject_authority_sdg(source_record),
            create_subject_authority_diva(source_record, cora_client),
            create_title_info_type_alternative(source_record),
            (
                create_identifier_type_isbn(source_record)
                if is_not_part_of_book_or_conference(source_record)
                else None
            ),
            create_identifier(source_record, type="isrn"),
            create_identifier(source_record, type="patentNumber"),
            (
                create_identifier_doi(source_record)
                if is_not_part_of_book_or_conference(source_record)
                else None
            ),
            create_identifier(source_record, type="pmid"),
            create_identifier(source_record, type="wos", source_selector="./isi"),
            create_identifier(
                source_record, type="scopus", source_selector="./scopusId"
            ),
            (
                create_identifier_se_libr(source_record)
                if is_not_part_of_book_or_conference(source_record)
                else None
            ),
            create_identifier(source_record, type="archiveNumber"),
            create_identifier(source_record, type="localId"),
            create_locations(source_record),
            create_location_display_label_order_link(source_record),
            create_note(source_record, type="external", source_selector="./note"),
            create_academic_semester(source_record),
            create_student_degrees(source_record, cora_client),
            create_external_collaborations(source_record),
            create_degree_granting_institution(source_record, cora_client),
            create_thesis_advisor(source_record, cora_client),
            create_degree_supervisor(source_record, cora_client),
            create_opponents(source_record, cora_client),
            create_defence_or_presentation(source_record),
            create_related_item_type_journal(source_record, cora_client),
            (
                create_book(source_record, cora_client)
                if is_part_of_book(source_record)
                else None
            ),
            (
                create_related_item_type_proceeding(source_record, cora_client)
                if is_part_of_conference(source_record)
                else None
            ),
            create_related_item_type_conference(source_record),
            create_publication_channel(source_record),
            (
                create_related_item_type_series(source_record, cora_client)
                if is_not_part_of_book_or_conference(source_record)
                else None
            ),
            create_related_item_type_project(source_record, cora_client),
            create_name_type_corporate_othertype_funder(source_record, cora_client),
            create_admin_info(source_record),
        ],
    )

    assert output is not None
    return output
