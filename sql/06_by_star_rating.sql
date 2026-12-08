-- Do hospitals with better overall star ratings readmit fewer patients?
select
    coalesce(cast(star_rating as varchar), 'Not rated')   as star_rating,
    count(*)                                              as hospitals,
    round(median(weighted_err), 4)                        as median_err,
    round(100.0 * avg((weighted_err > 1)::int), 1)        as pct_hospitals_above_1
from hospital_summary
group by 1
order by 1;
