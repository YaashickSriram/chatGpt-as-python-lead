SELECT count(*) as "ActiveSignUpUsersCount" FROM project_astro_schema.master_p2_users
where is_active=1 and
probot in ('1','2')
and team = 'Business Team'