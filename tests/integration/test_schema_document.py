from schema_document import SCHEMA_FILE, describe_schema

from faultline.core.settings import Settings


async def test_the_schema_document_matches_the_database():
    schema = await describe_schema(Settings().owner_database_url)

    assert SCHEMA_FILE.read_text(encoding="utf-8") == schema, (
        "Run: uv run python scripts/schema_document.py"
    )
