
-- Atomic, server-only upload and workflow commands; the Edge API verifies the caller's Auth token.
create function public.prefile_record_upload(p_actor uuid,p_type text,p_name text,p_path text,p_mime text,p_size bigint,p_hash text)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare u public.users%rowtype; c public.cases%rowtype; old_path text;
begin
 select * into u from public.users where user_id=p_actor;
 if not found or u.role not in ('customer','admin') then raise exception 'Customer access required'; end if;
 insert into public.cases(user_id,category_id) values(p_actor,(select category_id from public.categories where name='Section 7: term loan'))
 on conflict(user_id) do nothing;
 select * into c from public.cases where user_id=p_actor for update;
 if c.stage not in ('upload','denied') then raise exception 'Files cannot be changed while under review'; end if;
 if p_path not like p_actor::text || '/%' then raise exception 'Invalid storage path'; end if;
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

create function public.prefile_action(p_actor uuid,p_owner uuid,p_action text,p_reason text default '',p_files text[] default '{}',
 p_results jsonb default null,p_facts jsonb default '[]',p_problems jsonb default '[]')
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare a public.users%rowtype; c public.cases%rowtype; st jsonb; r public.agent_runs%rowtype; rid uuid;
  next_stage text; next_status text; evt text; stamp double precision:=extract(epoch from now());
  denied jsonb; hashes jsonb; slot text; prev_hash text;
begin
 select * into a from public.users where user_id=p_actor;
 if not found then raise exception 'Account not found'; end if;
 select * into c from public.cases where user_id=p_owner for update;
 if not found then raise exception 'No case found'; end if;
 select data into st from public.case_state where case_id=c.case_id;
 st:=coalesce(st,'{}'::jsonb);
 if p_action='submit' then
   if a.user_id<>c.user_id or a.role not in ('customer','admin') or c.stage not in ('upload','denied') then raise exception 'Case cannot be submitted'; end if;
   if (select count(*) from public.case_files where case_id=c.case_id and doc_type in ('loan','sanction','statement','recall','nesl'))<>5 then raise exception 'Upload all five required documents first'; end if;
   if st ? 'denied' then
    for slot,prev_hash in select key,value from jsonb_each_text(st->'denied'->'was') loop
     if not exists(select 1 from public.case_files where case_id=c.case_id and doc_type=slot and sha256 is distinct from prev_hash) then
       raise exception 'Replace all the requested documents before resubmitting';
     end if;
    end loop;
   end if;
   st:='{}'; next_stage:='check1'; next_status:='needs_human'; evt:='Customer sent the case for checking';
   update public.cases set received_on=now(),report_sent_on=null where case_id=c.case_id;
 elsif p_action in ('check1_approve','check1_reject') then
   if a.role not in ('officer','admin') or c.stage<>'check1' then raise exception 'Check 1 access or stage is invalid'; end if;
   if p_action='check1_approve' then
     -- Only server-verified agent output is accepted. The client cannot supply this through the Edge endpoint.
     if p_results is null or p_results->>'overall' not in ('READY','WARNING','BLOCKER') or jsonb_typeof(p_results->'agents') is distinct from 'array' then raise exception 'Agent output is missing'; end if;
     insert into public.agent_runs(case_id,status,overall_result,reader,results,completed_on) values(c.case_id,'complete',p_results->>'overall',p_results->>'reader',p_results,now()) returning run_id into rid;
     insert into public.facts(case_id,run_id,field,value,source_doc,page,quote,status)
       select c.case_id,rid,x.field,x.value,x.source_doc,x.page,x.quote,x.status
       from jsonb_to_recordset(p_facts) as x(field text,value text,source_doc text,page int,quote text,status text);
     insert into public.problems(case_id,run_id,agent,severity,field,what,evidence,who_fixes)
       select c.case_id,rid,x.agent,x.severity,x.field,x.what,x.evidence,x.who_fixes
       from jsonb_to_recordset(p_problems) as x(agent text,severity text,field text,what text,evidence text,who_fixes text);
     insert into public.reports(case_id,run_id,audience,overall_result,reader,content)
       values(c.case_id,rid,'staff',p_results->>'overall',p_results->>'reader',p_results)
       on conflict(case_id,audience) do update set run_id=excluded.run_id,overall_result=excluded.overall_result,reader=excluded.reader,content=excluded.content,generated_on=now();
     st:=jsonb_build_object('c1',jsonb_build_object('by',a.name,'at',stamp),'run_id',rid);
     next_stage:='check2'; next_status:='needs_human'; evt:='Approved Check 1; cloud rule checks completed';
   else
     if length(trim(p_reason))<5 or coalesce(cardinality(p_files),0)=0 then raise exception 'Provide a reason and select documents to replace'; end if;
     if exists(select 1 from unnest(p_files) as f where f not in ('loan','sanction','statement','recall','nesl','consent','fee','authority')) then raise exception 'Invalid document slot'; end if;
     select jsonb_object_agg(f,coalesce((select sha256 from public.case_files where case_id=c.case_id and doc_type=f),'missing')) into hashes from unnest(p_files) f;
     st:=st||jsonb_build_object('denied',jsonb_build_object('by',a.name,'at',stamp,'reason',left(p_reason,500),'check',1,'reupload',to_jsonb(p_files),'was',hashes));
     next_stage:='denied';next_status:='waiting_for_evidence';evt:='Rejected Check 1: '||left(p_reason,500);
   end if;
 elsif p_action in ('check2_approve','check2_override','check2_deny') then
   if a.role not in ('legal','admin') or c.stage<>'check2' then raise exception 'Check 2 access or stage is invalid'; end if;
   select * into r from public.agent_runs where run_id=(st->>'run_id')::uuid and case_id=c.case_id and status='complete';
   if not found then raise exception 'No completed agent run'; end if;
   if p_action='check2_approve' and r.overall_result='BLOCKER' then raise exception 'A blocker stands; deny or record an override'; end if;
   if p_action<>'check2_approve' and length(trim(p_reason))<5 then raise exception 'Written reason required'; end if;
   if p_action='check2_deny' then
     if coalesce(cardinality(p_files),0)=0 or exists(select 1 from unnest(p_files) f where f not in ('loan','sanction','statement','recall','nesl','consent','fee','authority')) then raise exception 'Select documents to replace'; end if;
     select jsonb_object_agg(f,coalesce((select sha256 from public.case_files where case_id=c.case_id and doc_type=f),'missing')) into hashes from unnest(p_files) f;
     st:=st||jsonb_build_object('denied',jsonb_build_object('by',a.name,'at',stamp,'reason',left(p_reason,500),'check',2,'reupload',to_jsonb(p_files),'was',hashes));
     next_stage:='denied';next_status:='waiting_for_evidence';evt:='Denied Check 2: '||left(p_reason,500);
   else
     st:=st||jsonb_build_object('c2',jsonb_build_object('by',a.name,'at',stamp,'mode',case when p_action='check2_override' then 'overridden' else 'approved' end,'reason',left(p_reason,500)));
     next_stage:='check3';next_status:='needs_human';evt:=case when p_action='check2_override' then 'Overrode at Check 2: '||left(p_reason,500) else 'Approved Check 2' end;
   end if;
   insert into public.reports(case_id,run_id,audience,overall_result,reader,content)
     values(c.case_id,r.run_id,'customer',case when next_stage='denied' then 'STOPPED' else 'OFFICER REVIEW COMPLETE' end,r.reader,jsonb_build_object('state',case when next_stage='denied' then 'stopped' else 'ready' end,'reason',left(p_reason,500),'synthetic',true))
     on conflict(case_id,audience) do update set run_id=excluded.run_id,overall_result=excluded.overall_result,reader=excluded.reader,content=excluded.content,generated_on=now();
   update public.cases set report_sent_on=now() where case_id=c.case_id;
 elsif p_action='handoff' then
   if a.role not in ('signatory','admin') or c.stage<>'check3' or not(st?'c2') then raise exception 'Check 3 access or stage is invalid'; end if;
   select * into r from public.agent_runs where run_id=(st->>'run_id')::uuid and case_id=c.case_id and status='complete';
   if not found or (r.overall_result='BLOCKER' and st->'c2'->>'mode'<>'overridden') then raise exception 'Unresolved blocker'; end if;
   st:=st||jsonb_build_object('handoff',jsonb_build_object('by',a.name,'at',stamp));
   next_stage:='done';next_status:='closed';evt:='Handed to the filing team; PreFile did not file';
 else raise exception 'Unknown action'; end if;
 update public.cases set stage=next_stage,status=next_status,updated_on=now() where case_id=c.case_id;
 insert into public.case_state(case_id,data,updated) values(c.case_id,st,now()) on conflict(case_id) do update set data=excluded.data,updated=now();
 insert into public.activity(case_id,actor_id,who,text) values(c.case_id,p_actor,a.name,evt);
 return jsonb_build_object('ok',true,'stage',next_stage,'status',next_status);
end; $$;
revoke all on function public.prefile_record_upload(uuid,text,text,text,text,bigint,text) from public,anon,authenticated;
revoke all on function public.prefile_action(uuid,uuid,text,text,text[],jsonb,jsonb,jsonb) from public,anon,authenticated;
grant execute on function public.prefile_record_upload(uuid,text,text,text,text,bigint,text) to service_role;
grant execute on function public.prefile_action(uuid,uuid,text,text,text[],jsonb,jsonb,jsonb) to service_role;
