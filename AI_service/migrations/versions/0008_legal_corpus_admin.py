"""Legal corpus admin: review states, draft versions, active version pointer and the reviewer audit log.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

DOCUMENT_STATUSES = "'pending', 'in_review', 'active', 'superseded', 'expired', 'failed', 'rejected', 'withdrawn'"
AUDIT_ACTIONS = (
    "'upload', 'upload_version', 'update_metadata', 'update_relations', 'publish', 'reject',"
    " 'restore_version', 'withdraw', 'reinstate', 'delete_draft'"
)
VERSION_COLUMNS = ("published_by", "published_at", "uploaded_by", "file_hash", "ingest_report", "pending_relations",
                   "review_status")


def upgrade():
    op.create_check_constraint("ck_legal_documents_status", "legal_documents", f"status IN ({DOCUMENT_STATUSES})")
    op.create_check_constraint(
        "ck_legal_chunks_status", "legal_chunks", "status IN ('staged', 'active', 'superseded', 'archived')"
    )

    op.add_column(
        "legal_document_versions",
        sa.Column("review_status", sa.String(20), nullable=False, server_default="published"),
    )
    op.add_column(
        "legal_document_versions",
        sa.Column("pending_relations", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column(
        "legal_document_versions",
        sa.Column("ingest_report", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column("legal_document_versions", sa.Column("file_hash", sa.String(64), nullable=True))
    op.add_column("legal_document_versions", sa.Column("uploaded_by", sa.BigInteger(), nullable=True))
    op.add_column("legal_document_versions", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("legal_document_versions", sa.Column("published_by", sa.BigInteger(), nullable=True))
    op.create_index(
        "uq_legal_versions_file_hash",
        "legal_document_versions",
        ["file_hash"],
        unique=True,
        postgresql_where=sa.text("file_hash IS NOT NULL AND review_status NOT IN ('rejected', 'failed')"),
    )
    op.create_check_constraint(
        "ck_legal_versions_review_status",
        "legal_document_versions",
        "review_status IN ('ingesting', 'in_review', 'published', 'rejected', 'failed')",
    )
    op.create_index(
        "uq_legal_versions_one_pending",
        "legal_document_versions",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("review_status IN ('ingesting', 'in_review')"),
    )

    op.add_column("legal_documents", sa.Column("active_version_id", UUID(as_uuid=False), nullable=True))
    op.create_index(op.f("ix_legal_documents_active_version_id"), "legal_documents", ["active_version_id"])
    op.create_foreign_key(
        "fk_legal_documents_active_version",
        "legal_documents",
        "legal_document_versions",
        ["active_version_id", "id"],
        ["id", "document_id"],
    )
    # The active version is the one that owns the document's active chunks (highest version_no if several do).
    op.execute(
        """
        UPDATE legal_documents AS d SET active_version_id = s.version_id
        FROM (
            SELECT DISTINCT ON (c.document_id) c.document_id, c.document_version_id AS version_id
            FROM legal_chunks AS c
            JOIN legal_document_versions AS v ON v.id = c.document_version_id
            WHERE c.status = 'active' AND c.document_version_id IS NOT NULL
            ORDER BY c.document_id, v.version_no DESC
        ) AS s
        WHERE d.id = s.document_id
        """
    )

    op.create_table(
        "legal_admin_audit",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_roles", ARRAY(sa.Text()), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("document_id", UUID(as_uuid=False), nullable=False),
        sa.Column("version_id", UUID(as_uuid=False), nullable=True),
        sa.Column("before", JSONB(), nullable=True),
        sa.Column("after", JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"action IN ({AUDIT_ACTIONS})", name="ck_legal_admin_audit_action"),
    )
    op.create_index("ix_legal_admin_audit_document_created", "legal_admin_audit", ["document_id", "created_at"])
    op.create_index("ix_legal_admin_audit_actor_created", "legal_admin_audit", ["actor_id", "created_at"])
    op.create_index("ix_legal_admin_audit_created", "legal_admin_audit", ["created_at"])


def downgrade():
    op.drop_index("ix_legal_admin_audit_created", table_name="legal_admin_audit")
    op.drop_index("ix_legal_admin_audit_actor_created", table_name="legal_admin_audit")
    op.drop_index("ix_legal_admin_audit_document_created", table_name="legal_admin_audit")
    op.drop_table("legal_admin_audit")
    op.drop_constraint("fk_legal_documents_active_version", "legal_documents", type_="foreignkey")
    op.drop_index(op.f("ix_legal_documents_active_version_id"), table_name="legal_documents")
    op.drop_column("legal_documents", "active_version_id")
    op.drop_index("uq_legal_versions_one_pending", table_name="legal_document_versions")
    op.drop_constraint("ck_legal_versions_review_status", "legal_document_versions", type_="check")
    op.drop_index("uq_legal_versions_file_hash", table_name="legal_document_versions")
    for column in VERSION_COLUMNS:
        op.drop_column("legal_document_versions", column)
    op.drop_constraint("ck_legal_chunks_status", "legal_chunks", type_="check")
    op.drop_constraint("ck_legal_documents_status", "legal_documents", type_="check")
