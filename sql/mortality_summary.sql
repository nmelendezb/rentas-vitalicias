-- Key points of each mortality table: range of ages and q_x / survival at reference ages.
SELECT
    table_name,
    sex,
    MIN(age)                                        AS min_age,
    MAX(age)                                        AS omega,
    MAX(qx) FILTER (WHERE age = 65)                 AS q65,
    MAX(qx) FILTER (WHERE age = 85)                 AS q85,
    MAX(lx) FILTER (WHERE age = 85)
        / MAX(lx) FILTER (WHERE age = 65)           AS p_65_to_85
FROM mortality
GROUP BY table_name, sex
ORDER BY table_name, sex;
