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
