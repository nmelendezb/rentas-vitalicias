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

-- Reserve per policy and scenario, in COP of the valuation date.
CREATE TABLE IF NOT EXISTS reserves (
    scenario        VARCHAR NOT NULL,
    policy_id       INTEGER NOT NULL REFERENCES policies (policy_id),
    annuity_factor  DOUBLE  NOT NULL CHECK (annuity_factor >= 0),
    reserve_cop     DOUBLE  NOT NULL CHECK (reserve_cop >= 0),
    PRIMARY KEY (scenario, policy_id)
);

-- Policies with the bands used by every summary query (single definition of the cuts).
CREATE OR REPLACE VIEW policies_banded AS
SELECT
    p.*,
    CASE
        WHEN age < 60 THEN '<60'
        WHEN age >= 85 THEN '85+'
        ELSE CAST(5 * (age // 5) AS VARCHAR) || '-' || CAST(5 * (age // 5) + 4 AS VARCHAR)
    END                                        AS age_band,
    LEAST(GREATEST(age, 59), 85) // 5          AS age_band_order,
    CASE
        WHEN pension_smmlv = 1 THEN '1 SMMLV'
        WHEN pension_smmlv <= 2 THEN '(1, 2]'
        WHEN pension_smmlv <= 4 THEN '(2, 4]'
        WHEN pension_smmlv <= 10 THEN '(4, 10]'
        ELSE '> 10'
    END                                        AS pension_band,
    CASE
        WHEN pension_smmlv = 1 THEN 1
        WHEN pension_smmlv <= 2 THEN 2
        WHEN pension_smmlv <= 4 THEN 3
        WHEN pension_smmlv <= 10 THEN 4
        ELSE 5
    END                                        AS pension_band_order
FROM policies AS p;
