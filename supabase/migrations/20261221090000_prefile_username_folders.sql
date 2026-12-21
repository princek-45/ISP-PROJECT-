-- Uploads are stored under the customer's username (was the user id), so the folder name in Storage is readable.
create or replace function public.prefile_record_upload(p_actor uuid,p_type text,p_name text,p_path text,p_mime text,p_size bigint,p_hash text)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare u public.users%rowtype; c public.cases%rowtype; old_path text;
begin
 select * into u from public.users where user_id=p_actor;
 if not found or u.role not in ('customer','admin') then raise exception 'Customer access required'; end if;
 insert into public.cases(user_id,category_id) values(p_actor,(select category_id from public.categories where name='Section 7: term loan'))
 on conflict(user_id) do nothing;
 select * into c from public.cases where user_id=p_actor for update;
 if c.stage not in ('upload','denied') then raise exception 'Files cannot be changed while under review'; end if;
 if left(p_path,length(u.username)+1)<>u.username||'/' then raise exception 'Invalid storage path'; end if;
 insert into public.case_state(case_id) values(c.case_id) on conflict(case_id) do nothing;
 select path into old_path from public.case_files where case_id=c.case_id and doc_type=p_type;
 insert into public.case_files(case_id,file_name,doc_type,path,mime_type,byte_size,sha256)
 values(c.case_id,p_name,p_type,p_path,p_mime,p_size,p_hash)
 on conflict(case_id,doc_type) do update set
 file_name=excluded.file_name,path=excluded.path,mime_type=excluded.mime_type,byte_size=excluded.byte_size,sha256=excluded.sha256,uploaded_on=now(),pages=null,doc_date=null;
 update public.cases set updated_on=now() where case_id=c.case_id;
 insert into public.activity(case_id,actor_id,who,text) values(c.case_id,p_actor,u.name,'Customer uploaded '||p_name);
 return jsonb_build_object('case_id',c.case_id,'old_path',old_path);
end; $$;
