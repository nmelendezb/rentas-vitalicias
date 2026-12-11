-- Portfolio profile by sex of the annuitant.
SELECT
    sex,
    COUNT(*)                                   AS n_policies,
    ROUND(AVG(age), 1)                         AS mean_age,
    ROUND(AVG(has_spouse::INTEGER), 3)         AS share_with_spouse,
    ROUND(AVG(at_minimum::INTEGER), 3)         AS share_at_minimum,
    ROUND(AVG(pension_smmlv), 3)               AS mean_pension_smmlv,
    SUM(pension_cop)                           AS monthly_pension_cop,
    ANY_VALUE(data_label)                      AS data_label
FROM policies
GROUP BY sex
ORDER BY sex;
