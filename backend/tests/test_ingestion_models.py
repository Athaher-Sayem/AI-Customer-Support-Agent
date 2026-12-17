import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError
from django.db import connection as dj_connection
from django.test import override_settings

from apps.common.crypto import EncryptedTextField, get_fernet
from apps.ingestion.concepts import (
    ALL_CONCEPTS,
    REQUIRED_CONCEPTS,
    CanonicalColumn,
    CanonicalSchema,
    CanonicalTable,
    ProposedMapping,
    validate_mapping,
    validate_mapping_entries,
)
from apps.ingestion.models import (
    DataSourceConnection,
    IngestionEvent,
    RepoSnapshot,
    SchemaMapping,
    SchemaSnapshot,
)

pytestmark = pytest.mark.django_db


def test_encrypted_field_roundtrips_and_ciphertext_differs_from_plaintext(business):
    connection = DataSourceConnection.objects.create(
        business=business,
        repo_url="https://github.com/acme/shop",
        repo_token="ghp_super_secret_token_123",
        db_password="db-pass-secret-456",
    )
    with dj_connection.cursor() as cursor:
        cursor.execute(
            "SELECT repo_token, db_password FROM ingestion_datasourceconnection WHERE id = %s",
            [connection.id],
        )
        raw_token, raw_password = cursor.fetchone()
    assert raw_token != "ghp_super_secret_token_123"
    assert "ghp_super_secret_token_123" not in raw_token
    assert raw_password != "db-pass-secret-456"
    assert "db-pass-secret-456" not in raw_password
    connection.refresh_from_db()
    assert connection.repo_token == "ghp_super_secret_token_123"
    assert connection.db_password == "db-pass-secret-456"


def test_encrypted_field_repr_masks_value(business):
    connection = DataSourceConnection.objects.create(
        business=business,
        repo_url="https://github.com/acme/shop",
        repo_token="ghp_never_in_repr",
    )
    assert "ghp_never_in_repr" not in repr(connection)
    assert "ghp_never_in_repr" not in str(connection)
    assert isinstance(DataSourceConnection._meta.get_field("repo_token"), EncryptedTextField)


def test_missing_encryption_key_raises_improperly_configured():
    with override_settings(FIELD_ENCRYPTION_KEY=""):
        with pytest.raises(ImproperlyConfigured):
            get_fernet()


def test_connection_scoped_to_business_and_unique_mapping_per_concept(business, other_business):
    first = DataSourceConnection.objects.create(
        business=business, repo_url="https://github.com/acme/one"
    )
    DataSourceConnection.objects.create(
        business=other_business, repo_url="https://github.com/acme/two"
    )
    assert list(DataSourceConnection.objects.for_business(business)) == [first]
    SchemaMapping.objects.create(
        business=business, connection=first, concept="orders", table_name="orders"
    )
    with pytest.raises(IntegrityError):
        SchemaMapping.objects.create(
            business=business, connection=first, concept="orders", table_name="other"
        )


def test_validate_mapping_rejects_table_or_column_not_in_schema():
    schema = CanonicalSchema(
        tables=[
            CanonicalTable(
                name="orders",
                columns=[CanonicalColumn(name="id", type="integer", primary_key=True)],
            )
        ]
    )
    entries = [ProposedMapping(concept="orders", table_name="missing_table", column_name="id")]
    errors = validate_mapping_entries(entries, schema)
    assert any("missing_table" in error for error in errors)
    entries = [ProposedMapping(concept="orders", table_name="orders", column_name="nope")]
    errors = validate_mapping_entries(entries, schema)
    assert any("nope" in error for error in errors)
    entries = [ProposedMapping(concept="not_a_concept", table_name="orders")]
    assert any("unknown concept" in error for error in validate_mapping_entries(entries, schema))


def test_validate_mapping_requires_required_concepts():
    schema = CanonicalSchema()
    errors = validate_mapping([], schema)
    for concept in REQUIRED_CONCEPTS:
        assert any(concept in error for error in errors)
    entries = [ProposedMapping(concept=concept, table_name="x") for concept in ALL_CONCEPTS]
    assert not any(
        "required concept is missing" in error for error in validate_mapping(entries, schema)
    )


def test_validate_mapping_rejects_unknown_status_value_map_keys():
    schema = CanonicalSchema(
        tables=[
            CanonicalTable(name="orders", columns=[CanonicalColumn(name="status", type="text")])
        ]
    )
    entries = [
        ProposedMapping(
            concept="order_status",
            table_name="orders",
            column_name="status",
            config={"value_map": {"not_a_status": ["done"]}},
        )
    ]
    errors = validate_mapping_entries(entries, schema)
    assert any("not_a_status" in error for error in errors)


def test_meta_ingestion_models_are_business_scoped(business, other_business):
    connection = DataSourceConnection.objects.create(
        business=business, repo_url="https://github.com/acme/one"
    )
    RepoSnapshot.objects.create(business=business, connection=connection, commit_sha="abc")
    SchemaSnapshot.objects.create(business=business, connection=connection, source="merged")
    SchemaMapping.objects.create(
        business=business, connection=connection, concept="orders", table_name="orders"
    )
    IngestionEvent.objects.create(
        business=business, connection=connection, step="clone", message="ok"
    )
    for model in (RepoSnapshot, SchemaSnapshot, SchemaMapping, IngestionEvent):
        assert model.objects.for_business(business).count() == 1
        assert model.objects.for_business(other_business).count() == 0
