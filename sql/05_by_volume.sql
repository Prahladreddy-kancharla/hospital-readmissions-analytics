-- Does hospital volume relate to readmission performance?
-- Hospitals are split into five equal groups by total discharges.
with q as (
    select *, ntile(5) over (order by discharges) as volume_quintile
    from hospital_summary
)
select
    volume_quintile,
    count(*)                                         as hospitals,
    min(discharges)                                  as min_discharges,
    max(discharges)                                  as max_discharges,
    round(median(weighted_err), 4)                   as median_err,
    round(stddev_samp(weighted_err), 4)              as sd_err,
    round(100.0 * avg((weighted_err > 1.05)::int), 1) as pct_err_above_1_05,
    round(100.0 * avg((weighted_err < 0.95)::int), 1) as pct_err_below_0_95
from q
group by volume_quintile
order by volume_quintile;
