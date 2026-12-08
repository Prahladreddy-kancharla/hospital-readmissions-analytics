-- What share of each condition's rows can actually be analysed, and why not.
-- Also checks how well the two files join.
with by_measure as (
    select
        condition,
        count(*)                                                       as rows_in_file,
        count(excess_ratio)                                            as rows_scored,
        count(*) filter (where excess_ratio is null)                   as rows_not_scored,
        count(*) filter (where readmissions_suppressed)                as readmission_count_suppressed,
        string_agg(distinct footnote, ', ')                            as footnotes_seen
    from readmissions
    group by condition
)
select
    condition,
    rows_in_file,
    rows_scored,
    round(100.0 * rows_not_scored / rows_in_file, 1)                   as pct_not_scored,
    readmission_count_suppressed,
    footnotes_seen,
    (select count(distinct facility_id) from readmissions
      where facility_id not in (select facility_id from hospitals))   as hrrp_hospitals_missing_from_info,
    (select count(*) from hospitals where hospital_type ilike 'Critical Access%') as critical_access_hospitals_not_in_hrrp
from by_measure
order by condition;
