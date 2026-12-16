from classic.get_series import get_series
from cora_python_client import CoraClient
from db_to_cora.series_transform import transform_series
from db_to_cora.records_import import records_import
from db_to_cora.update_relations import RelationMapping


def series_migrate(
    cora_client: CoraClient,
    db_host: str,
    db_port: int,
    db_name: str,
    db_user: str,
    db_password: str,
    domain: str,
    workers: int | None = None,
) -> int:
    classic_series = get_series(
        db_host=db_host,
        db_port=db_port,
        db_name=db_name,
        db_user=db_user,
        db_password=db_password,
        domain=domain,
    ).findall(".//DATA_RECORD")

    records_import(
        cora_client,
        record_type="diva-series",
        source_records=classic_series,
        transform_function=lambda record: transform_series(record, cora_client),
        relation_mappings=[
            RelationMapping(
                old_relation_tag="relative_id_host",
                new_relation_link="topic",
                new_relation_type="host",
            ),
            RelationMapping(
                old_relation_tag="relative_id_preceding",
                new_relation_link="topic",
                new_relation_type="preceding",
            ),
        ],
        workers=workers,
        apply=True,
    )

    return len(classic_series)
