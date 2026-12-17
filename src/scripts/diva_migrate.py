import logging

from cora_python_client import CoraClient

from common.arg_parser import (
    create_argument_parser,
    classic_arguments,
    common_arguments,
)
from common.logging_config import configure_logging
from common.environment import load_environment

from cora_to_cora.organisations_migrate import organisations_migrate
from db_to_cora.publishers_migrate import publishers_migrate
from db_to_cora.funders_migrate import funders_migrate
from db_to_cora.journals_migrate import journals_migrate
from db_to_cora.subjects_migrate import subjects_migrate
from db_to_cora.programmes_migrate import programmes_migrate
from db_to_cora.courses_migrate import courses_migrate
from db_to_cora.series_migrate import series_migrate
from fedora_to_cora.persons_migrate import migrate_persons
from scripts.outputs_import import outputs_import

logger = logging.getLogger(__name__)


def main():
    load_environment()
    argparser = create_argument_parser(
        description="Migrate data from DiVA Classic to DiVA on Cora",
        arguments={
            "--domain": {
                "help": "Domain to migrate",
                "type": str,
                "required": True,
            },
            **common_arguments,
            **classic_arguments,
            "--include-common-data": {
                "help": "Include common data (publishers, funders, journals) in the migration",
                "action": "store_true",
            },
            "--record-types": {
                "help": "Comma-separated list of record types to migrate. Available types: publishers, funders, journals, organisations, subjects, series, programmes, courses. If not specified, all types are migrated.",
                "type": str,
                "default": None,
            },
            "--outputs": {
                "help": "Include outputs in the migration",
                "action": "store_true",
            },
            "--persons": {
                "help": "Include persons in the migration",
                "action": "store_true",
            },
            "--xml-dir": {
                "help": "Directory containing XML files for the migration",
                "type": str,
            },
        },
    )
    args = argparser.parse_args()
    configure_logging()

    # Parse record types
    all_common_types = ["publishers", "funders", "journals"]
    all_domain_types = ["organisations", "subjects", "series", "programmes", "courses"]
    all_types = all_common_types + all_domain_types

    if args.record_types:
        selected_types = [t.strip() for t in args.record_types.split(",")]
        invalid_types = [t for t in selected_types if t not in all_types]
        if invalid_types:
            print(f"Error: Invalid record types: {invalid_types}")
            print(f"Available types: {all_types}")
            return
    else:
        selected_types = all_types

    print(r"""
 _______   __  __     __   ______         __       __  __                                 __       ______            
/       \ /  |/  |   /  | /      \       /  \     /  |/  |                               /  |     /      \           
$$$$$$$  |$$/ $$ |   $$ |/$$$$$$  |      $$  \   /$$ |$$/   ______    ______   ______   _$$ |_   /$$$$$$  |  ______  
$$ |  $$ |/  |$$ |   $$ |$$ |__$$ |      $$$  \ /$$$ |/  | /      \  /      \ /      \ / $$   |  $$$  \$$ | /      \ 
$$ |  $$ |$$ |$$  \ /$$/ $$    $$ |      $$$$  /$$$$ |$$ |/$$$$$$  |/$$$$$$  |$$$$$$  |$$$$$$/   $$$$  $$ |/$$$$$$  |
$$ |  $$ |$$ | $$  /$$/  $$$$$$$$ |      $$ $$ $$/$$ |$$ |$$ |  $$ |$$ |  $$/ /    $$ |  $$ | __ $$ $$ $$ |$$ |  $$/ 
$$ |__$$ |$$ |  $$ $$/   $$ |  $$ |      $$ |$$$/ $$ |$$ |$$ \__$$ |$$ |     /$$$$$$$ |  $$ |/  |$$ \$$$$ |$$ |      
$$    $$/ $$ |   $$$/    $$ |  $$ |      $$ | $/  $$ |$$ |$$    $$ |$$ |     $$    $$ |  $$  $$/ $$   $$$/ $$ |      
$$$$$$$/  $$/     $/     $$/   $$/       $$/      $$/ $$/  $$$$$$$ |$$/       $$$$$$$/    $$$$/   $$$$$$/  $$/       
                                                          /  \__$$ |                                                 
                                                          $$    $$/                                                  
                                                           $$$$$$/                                                   
                                                           
""")

    cora_client = CoraClient(args.cora_url)
    cora_client.login_with_app_token(login_id=args.login_id, app_token=args.app_token)
    logger.info(f"=== Migration started for {args.domain} to {args.cora_url} ===")

    # Determine which common types to migrate
    common_types_to_migrate = [t for t in all_common_types if t in selected_types]
    if args.include_common_data and common_types_to_migrate:
        print(f"=== Start migrating common data to {args.cora_url} ===")
        print(f"    Record types: {common_types_to_migrate}")

        if "publishers" in selected_types:
            migrate_publishers(args, cora_client)
        if "funders" in selected_types:
            migrate_funders(args, cora_client)
        if "journals" in selected_types:
            migrate_journals(args, cora_client)
        # TODO Persons
        # TODO Projects

        print("=== Common data migration completed ===")
    elif not args.include_common_data:
        print(
            "Skipping migrating common data, since --include-common-data arg is not set"
        )

    # Determine which domain types to migrate
    domain_types_to_migrate = [t for t in all_domain_types if t in selected_types]
    if domain_types_to_migrate:
        print(
            f"=== Start migrating data for {args.domain} domain to {args.cora_url} ==="
        )
        print(f"    Record types: {domain_types_to_migrate}")

        if "organisations" in selected_types:
            migrate_organisations(args, cora_client)
        if "subjects" in selected_types:
            migrate_subjects(args, cora_client)
        if "series" in selected_types:
            migrate_series(args, cora_client)
        if "programmes" in selected_types:
            migrate_programmes(args, cora_client)
        if "courses" in selected_types:
            migrate_courses(args, cora_client)

        if args.persons:
            if not args.xml_dir:
                raise ValueError(
                    "XML directory must be specified for migrating persons"
                )
            migrate_persons(
                xml_dir=args.xml_dir,
                login_id=args.login_id,
                app_token=args.app_token,
                workers=args.workers,
                cora_url=args.cora_url,
            )
        if args.outputs:
            if not args.xml_dir:
                raise ValueError(
                    "XML directory must be specified for migrating outputs"
                )
            outputs_import(
                xml_dir=args.xml_dir,
                login_id=args.login_id,
                app_token=args.app_token,
                processes=args.workers,
                apply=True,
                binaries=True,
                fedora_url=args.fedora_url,
                cora_url=args.cora_url,
                persons=False,
            )

        print(f"=== Data migration for {args.domain} domain completed ===")
    logger.info(f"=== Migration completed for {args.domain} to {args.cora_url} ===")


def migrate_publishers(args, cora_client: CoraClient):
    print("--- Start migrating publishers")
    num_publishers = publishers_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        workers=args.workers,
    )
    print(f"--- {num_publishers} Publishers imported to Cora ---")


def migrate_funders(args, cora_client: CoraClient):
    print("--- Start migrating funders")
    num_funders = funders_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        workers=args.workers,
    )
    print(f"--- {num_funders} Funders imported to Cora ---")


def migrate_journals(args, cora_client: CoraClient):
    print("--- Start migrating journals ")
    num_journals = journals_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        workers=args.workers,
    )
    print(f"--- {num_journals} Journals imported to Cora ---")


def migrate_organisations(args, cora_client: CoraClient):
    print(f"--- Start migrating organisations for {args.domain} ---")
    num_organisations = organisations_migrate(
        cora_client, args.domain, workers=args.workers or 1
    )
    print(f"--- {num_organisations} Organisations migrated ---")


def migrate_subjects(args, cora_client: CoraClient):
    print(f"--- Start migrating subjects for {args.domain} ---")
    num_subjects = subjects_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        domain=args.domain,
        workers=args.workers,
    )
    print(f"--- {num_subjects} Subjects imported to Cora ---")


def migrate_programmes(args, cora_client: CoraClient):
    print(f"--- Start migrating programmes for {args.domain} ---")
    num_programmes = programmes_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        domain=args.domain,
        workers=args.workers,
    )
    print(f"--- {num_programmes} Programmes imported to Cora ---")


def migrate_courses(args, cora_client: CoraClient):
    print(f"--- Start migrating courses for {args.domain} ---")
    num_courses = courses_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        domain=args.domain,
        workers=args.workers,
    )
    print(f"--- {num_courses} Courses imported to Cora ---")


def migrate_series(args, cora_client: CoraClient):
    print(f"--- Start migrating series for {args.domain} ---")
    num_series = series_migrate(
        cora_client,
        db_host=args.db_host,
        db_port=args.db_port,
        db_name=args.db_name,
        db_user=args.db_user,
        db_password=args.db_password,
        domain=args.domain,
        workers=args.workers,
    )
    print(f"--- {num_series} Series imported to Cora ---")


if __name__ == "__main__":
    main()
