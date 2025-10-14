SELECT msu.name as "User", 
date(cd.created_at) as "Date", 
count(msu.name) as "Queries Run"
FROM project_astro_schema.chat_data as cd
join project_astro_schema.master_p2_users as msu
on cd.created_by = msu.id
where cd.created_at >= '2024-10-07' and
cd.app_id = 1
and msu.team = 'Business Team' and msu.is_active=1
group by msu.name, date(cd.created_at)
order by date(cd.created_at) desc