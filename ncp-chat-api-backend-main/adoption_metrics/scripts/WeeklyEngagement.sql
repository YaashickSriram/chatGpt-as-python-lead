SELECT
date(DATE_TRUNC('week', cd.created_at)) AS "Week Start",
COUNT(*) AS "Total Queries",
COUNT(DISTINCT msu.name) AS "User Count",
STRING_AGG(DISTINCT msu.name, ', ') AS "User Names",
ROUND(COUNT(*)/COUNT(DISTINCT msu.name)::numeric,1) AS "Average Queries"
FROM project_astro_schema.chat_data as cd
join project_astro_schema.master_p2_users as msu
on cd.created_by = msu.id
where cd.created_at >= '2024-10-07' and
cd.app_id = 1
and msu.team = 'Business Team' and msu.is_active=1
GROUP BY DATE_TRUNC('week', cd.created_at)
ORDER BY date(DATE_TRUNC('week', cd.created_at)) desc