SELECT msu.name as "User", 
CASE 
	WHEN cd.is_liked = 1 THEN 'Liked'
	WHEN cd.is_liked = -1 THEN 'Disliked'
END as "Liked/Disliked", 
NULLIF(cd.chat_comment, 'false') as "Comment On Query", 
date(cd.created_at) as "Query Date"
FROM project_astro_schema.chat_data as cd
join project_astro_schema.master_p2_users as msu
on cd.created_by = msu.id
where cd.created_at >= '2024-10-07' and
cd.app_id = 1 and (cd.is_liked in (1,-1) or cd.chat_comment is not null)
and msu.team = 'Business Team' and msu.is_active=1
order by cd.created_at desc