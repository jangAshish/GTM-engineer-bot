# The Google Sheet: one tab per heading below. Row 1 of each tab is exactly these column names, in this order.

## Brief

brief_id,product,product_summary,kinds,size_min,size_max,regions,held_industries,decision_maker_titles,user_titles,signals,gates,needs,exclusions,limits,demo_mode,created_at

## Steps

step_id,brief_id,type,subject,status,claimed_by,claimed_at,input,answer,problems,created_at,done_at

## Candidates

brief_id,domain,name,kind,url,date,snippet,query_ids,hits,rank,status,created_at

## Companies

domain,name,kind,legal_name,website,hq_country,staff_count,staff_text,staff_url,trading,parent,kind_fit,gates,needs,why_now,why_now_url,why_now_date,relationship,quotes_found,quotes_total,redteam,verdict,reason,updated_at

## People

person_id,brief_id,domain,name,title,kind,linkedin_url,location,tz,still_in_role,fact,fact_url,fact_date,note,send_window,email,email_status,sample,status,updated_at

## Export Companies

source_id,name,domain,website,linkedin_url,country,description,reason,reason_url,reason_date,checked_verdict

## Export People

source_id,company_source_id,full_name,first_name,last_name,title,location,linkedin_url,email,email_status,why_this_person,source_url

## Export Signals

company_source_id,person_source_id,type,summary,source_url,date

## Log

at,brief_id,step_id,who,what,detail

## Step Zero (written by Kunj's sync, not by our bots)

brief_id,domain,answer,checked_at

## Lookups (unused today)

lookup_id,brief_id,domain,kind,status,result,credits,asked_at,done_at
