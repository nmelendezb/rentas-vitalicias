-- Reserve of every scenario against the base, split by indexation segment.
-- Segments: pensions at 1 SMMLV today, and pensions above it (which only grow in a
-- scenario when the minimum-wage floor reaches them).
WITH seg AS (
    SELECT
        r.scenario,
        CASE WHEN p.at_minimum THEN '1 SMMLV' ELSE '> 1 SMMLV' END AS segment,
        SUM(r.reserve_cop) AS reserve_cop
    FROM reserves AS r
    JOIN policies AS p USING (policy_id)
    GROUP BY ALL
),
base AS (
    SELECT segment, reserve_cop AS base_cop FROM seg WHERE scenario = 'base'
)
SELECT
    s.scenario,
    s.segment,
    s.reserve_cop,
    s.reserve_cop - b.base_cop                        AS increase_cop,
    ROUND((s.reserve_cop / b.base_cop - 1) * 100, 3)  AS increase_pct
FROM seg AS s
JOIN base AS b USING (segment)
WHERE s.scenario <> 'base'
ORDER BY s.scenario, s.segment;
