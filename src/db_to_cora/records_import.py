import re
import xml.etree.ElementTree as ET
import logging
from typing import Callable

from cora_python_client import (
    CoraClient,
    CoraConflictError,
    CoraError,
    CoraRecord,
    CoraValidationError,
)
from common.threads import run_with_threads
from cora.validate import validate_record
from cora.create import create_record, is_success_result
from db_to_cora.update_relations import RelationMapping, update_relations

logger = logging.getLogger(__name__)


def records_import(
    cora_client: CoraClient,
    record_type: str,
    source_records: list[ET.Element],
    transform_function: Callable[[ET.Element], ET.Element],
    relation_mappings: list[RelationMapping] | None = None,
    workers: int | None = None,
    apply: bool = False,
):
    logger.info(
        f"Importing records for type: {record_type} to Cora system: {cora_client.base_url}"
    )
    print(
        f"Importing records for type: {record_type} to Cora system: {cora_client.base_url}"
    )

    if apply:
        apply_import(
            record_type,
            source_records,
            transform_function,
            cora_client,
            workers,
            relation_mappings,
        )
    else:
        dry_run(
            record_type,
            source_records,
            transform_function,
            cora_client,
        )


def apply_import(
    record_type: str,
    source_records: list[ET.Element],
    transform_function: Callable[[ET.Element], ET.Element],
    cora_client: CoraClient,
    workers: int | None = None,
    relation_mappings: list[RelationMapping] | None = None,
):
    def process_record(source_record: ET.Element):
        logger.info(
            f"Processing {record_type} with old id {source_record.findtext('./old_id')}"
        )
        old_id = source_record.findtext("./old_id")
        try:
            transformed_record = transform_function(source_record)
        except Exception as e:
            old_id = source_record.findtext("./old_id")
            logger.error(f"Failed to transform record with old id {old_id}: {e}")
            raise e

        try:
            created_record = cora_client.create_record(
                transformed_record, record_type=record_type
            )
            return source_record, created_record

        except CoraConflictError as e:
            if (
                f"A record matching the unique rule with [key: oldId, value: {old_id}] already exists in the system"
                in e.message
            ):
                logger.warning(
                    f"Record with old id {old_id} already exists. Skipping creation."
                )
                return source_record, None
        except CoraError as e:
            logger.error(f"Failed to create record with old id {old_id}: {e}")
            raise e

    record_mapping = run_with_threads(
        source_records,
        process_record,
        workers=workers,
        desc=f"Creating {record_type} records",
    )
    print(f"Created {len(record_mapping)} records.")
    if relation_mappings:
        print(f"Updating relations for {len(record_mapping)} records.")
        update_relations(
            record_mapping,
            relation_mappings,
            record_type=record_type,
            cora_client=cora_client,
        )


def dry_run(
    record_type: str,
    source_records: list[ET.Element],
    transform_function: Callable[[ET.Element], ET.Element],
    cora_client: CoraClient,
    workers: int | None = None,
):
    transformed_records = [transform_function(record) for record in source_records]
    validation_results = run_with_threads(
        transformed_records,
        lambda record: _validate_record(
            record, record_type=record_type, cora_client=cora_client
        ),
        workers=workers,
        desc=f"Validating {record_type} records",
    )
    valid_count = sum(1 for valid, _ in validation_results if valid)
    invalid_count = sum(1 for valid, _ in validation_results if not valid)
    print(f"✅ {valid_count} valid")
    if invalid_count > 0:
        print(f"❌ {invalid_count} invalid")


def _validate_record(record: ET.Element, record_type: str, cora_client: CoraClient):
    try:
        cora_client.validate_record(record, record_type=record_type)
        return True, None
    except CoraValidationError as e:
        return False, str(e)
