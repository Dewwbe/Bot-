-- PostgreSQL
CREATE TABLE IF NOT EXISTS invoices (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_number  VARCHAR(50)   NOT NULL,
    vendor_name     VARCHAR(200)  NOT NULL,
    invoice_date    DATE          NOT NULL,
    currency        CHAR(3)       NOT NULL,
    total           NUMERIC(14,2) NOT NULL,
    converted_total NUMERIC(14,2) NOT NULL,
    fx_rate         NUMERIC(18,8) NOT NULL,
    fx_rate_date    DATE          NOT NULL,
    status          VARCHAR(20)   NOT NULL,
    source_file     VARCHAR(500)  NOT NULL,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    UNIQUE (vendor_name, invoice_number)
);

CREATE TABLE IF NOT EXISTS invoice_lines (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id  BIGINT        NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    description VARCHAR(500)  NOT NULL,
    quantity    INTEGER       NOT NULL,
    unit_price  NUMERIC(14,2) NOT NULL,
    amount      NUMERIC(14,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS run_log (
    id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id    VARCHAR(50)  NOT NULL,
    file_name VARCHAR(500),
    step      VARCHAR(50)  NOT NULL,
    outcome   VARCHAR(20)  NOT NULL,
    message   TEXT,
    logged_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
