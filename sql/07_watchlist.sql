-- Hospitals with excess readmissions on every condition they were scored on
-- (at least 4 conditions), ranked by discharge-weighted ERR.
-- These are the hospitals most exposed to the full HRRP payment reduction.
select
    facility_id,
    facility_name,
    state,
    ownership_group,
    star_rating,
    conditions_scored,
    discharges,
    round(weighted_err, 4) as weighted_err
from hospital_summary
where conditions_scored >= 4
  and conditions_above_expected = conditions_scored
order by weighted_err desc;
