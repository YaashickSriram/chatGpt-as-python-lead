SELECT msu.id, msu.name, cd.response_time, cd.chat_thread_id, cd.updated_at, cd.created_at, cd.is_active, cd.created_by 
FROM project_astro_schema.chat_data as cd
join project_astro_schema.master_p2_users as msu
on cd.created_by = msu.id
where cd.created_at >= '2024-10-07' and
cd.app_id = 1
and msu.team = 'Business Team' and msu.is_active=1