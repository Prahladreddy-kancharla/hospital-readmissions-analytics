-- Hospital-level performance by ownership group.
select
    coalesce(ownership_group, 'Not in general file')              as ownership_group,
    count(*)                                                      as hospitals,
    round(median(weighted_err), 4)                                as median_hospital_err,
    round(avg(weighted_err), 4)                                   as mean_hospital_err,
    round(100.0 * avg((weighted_err > 1)::int), 1)                as pct_hospitals_above_1,
    round(100.0 * avg((conditions_above_expected = conditions_scored
                       and conditions_scored >= 3)::int), 1)      as pct_above_on_every_condition
from hospital_summary
group by 1
order by median_hospital_err desc;
