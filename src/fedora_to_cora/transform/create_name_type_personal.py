import xml.etree.ElementTree as ET

from cora_python_client import CoraClient
from common.common_data import create_record_link
from common.xml_utils import create_group, create_text
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from fedora_to_cora.transform.get_validation_type import (
    get_validation_type_from_fedora_record,
)


def create_name_type_personals(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element]:
    """
    Create a list of person names from all roles, merging them and ensuring unique repeatId.
    """

    role_terms_by_selector = [
        ("./authors/person", "aut"),
        ("./editors/person", "edt"),
    ]

    name_type_personals = []
    repeat_id = 0

    for selector, role_term in role_terms_by_selector:
        persons = source_record.findall(selector)
        for person in persons:
            if person is not None:
                name_type_personals.append(
                    create_name_type_personal(
                        person,
                        [role_term],
                        repeat_id,
                        cora_client,
                        single_role_only=_is_author_only_type(source_record),
                    )
                )
                repeat_id += 1

    for contributor in source_record.findall("./otherContributors/contributor"):
        role_terms = [
            marc_code.text
            for marc_code in contributor.findall("./roles/role/marcCode")
            if marc_code.text
        ]
        name_type_personals.append(
            create_name_type_personal(contributor, role_terms, repeat_id, cora_client)
        )
        repeat_id += 1

    return name_type_personals


def create_thesis_advisor(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    supervisors = source_record.findall("./supervisors/person")
    return [
        create_name_type_personal(
            supervisor,
            ["ths"],
            i,
            cora_client,
            single_role_only=True,
            otherType="thesisAdvisor",
        )
        for i, supervisor in enumerate(supervisors)
    ]


def create_opponents(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    opponents = source_record.findall("./opponents/person")
    return [
        create_name_type_personal(
            opponent,
            ["opn"],
            i,
            cora_client,
            single_role_only=True,
            otherType="opponent",
        )
        for i, opponent in enumerate(opponents)
    ]


def create_degree_supervisor(
    source_record: ET.Element, cora_client: CoraClient
) -> list[ET.Element | None]:
    examiners = source_record.findall("./examiners/person")
    return [
        create_name_type_personal(
            examiner,
            ["dgs"],
            i,
            cora_client,
            single_role_only=True,
            otherType="degreeSupervisor",
        )
        for i, examiner in enumerate(examiners)
    ]


def create_name_type_personal(
    person: ET.Element,
    role_terms: list[str],
    repeatId: int,
    cora_client: CoraClient,
    single_role_only: bool = False,
    otherType: str | None = None,
) -> ET.Element | None:
    """
    Create a cora person element from a classic person element.
    """
    # TODO Handle linked person

    return create_group(
        "name",
        type="personal",
        otherType=otherType,
        repeatId=str(repeatId),
        children=[
            (
                _create_person_link(person, cora_client)
                if _has_authority_pid(person)
                else None
            ),
            create_text("namePart", type="family", value=person.findtext("./lastName")),
            create_text("namePart", type="given", value=person.findtext("./firstName")),
            _create_date_part(person),
            _create_roles(role_terms, single_role_only),
            _create_name_identifier_local_id(
                _create_name_identifier_local_id(person.find("./localId"))
            ),
            _create_name_identifier_orcid(
                person.findtext("./identifiers/entry/personIdentifier/value")
            ),
            _create_affiliations(person, cora_client),
        ],
    )


def _create_person_link(
    person: ET.Element, cora_client: CoraClient
) -> ET.Element | None:
    authority_pid = person.findtext("./authorityPid")
    assert authority_pid is not None
    cora_id = get_cora_id_by_old_id(
        authority_pid, record_type="diva-person", cora_client=cora_client
    )
    return create_record_link("person", "diva-person", cora_id)


def _create_date_part(person: ET.Element) -> ET.Element | None:
    birth_year = person.findtext("./birthYear")
    death_year = person.findtext("./deathYear")

    has_birth_year = birth_year is not None and birth_year.strip() != ""
    has_death_year = death_year is not None and death_year.strip() != ""

    if not has_birth_year and not has_death_year:
        return None

    date_text = ""

    if has_birth_year and not has_death_year:
        date_text = birth_year
    elif not has_birth_year and has_death_year:
        date_text = f"-{death_year}"
    else:
        date_text = f"{birth_year}-{death_year}"

    return create_text("namePart", type="date", value=date_text)


def _create_roles(
    role_terms: list[str], single_role_only: bool
) -> list[ET.Element | None]:
    return [
        create_group(
            "role",
            repeatId=str(i) if not single_role_only else None,
            children=[
                create_text(
                    "roleTerm",
                    value=role_term,
                )
            ],
        )
        for i, role_term in enumerate(role_terms)
    ]


def _create_affiliations(
    person: ET.Element, cora_client: CoraClient
) -> list[ET.Element]:
    repeat_id = 0
    affiliations = []

    for organisation in person.findall("./organisations/organisation"):
        affiliations.append(create_affiliation(organisation, repeat_id, cora_client))
        repeat_id += 1

    research_group = person.findtext("./researchGroup")
    if research_group:
        affiliations.append(
            _create_affiliation_from_research_group(research_group, repeat_id)
        )

    return affiliations


def create_affiliation(
    organisation: ET.Element, repeat_id: int, cora_client: CoraClient
) -> ET.Element | None:
    controlled = organisation.find("./controlled")
    if controlled is not None and controlled.text == "true":
        return create_affiliation_for_controlled_organisation(
            organisation, repeat_id, cora_client
        )
    else:
        return create_affiliation_for_uncontrolled_organisation(organisation, repeat_id)


def create_affiliation_for_controlled_organisation(
    organisation: ET.Element, repeat_id: int, cora_client: CoraClient
) -> ET.Element | None:
    """
    Create an affiliation element for a controlled organisation.
    """

    organisation_id = organisation.find("./organisationId")

    assert organisation_id is not None and organisation_id.text

    return create_group(
        "affiliation",
        repeatId=str(repeat_id),
        children=[
            create_record_link(
                "organisation",
                "diva-organisation",
                get_cora_id_by_old_id(
                    organisation_id.text,
                    record_type="diva-organisation",
                    cora_client=cora_client,
                ),
            )
        ],
    )


def create_affiliation_for_uncontrolled_organisation(
    organisation: ET.Element, repeat_id: int
):
    """
    Create an affiliation element for an uncontrolled organisation.
    """
    return create_group(
        "affiliation",
        repeatId=str(repeat_id),
        children=[
            create_text(
                "namePart",
                value=organisation.findtext("./organisationNameUncontrolled"),
            )
        ],
    )


def _create_affiliation_from_research_group(
    research_group: str, repeat_id: int
) -> ET.Element | None:
    return create_group(
        "affiliation",
        repeatId=str(repeat_id),
        children=[
            create_text("namePart", value=research_group),
            create_text("description", value="researchGroup"),
        ],
    )


def _is_author_only_type(source_record: ET.Element) -> bool:
    """
    Check if the validation type only allows a single role (author)
    """

    author_only_validation_types = {
        "diva_degree-project",
    }
    validation_type = get_validation_type_from_fedora_record(source_record)

    return validation_type in author_only_validation_types


def _create_name_identifier_orcid(orcid: str | None):
    if orcid is None:
        return None
    return create_text("nameIdentifier", type="orcid", value=orcid.replace("x", "X"))


def _create_name_identifier_local_id(local_id: ET.Element | None):
    if local_id is None:
        return None

    return create_text("nameIdentifier", type="localId", value=local_id.text)


def _has_authority_pid(
    source_record: ET.Element,
) -> bool:
    authority_pid = source_record.findtext("./authorityPid")
    return authority_pid is not None and len(authority_pid) > 0
