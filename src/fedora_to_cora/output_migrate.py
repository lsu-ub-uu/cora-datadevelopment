import xml.etree.ElementTree as ET
import logging
from common.xml_utils import pretty_print_xml
from common.xml_validate import validate_xml, XMLValidationError
from cora_python_client import (
    CoraClient,
    CoraRecord,
    CoraValidationError,
    CoraError,
    CoraConflictError,
)
from fedora_to_cora.output_migration_result import OutputMigrationResult
from fedora_to_cora.attachments_migrate import attachments_migrate
from fedora_to_cora.output_transform import transform_to_cora_output
from fedora_to_cora.transform.transform_output_to_classic_quality import (
    transform_output_to_classic_quality,
)
from fedora_to_cora.fedora_publication_spec import fedora_publication_xml_spec
from fedora_to_cora.create_relations import create_relations

logger = logging.getLogger(__name__)


def output_migrate(
    source_record: ET.Element,
    cora_client: CoraClient,
    apply: bool = False,
    with_binaries: bool = False,
    fedora_url: str | None = "",
) -> OutputMigrationResult:
    """
    Migrates a Fedora XML publication record and its attached binaries to Cora.
    """
    pid = source_record.findtext("./pid")
    publication_type = source_record.findtext("./publicationType/publicationTypeCode")
    cora_id = None
    relations = []
    assert pid is not None

    try:
        validate_xml(source_record, fedora_publication_xml_spec)
    except XMLValidationError as e:
        return OutputMigrationResult(
            pid,
            publication_type,
            status="INPUT_VALIDATION_FAILED",
            errors=[str(e)],
        )

    try:
        cora_output = transform_to_cora_output(source_record, cora_client)
    except Exception as e:
        return OutputMigrationResult(
            pid,
            publication_type,
            status="FAILED",
            errors=[f"Failed to transform to cora output: {e}"],
        )

    try:
        cora_client.validate_record(cora_output, record_type="diva-output")
    except CoraValidationError as validation_error:
        return _handle_failed_cora_validation(
            validation_error.errors,
            pid,
            publication_type,
            source_record,
            cora_output,
            cora_client,
            apply,
            with_binaries,
            fedora_url,
        )
    except CoraError as validation_error:
        return OutputMigrationResult(
            pid,
            publication_type,
            status="FAILED",
            errors=[str(validation_error)],
        )

    if apply:
        try:
            created_record = cora_client.create_record(
                cora_output, record_type="diva-output"
            )
            cora_id = created_record.id
        except Exception as e:
            return OutputMigrationResult(
                pid,
                publication_type,
                status="FAILED",
                errors=([str(e)]),
            )
        relations = create_relations(source_record)

        if with_binaries:
            success, errors = _migrate_attachments_with_rollback(
                source_record,
                created_record,
                cora_client,
                fedora_url=fedora_url,
            )
            if not success:
                return OutputMigrationResult(
                    pid,
                    publication_type=publication_type,
                    status="FAILED",
                    errors=errors,
                )

    return OutputMigrationResult(
        pid,
        publication_type=publication_type,
        status="SUCCESS",
        cora_id=cora_id,
        relations=relations,
    )


def _migrate_attachments_with_rollback(
    source_record: ET.Element,
    created_record: CoraRecord,
    cora_client: CoraClient,
    *,
    fedora_url: str | None = "",
) -> tuple[bool, list[str] | None]:
    success, errors = attachments_migrate(
        source_record,
        created_record,
        cora_client,
        fedora_url=fedora_url,
    )

    if not success:
        logger.error(
            f"❌ Failed to migrate attachments for record with old id {source_record.findtext('.//pid')} Rolling back."
        )
        cora_client.delete_record(created_record)

    return success, errors


def _handle_failed_cora_validation(
    errors: list[str] | None,
    pid: str,
    publication_type: str | None,
    source_record: ET.Element,
    cora_output: ET.Element,
    cora_client: CoraClient,
    apply: bool,
    with_binaries: bool = False,
    fedora_url: str | None = "",
) -> OutputMigrationResult:
    if _has_duplicate_old_id(errors, pid):
        logger.info(
            f"➡️ Skipped record with oldId {pid} due to duplicate record found when creating classic quality record. Errors: {errors}"
        )
        return OutputMigrationResult(
            pid,
            publication_type,
            status="SKIPPED",
            errors=["A record with the same oldId already exists in the system"],
        )

    return _migrate_record_as_classic_quality(
        errors,
        pid,
        publication_type,
        source_record,
        cora_output,
        cora_client,
        apply,
        with_binaries,
        fedora_url,
    )


def _migrate_record_as_classic_quality(
    errors: list[str] | None,
    pid: str,
    publication_type: str | None,
    source_record: ET.Element,
    cora_output: ET.Element,
    cora_client: CoraClient,
    apply: bool,
    with_binaries: bool = False,
    fedora_url: str | None = "",
) -> OutputMigrationResult:
    classic_quality_record = transform_output_to_classic_quality(cora_output, errors)

    if not apply:
        logger.warning(
            f"Validating classic quality record for old id {pid}:\n{pretty_print_xml(classic_quality_record)}"
        )
        return _dry_run_classic_quality_migration(
            classic_quality_record, pid, publication_type, cora_client, errors
        )
    else:
        logger.warning(
            f"Creating classic quality record for old id {pid}:\n{pretty_print_xml(classic_quality_record)}"
        )
        return _apply_classic_quality_migration(
            classic_quality_record,
            pid,
            publication_type,
            cora_client,
            errors,
            source_record=source_record,
            with_binaries=with_binaries,
            fedora_url=fedora_url,
        )


def _dry_run_classic_quality_migration(
    classic_quality_record: ET.Element,
    pid: str,
    publication_type: str | None,
    cora_client: CoraClient,
    errors: list[str] | None,
) -> OutputMigrationResult:
    try:
        cora_client.validate_record(classic_quality_record, record_type="diva-output")
    except CoraValidationError as validation_error:
        return OutputMigrationResult(
            pid,
            publication_type,
            status="FAILED",
            errors=validation_error.errors,
        )
    except CoraError as validation_error:
        return OutputMigrationResult(
            pid,
            publication_type,
            status="FAILED",
            errors=[str(validation_error)],
        )
    return OutputMigrationResult(
        pid,
        publication_type,
        status="CLASSIC_QUALITY",
        errors=errors,
    )


def _apply_classic_quality_migration(
    classic_quality_record: ET.Element,
    pid: str,
    publication_type: str | None,
    cora_client: CoraClient,
    errors: list[str] | None,
    *,
    source_record: ET.Element,
    with_binaries: bool = False,
    fedora_url: str | None = "",
):
    try:
        created_record = cora_client.create_record(
            classic_quality_record, record_type="diva-output"
        )
    except CoraError as error:
        if _create_failed_due_to_duplicate(error, pid):
            return OutputMigrationResult(
                pid,
                publication_type,
                status="SKIPPED",
                errors=["A record with the same oldId already exists in the system"],
            )
        else:
            logger.error(
                f"❌ Failed to create classic quality record for old id {pid}. {error}"
            )
            return OutputMigrationResult(
                pid, publication_type, status="FAILED", errors=[str(error)]
            )

    if with_binaries:
        success, attachment_errors = _migrate_attachments_with_rollback(
            source_record,
            created_record,
            cora_client,
            fedora_url=fedora_url,
        )
        if not success:
            return OutputMigrationResult(
                pid,
                publication_type,
                status="FAILED",
                errors=attachment_errors,
            )
    return OutputMigrationResult(
        pid,
        publication_type,
        status="CLASSIC_QUALITY",
        errors=errors,
        cora_id=created_record.id,
        relations=create_relations(classic_quality_record),
    )


def _has_duplicate_old_id(errors: list[str] | None, old_id: str) -> bool:

    return errors is not None and any(
        error
        == f"A record matching the unique rule with [key: oldId, value: {old_id}] already exists in the system"
        for error in errors
    )


def _create_failed_due_to_duplicate(error: CoraError, old_id: str) -> bool:
    return isinstance(error, CoraConflictError) and (
        f"A record matching the unique rule with [key: oldId, value: {old_id}] already exists in the system"
        in error.message
    )
