from cora_python_client import CoraClient

from classic.get_publishers import get_publishers
from db_to_cora.publisher_transform import transform_publisher
from db_to_cora.records_import import records_import


def publishers_migrate(
    cora_client: CoraClient,
    db_host: str,
    db_port: int,
    db_name: str,
    db_user: str,
    db_password: str,
    workers: int | None = None,
) -> int:
    classic_publishers = get_publishers(
        db_host=db_host,
        db_port=db_port,
        db_name=db_name,
        db_user=db_user,
        db_password=db_password,
    ).findall(".//DATA_RECORD")

    records_import(
        cora_client,
        record_type="diva-publisher",
        source_records=classic_publishers,
        transform_function=transform_publisher,
        workers=workers,
        apply=True,
    )

    return len(classic_publishers)
