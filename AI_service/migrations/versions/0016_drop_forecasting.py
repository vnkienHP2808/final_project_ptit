"""Drop the four forecasting tables left after Luồng 3 was removed (19/11): nothing reads or writes them and the
dev database holds no rows. The downgrade restores their 0015 shape exactly (DDL taken from pg_dump of DB ai).

Revision ID: 0016
Revises: 0015
"""

# ruff: noqa: E501  (the DDL is pg_dump output kept verbatim)
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

# children first: forecast_points, restock_suggestions and pricing_suggestions reference forecasts
TABLES = ("forecast_points", "restock_suggestions", "pricing_suggestions", "forecasts")

RESTORE = (
    """CREATE TABLE forecast_points (
    id uuid NOT NULL,
    forecast_id uuid NOT NULL,
    forecast_date date NOT NULL,
    predicted_qty double precision NOT NULL,
    lower_bound double precision NOT NULL,
    upper_bound double precision NOT NULL,
    CONSTRAINT ck_forecast_points_bounds CHECK (((lower_bound >= (0)::double precision) AND (predicted_qty >= lower_bound) AND (upper_bound >= predicted_qty)))
);""",
    """CREATE TABLE forecasts (
    id uuid NOT NULL,
    product_id bigint NOT NULL,
    run_date date NOT NULL,
    data_profile character varying(20) NOT NULL,
    method character varying(30) NOT NULL,
    horizon_days integer NOT NULL,
    forecast_qty double precision NOT NULL,
    lower_bound double precision NOT NULL,
    upper_bound double precision NOT NULL,
    mape double precision,
    created_at timestamp with time zone NOT NULL,
    variant_id bigint NOT NULL,
    job_id uuid,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    CONSTRAINT ck_forecasts_bounds CHECK (((lower_bound >= (0)::double precision) AND (forecast_qty >= lower_bound) AND (upper_bound >= forecast_qty))),
    CONSTRAINT ck_forecasts_horizon CHECK ((horizon_days > 0)),
    CONSTRAINT ck_forecasts_mape CHECK (((mape IS NULL) OR (mape >= (0)::double precision)))
);""",
    """CREATE TABLE pricing_suggestions (
    id uuid NOT NULL,
    product_id bigint NOT NULL,
    run_date date NOT NULL,
    reason_code character varying(50) NOT NULL,
    days_of_inventory double precision,
    suggested_action character varying(100) NOT NULL,
    suggested_price numeric(15,2),
    explanation text,
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    variant_id bigint NOT NULL,
    current_price numeric(15,2),
    applied_by bigint,
    applied_at timestamp with time zone,
    job_id uuid,
    forecast_id uuid,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    feedback_note text,
    CONSTRAINT ck_pricing_prices CHECK ((((current_price IS NULL) OR (current_price >= (0)::numeric)) AND ((suggested_price IS NULL) OR (suggested_price >= (0)::numeric)))),
    CONSTRAINT ck_pricing_status CHECK (((status)::text = ANY ((ARRAY['open'::character varying, 'applied'::character varying, 'dismissed'::character varying, 'seen'::character varying, 'stale'::character varying])::text[])))
);""",
    """CREATE TABLE restock_suggestions (
    id uuid NOT NULL,
    product_id bigint NOT NULL,
    run_date date NOT NULL,
    current_stock double precision NOT NULL,
    reorder_point double precision NOT NULL,
    suggested_qty double precision NOT NULL,
    days_until_stockout double precision,
    priority character varying(20) NOT NULL,
    explanation text,
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    variant_id bigint NOT NULL,
    supplier_id bigint,
    purchase_order_id bigint,
    job_id uuid,
    forecast_id uuid,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    handled_by bigint,
    handled_at timestamp with time zone,
    feedback_note text,
    CONSTRAINT ck_restock_quantities CHECK (((suggested_qty > (0)::double precision) AND (reorder_point >= (0)::double precision))),
    CONSTRAINT ck_restock_status CHECK (((status)::text = ANY ((ARRAY['open'::character varying, 'ordered'::character varying, 'dismissed'::character varying, 'stale'::character varying])::text[])))
);""",
    """ALTER TABLE ONLY forecast_points
    ADD CONSTRAINT forecast_points_pkey PRIMARY KEY (id);""",
    """ALTER TABLE ONLY forecasts
    ADD CONSTRAINT forecasts_pkey PRIMARY KEY (id);""",
    """ALTER TABLE ONLY pricing_suggestions
    ADD CONSTRAINT pricing_suggestions_pkey PRIMARY KEY (id);""",
    """ALTER TABLE ONLY restock_suggestions
    ADD CONSTRAINT restock_suggestions_pkey PRIMARY KEY (id);""",
    """ALTER TABLE ONLY forecast_points
    ADD CONSTRAINT uq_forecast_points_date UNIQUE (forecast_id, forecast_date);""",
    """ALTER TABLE ONLY forecasts
    ADD CONSTRAINT uq_forecasts_job_variant_horizon UNIQUE (job_id, variant_id, horizon_days);""",
    """ALTER TABLE ONLY pricing_suggestions
    ADD CONSTRAINT uq_pricing_job_variant_reason UNIQUE (job_id, variant_id, reason_code);""",
    """ALTER TABLE ONLY restock_suggestions
    ADD CONSTRAINT uq_restock_job_variant UNIQUE (job_id, variant_id);""",
    """CREATE INDEX ix_forecast_points_forecast_id ON forecast_points USING btree (forecast_id);""",
    """CREATE INDEX ix_forecasts_job_id ON forecasts USING btree (job_id);""",
    """CREATE INDEX ix_forecasts_product_id ON forecasts USING btree (product_id);""",
    """CREATE INDEX ix_forecasts_run_date ON forecasts USING btree (run_date);""",
    """CREATE INDEX ix_forecasts_variant_id ON forecasts USING btree (variant_id);""",
    """CREATE INDEX ix_forecasts_variant_run ON forecasts USING btree (variant_id, run_date);""",
    """CREATE INDEX ix_pricing_suggestions_forecast_id ON pricing_suggestions USING btree (forecast_id);""",
    """CREATE INDEX ix_pricing_suggestions_job_id ON pricing_suggestions USING btree (job_id);""",
    """CREATE INDEX ix_pricing_suggestions_product_id ON pricing_suggestions USING btree (product_id);""",
    """CREATE INDEX ix_pricing_suggestions_run_date ON pricing_suggestions USING btree (run_date);""",
    """CREATE INDEX ix_pricing_suggestions_variant_id ON pricing_suggestions USING btree (variant_id);""",
    """CREATE INDEX ix_pricing_variant_run ON pricing_suggestions USING btree (variant_id, run_date);""",
    """CREATE INDEX ix_restock_suggestions_forecast_id ON restock_suggestions USING btree (forecast_id);""",
    """CREATE INDEX ix_restock_suggestions_job_id ON restock_suggestions USING btree (job_id);""",
    """CREATE INDEX ix_restock_suggestions_product_id ON restock_suggestions USING btree (product_id);""",
    """CREATE INDEX ix_restock_suggestions_run_date ON restock_suggestions USING btree (run_date);""",
    """CREATE INDEX ix_restock_suggestions_variant_id ON restock_suggestions USING btree (variant_id);""",
    """CREATE INDEX ix_restock_variant_run ON restock_suggestions USING btree (variant_id, run_date);""",
    """ALTER TABLE ONLY forecast_points
    ADD CONSTRAINT forecast_points_forecast_id_fkey FOREIGN KEY (forecast_id) REFERENCES forecasts(id) ON DELETE CASCADE;""",
    """ALTER TABLE ONLY forecasts
    ADD CONSTRAINT forecasts_job_id_fkey FOREIGN KEY (job_id) REFERENCES ai_jobs(id) ON DELETE RESTRICT;""",
    """ALTER TABLE ONLY pricing_suggestions
    ADD CONSTRAINT pricing_suggestions_forecast_id_fkey FOREIGN KEY (forecast_id) REFERENCES forecasts(id) ON DELETE RESTRICT;""",
    """ALTER TABLE ONLY pricing_suggestions
    ADD CONSTRAINT pricing_suggestions_job_id_fkey FOREIGN KEY (job_id) REFERENCES ai_jobs(id) ON DELETE RESTRICT;""",
    """ALTER TABLE ONLY restock_suggestions
    ADD CONSTRAINT restock_suggestions_forecast_id_fkey FOREIGN KEY (forecast_id) REFERENCES forecasts(id) ON DELETE RESTRICT;""",
    """ALTER TABLE ONLY restock_suggestions
    ADD CONSTRAINT restock_suggestions_job_id_fkey FOREIGN KEY (job_id) REFERENCES ai_jobs(id) ON DELETE RESTRICT;""",
)


def upgrade():
    for table in TABLES:
        op.drop_table(table)


def downgrade():
    for statement in RESTORE:
        op.execute(statement)
