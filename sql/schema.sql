-- Schema of the analytical database (data/processed/rentas.duckdb).
-- Recreated from scratch by rentas.db.init_db().

CREATE TABLE IF NOT EXISTS mortality (
    table_name VARCHAR NOT NULL,               -- e.g. 'RV08'
    sex        VARCHAR NOT NULL CHECK (sex IN ('M', 'F')),
    age        INTEGER NOT NULL CHECK (age >= 0),
    qx         DOUBLE  NOT NULL CHECK (qx BETWEEN 0 AND 1),
    lx         DOUBLE  NOT NULL CHECK (lx BETWEEN 0 AND 1),  -- radix 1 at the first age
    PRIMARY KEY (table_name, sex, age)
);

-- Annuities in payment. data_label = 'ILUSTRATIVO' marks the synthetic portfolio.
CREATE TABLE IF NOT EXISTS policies (
    policy_id      INTEGER PRIMARY KEY,
    sex            VARCHAR NOT NULL CHECK (sex IN ('M', 'F')),
    age            INTEGER NOT NULL CHECK (age BETWEEN 15 AND 110),
    has_spouse     BOOLEAN NOT NULL,
    spouse_sex     VARCHAR CHECK (spouse_sex IN ('M', 'F')),
    spouse_age     INTEGER CHECK (spouse_age BETWEEN 15 AND 110),
    pension_smmlv  DOUBLE  NOT NULL CHECK (pension_smmlv >= 1),   -- no pension below 1 SMMLV
    pension_cop    DOUBLE  NOT NULL CHECK (pension_cop > 0),
    at_minimum     BOOLEAN NOT NULL,
    data_label     VARCHAR NOT NULL CHECK (data_label IN ('ILUSTRATIVO', 'REAL')),
    CHECK (has_spouse = (spouse_age IS NOT NULL)),
    CHECK (at_minimum = (pension_smmlv = 1))
);
