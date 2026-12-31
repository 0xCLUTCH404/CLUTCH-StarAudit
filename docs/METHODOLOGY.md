# Methodology and limitations

The engine aggregates unique observed stargazer IDs with valid UTC timestamps. The score is a hand-designed, uncalibrated sum of four bounded indicators:

- Daily concentration: up to 40 points, enabled with at least 20 stars spanning two days.
- Peak day relative to median active day: up to 25 points, enabled with at least five active days and 20 stars.
- Share of enriched accounts created within 30 days before starring: up to 25 points, enabled with at least 10 valid profiles.
- Share of enriched accounts with no public repositories at observation time: up to 10 points, enabled with at least 10 known counts.

Unavailable weights are reported independently; the score is not renormalized. With limited evidence it is only a lower bound of observed points. A zero score does not establish authenticity. High activity can result from legitimate launches, conferences or media attention. No public repository does not imply inactivity: private work is not visible. The profile sampling is systematic over API-returned rows, not representative, and account ages rely on current public metadata.

Only aggregates are returned to the browser and exported; raw IDs and logins remain in transient processing memory. No account is classified or exposed. The source of a synthetic demo is clearly marked.

GitHub API references:
- https://docs.github.com/en/rest/activity/starring#list-stargazers
- https://docs.github.com/en/rest/users/users#get-a-user
- https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api

Live access was designed against the documented API but must be verified with an authorized token on a connected machine.
