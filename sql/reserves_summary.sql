-- Total reserve of a scenario, split between pensions at the minimum wage and the rest.
-- Parameter: $1 = scenario.
SELECT
    CASE WHEN GROUPING(p.at_minimum) = 1 THEN 'Total'
         WHEN p.at_minimum THEN '1 SMMLV'
         ELSE '> 1 SMMLV' END                          AS segment,
    COUNT(*)                                           AS n_policies,
    SUM(p.pension_cop)                                 AS monthly_pension_cop,
    SUM(r.reserve_cop)                                 AS reserve_cop,
    SUM(r.reserve_cop) / SUM(p.pension_cop)            AS reserve_per_peso_of_pension,
    -- The ROLLUP total row is part of the window, so the grand total appears twice: hence * 2.
    ROUND(SUM(r.reserve_cop) / SUM(SUM(r.reserve_cop)) OVER () * 2, 4) AS share_of_reserve
FROM reserves AS r
JOIN policies AS p USING (policy_id)
WHERE r.scenario = $1
GROUP BY ROLLUP (p.at_minimum)
ORDER BY GROUPING(p.at_minimum), p.at_minimum DESC;
