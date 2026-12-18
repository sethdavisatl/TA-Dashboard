# Gem pulls for the TA dashboard refresh

Every pull is one Gem MCP `query_metrics` call. Write each result into a plain text file in a
PULLS dir with the exact name and format below. Lines starting with `#` are comments.
The PULLS dir lives outside the repo (for example /tmp/pulls) and is never committed: the repo
is public. A filter is `{"dimension_id": ..., "names": [...]}` (or `ids`, `min_value`), never
`values`. Grouping by dim__current_pipeline_stage__stage_type_and_name returns display names
(Hired, Recruiter Screen PDX, Round 1 PDX, Offer, ...); map them to the codes below.
merge.py fails loudly on a missing file or a bad line, so its error says which file to fix.

Stage codes used in the files (find the matching stage ids with `get_metrics_catalog`;
pa__candidates / pa__time_in_stage take stage ids such as `ACCEPT:Hired`, `CUSTOM:Submitted`):

| code | stage |
|------|-------|
| H | Hired |
| HMR | Hiring Manager Review |
| IV | Interview |
| RS | Recruiter Screen |
| RSP | Recruiter Screen PDX |
| R1 / R2 / R3 | Round 1 / 2 / 3 PDX |
| SUB | Submitted |
| OFF | Offer |

Recruiter names are written exactly as Gem returns them. Keep Gem's own rows like `(total)`,
`(none)` and `(no primary recruiter)`.

## Pipeline analytics (pa__candidates), stage entries
- `org7.txt`, `org30.txt`, `org90.txt`: date_range last_7_days / last_30_days / last_90_days,
  no group-by, all 10 stages. One line per stage: `CODE n` (e.g. `H 177`).
- `hire7.txt`: last_7_days, group by_job_primary_recruiter, stage Hired only.
  Lines `H|Recruiter|n`, plus `H|(total)|n`.
- `rec30.txt`: last_30_days, by_job_primary_recruiter, stages H, HMR, RS, RSP, SUB, OFF.
  Lines `CODE|Recruiter|n` including `(total)` rows.
- `rec90.txt`: last_90_days, by_job_primary_recruiter, stages H, HMR, RS, RSP, SUB.
  One line per stage: `CODE|Name:n,Name:n,...|total`.
- `rnd30.txt`, `rnd90.txt`: same as rec90 format, stages IV, R1, R2, R3.
- `src7.txt`, `src30.txt`, `src90.txt`: group by_application_source, stages H, RS, RSP.
  One line per stage: `CODE|Source:n,...|total`.
- `rej.txt`: group by_rejection_reason_type, stages RS, RSP, for 7, 30 and 90 days.
  Lines `WINDOW|CODE|reason:n,...` (e.g. `7|RS|none:164,dropped_out:2,rejected:30`).

## Time in stage (pa__time_in_stage), cohort_entry_stage CUSTOM:Submitted
- `tis30.txt`, `tis90.txt`: by_job_primary_recruiter, stage SUB. One line `Name:days,...`
  including `(total):days`.
- `otis.txt`: no group-by, all 10 stages, for 7, 30 and 90 days. Lines
  `WINDOW|H:None,HMR:0,IV:0.1,...` (`None` where Gem returns no value).

## Jobs (m__PipelineMetricsJob__count)
- `status.txt`: group dim__PipelineMetricsJob__status. One line like
  `Closed 4341, Filled 16093, Open 389, null 1`.
- `evergreen.txt`: group dim__PipelineMetricsJob__primary_recruiter_id +
  dim__PipelineMetricsJob__evergreen_status, filter status names [Open].
  Lines `Recruiter|Yes or No|n`.
- `profile.txt`: group primary_recruiter_id + dim__PipelineMetricsJob__profile, filter Open,
  limit 1000. Lines `Recruiter|Profile|n`.
- `cc.txt`: group department_id + hiring_manager_id + primary_recruiter_id + profile, filter Open,
  limit 1000. Lines `CostCenter|HiringManager|Recruiter|Profile|n`, in Gem's order.
- `close_r2.txt`, `close_r3.txt`, `close_off.txt`: group dim__PipelineMetricsJob__id +
  primary_recruiter_id + department_id + hiring_manager_id + profile, filters status Open and
  dim__PipelineMetricsJob__job_num_candidates_in_stage__CUSTOM:round 2 pdx (r2),
  __CUSTOM:round 3 pdx (r3), __OFFER:offer (off), each min_value 1.
  Lines `Job Title [JR-xxxxxx]|Recruiter|CostCenter|HiringManager|Profile`.
- `new7.txt`: m__GenericATSJobOpening__count group dim__PipelineMetricsJob__primary_recruiter_id,
  filter dim__GenericATSJobOpening__opened_ts min_value = (now minus 7 days, epoch seconds).
  A comment line with the epoch used, then one line `Name:n,...`.

## In-play candidates (m__GenericATSCandidate__count), filter dim__job__status Open
- `ip_org.txt`: group dim__current_pipeline_stage__stage_type_and_name +
  dim__application__status. Add the Active and Hired rows per stage. One line `CODE:n,...`.
- `ip_rec.txt`: group dim__job__primary_recruiter_id + stage, filter
  dim__application__status names [Active, Hired], limit 500. Lines `Recruiter|CODE:n,...`.
- `ip_act.txt`: group dim__job__primary_recruiter_id, filter application status [Active].
  One line `Name:n,...`.

## meta.txt
One line `freshness <Gem data freshness timestamp>` from any query result.
