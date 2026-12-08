-- Readmission performance by condition.
select
    condition,
    count(*)                                                     as hospitals,
    round(median(excess_ratio), 4)                               as median_err,
    round(quantile_cont(excess_ratio, 0.10), 4)                  as p10_err,
    round(quantile_cont(excess_ratio, 0.90), 4)                  as p90_err,
    round(100.0 * avg(above_expected::int), 1)                   as pct_above_expected,
    round(sum(predicted_rate * discharges) / sum(discharges), 2) as avg_predicted_rate_pct,
    round(sum(expected_rate * discharges) / sum(discharges), 2)  as avg_expected_rate_pct,
    sum(discharges)                                              as discharges
from scored
group by condition
order by avg_predicted_rate_pct desc;
