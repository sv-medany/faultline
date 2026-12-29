import argparse
import asyncio
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from faultline.core.settings import Settings
from faultline.models.errors import RequestRefused
from faultline.repositories.tenant_repository import TenantRepository
from faultline.services.tenant_service import TenantService


def read_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="faultline", description="Manage companies")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-company", help="add a company and show its API key")
    create.add_argument("name")
    for command, description in (
        ("replace-key", "give a company a new API key and stop the old one"),
        ("revoke-key", "stop a company's API key without a new one"),
    ):
        commands.add_parser(command, help=description).add_argument("company_id", type=UUID)
    return parser.parse_args()


async def run(arguments: argparse.Namespace) -> None:
    engine = create_async_engine(Settings().owner_database_url)
    service = TenantService(TenantRepository(async_sessionmaker(engine)))
    try:
        match arguments.command:
            case "create-company":
                tenant, key = await service.create(arguments.name)
                print(f"Company ID: {tenant.id}\nAPI key:    {key}")
                print("Save the key now. It cannot be shown again.")
            case "replace-key":
                print(f"API key: {await service.replace_key(arguments.company_id)}")
                print("Save the key now. The old one no longer works.")
            case "revoke-key":
                await service.revoke_key(arguments.company_id)
                print("The company's API key no longer works.")
    finally:
        await engine.dispose()


def main() -> None:
    try:
        asyncio.run(run(read_arguments()))
    except RequestRefused as error:
        raise SystemExit(str(error)) from error
