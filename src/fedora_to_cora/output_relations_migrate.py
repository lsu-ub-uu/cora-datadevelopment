from common.xml_utils import create_group
from fedora_to_cora.output_migration_result import OutputMigrationResult, OutputRelation
from typing import Literal
from cora_python_client import CoraClient, CoraRecord
from cora.get_cora_id_by_old_id import get_cora_id_by_old_id
from common.common_data import create_record_link


class OutputRelationMigrationResult:
    def __init__(
        self,
        status: Literal["NO_RELATIONS", "UPDATED", "FAILED"],
        pid: str,
        cora_id: str | None,
        error: str | None,
    ):
        self.pid = pid
        self.cora_id = cora_id
        self.status = status
        self.error = error


def migrate_output_relations(
    output_migration_result: OutputMigrationResult, cora_client: CoraClient
) -> OutputRelationMigrationResult:
    if len(output_migration_result.relations) == 0:
        return OutputRelationMigrationResult(
            status="NO_RELATIONS",
            pid=output_migration_result.pid,
            cora_id=output_migration_result.cora_id,
            error=None,
        )

    assert output_migration_result.cora_id is not None

    try:
        cora_record = cora_client.get_record(
            record_type="diva-output", record_id=output_migration_result.cora_id
        )
        updated_record = _add_relations(
            cora_record, output_migration_result.relations, cora_client
        )
        cora_client.update_record(updated_record)
    except Exception as e:
        return OutputRelationMigrationResult(
            status="FAILED",
            pid=output_migration_result.pid,
            cora_id=output_migration_result.cora_id,
            error=str(e),
        )

    return OutputRelationMigrationResult(
        status="UPDATED",
        pid=output_migration_result.pid,
        cora_id=output_migration_result.cora_id,
        error=None,
    )


def _add_relations(
    record: CoraRecord, relations: list[OutputRelation], cora_client: CoraClient
):
    xml_relations = _transform_relations(relations, cora_client)
    for rel in xml_relations:
        record.data_group.append(rel)
    return record


def _transform_relations(relations: list[OutputRelation], cora_client: CoraClient):
    return [
        _transform_relation(relation, cora_client, repeat_id=str(index))
        for index, relation in enumerate(relations)
    ]


def _transform_relation(
    relation: OutputRelation, cora_client: CoraClient, repeat_id: str
):
    relation_cora_id = get_cora_id_by_old_id(
        relation.pid, record_type="diva-output", cora_client=cora_client
    )

    relation_xml = create_group(
        "related",
        type="constituent" if relation.type == "constituent" else None,
        repeatId=repeat_id,
        children=[
            create_record_link(
                "output", record_type="diva-output", record_id=relation_cora_id
            )
        ],
    )
    assert relation_xml is not None
    return relation_xml
