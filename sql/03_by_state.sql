-- States ranked by discharge-weighted excess readmission ratio.
-- Weighting by discharges stops a few tiny hospitals from dominating.
-- States with fewer than 10 hospitals are flagged: their averages are unstable.
select
    state,
    count(distinct facility_id)                                   as hospitals,
    sum(discharges)                                               as discharges,
    round(sum(excess_ratio * discharges) / sum(discharges), 4)    as weighted_err,
    round(100.0 * avg(above_expected::int), 1)                    as pct_rows_above_expected,
    count(distinct facility_id) < 10                              as small_sample,
    rank() over (order by sum(excess_ratio * discharges) / sum(discharges) desc) as rank_worst
from scored
group by state
order by weighted_err desc;
