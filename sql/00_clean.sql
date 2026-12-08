-- Load and clean the two CMS files.
-- Everything is read as text first: CMS puts "N/A" and "Too Few to Measure"
-- in numeric columns, and Facility IDs have leading zeros that must be kept.

create or replace table raw_hrrp as
select * from read_csv('data/raw/hrrp.csv', header = true, all_varchar = true);

create or replace table raw_hospital_info as
select * from read_csv('data/raw/hospital_info.csv', header = true, all_varchar = true);

-- Condition-level readmission results: one row per hospital x condition.
create or replace table readmissions as
select
    lpad(trim("Facility ID"), 6, '0')                               as facility_id,
    trim("Facility Name")                                           as facility_name,
    upper(trim("State"))                                            as state,
    "Measure Name"                                                  as measure,
    case "Measure Name"
        when 'READM-30-AMI-HRRP'      then 'Heart attack'
        when 'READM-30-CABG-HRRP'     then 'Bypass surgery'
        when 'READM-30-COPD-HRRP'     then 'COPD'
        when 'READM-30-HF-HRRP'       then 'Heart failure'
        when 'READM-30-HIP-KNEE-HRRP' then 'Hip/knee replacement'
        when 'READM-30-PN-HRRP'       then 'Pneumonia'
    end                                                             as condition,
    try_cast("Number of Discharges" as integer)                     as discharges,
    try_cast("Excess Readmission Ratio" as double)                  as excess_ratio,
    try_cast("Predicted Readmission Rate" as double)                as predicted_rate,
    try_cast("Expected Readmission Rate" as double)                 as expected_rate,
    try_cast("Number of Readmissions" as integer)                   as readmissions,
    "Number of Readmissions" = 'Too Few to Measure'                 as readmissions_suppressed,
    nullif(trim("Footnote"), '')                                    as footnote,
    strptime("Start Date", '%m/%d/%Y')::date                        as period_start,
    strptime("End Date", '%m/%d/%Y')::date                          as period_end
from raw_hrrp;

create or replace table hospitals as
select
    lpad(trim("Facility ID"), 6, '0')                               as facility_id,
    trim("Facility Name")                                           as facility_name,
    upper(trim("State"))                                            as state,
    "Hospital Type"                                                 as hospital_type,
    "Hospital Ownership"                                            as ownership,
    -- Group CMS's ownership categories into the three that matter for comparison
    case
        when "Hospital Ownership" ilike 'Voluntary non-profit%' then 'Non-profit'
        when "Hospital Ownership" ilike 'Government%'           then 'Government'
        when "Hospital Ownership" in ('Proprietary', 'Physician') then 'For-profit'
        else 'Other'
    end                                                             as ownership_group,
    try_cast("Hospital overall rating" as integer)                  as star_rating,
    "Emergency Services" = 'Yes'                                    as has_emergency
from raw_hospital_info;

-- Analysis table: scored rows only, joined to hospital attributes.
-- HRRP counts a hospital as having excess readmissions for a condition when
-- its excess readmission ratio (ERR) is above 1.
create or replace table scored as
select
    r.*,
    h.hospital_type,
    h.ownership,
    h.ownership_group,
    h.star_rating,
    r.excess_ratio > 1 as above_expected
from readmissions r
left join hospitals h using (facility_id)
where r.excess_ratio is not null;

-- Hospital-level summary: discharge-weighted ERR across the conditions scored.
create or replace table hospital_summary as
select
    facility_id,
    any_value(facility_name)                                        as facility_name,
    any_value(state)                                                as state,
    any_value(ownership_group)                                      as ownership_group,
    any_value(star_rating)                                          as star_rating,
    count(*)                                                        as conditions_scored,
    sum(above_expected::int)                                        as conditions_above_expected,
    sum(discharges)                                                 as discharges,
    sum(excess_ratio * discharges) / sum(discharges)                as weighted_err
from scored
group by facility_id;
