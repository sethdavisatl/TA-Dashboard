# Daily TA dashboard refresh (unattended)

Repo: sethdavisatl/TA-Dashboard, branch main. A push to main deploys wgutaops.com through the
Cloudflare Worker "ta-dashboard" (GitHub check "Workers Builds: ta-dashboard").
Only the single `const DATA = {...};` line in index.html changes. Nothing else in the repo.
Everything this needs is in the repo's refresh/ folder (this file, QUERIES.md, merge.py),
which .assetsignore keeps off the site. Nothing is needed from any other folder.

1. Attach the repo with claude-code-remote `add_repo` (push access). No pasted token.
2. `GIT_LFS_SKIP_SMUDGE=1 git clone --depth 30 https://github.com/sethdavisatl/TA-Dashboard.git`
   and `cd TA-Dashboard`. Below, paths are relative to the clone.
3. Find the last refresh with `git log -1 --grep='^Refresh #' --format=%s`
   ("Refresh #N (Mon D)"; other commits, such as changes to refresh/, don't count).
   Today's refresh is N+1. If that commit's date label is already today, stop and report.
4. Run every Gem `query_metrics` pull in refresh/QUERIES.md and write the files into a fresh
   PULLS dir outside the clone, such as /tmp/pulls. Never commit raw Gem pulls.
   new7 uses now minus 7 days as epoch seconds.
5. `python3 -I refresh/merge.py /tmp/pulls index.html N+1 "Mon D" YYYY-MM-DD`
   It asserts the cross checks (open reqs agree across status, evergreen, profile and cost
   center pulls; closing soon totals; sources and dispositions sum to stage entries) and
   prints a summary. If it fails, push nothing and report the error.
6. `git diff --stat` must show index.html, 1 line changed. Commit "Refresh #N+1 (Mon D)",
   push to main. If `git status` shows any other change, push nothing and report it.
7. Confirm origin/main equals the new commit and the "Workers Builds: ta-dashboard" check run
   on it completes with success. Report the summary numbers and anything that failed.

Never touch the Workday-sourced fields (hired_cohort_90d, workday_time_to_offer,
workday_time_to_hire, header TTH/TTO tiles, closed_openings_90d, ttf_*, tto_*, leader).
No em dashes in anything written to the site.
