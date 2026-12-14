-- Run as database owner in Supabase SQL editor. Backend uses a private DB role.
create extension if not exists vector with schema extensions;
set search_path = public, extensions;

create table if not exists textbooks (
  id text primary key, title text not null, source_url text not null,
  sha256 text not null, edition text not null, language text not null,
  approved boolean not null default false, complete boolean not null default false,
  embedding_model text not null default 'intfloat/multilingual-e5-small'
);
create table if not exists chunks (
  id text primary key, book_id text not null references textbooks(id) on delete cascade,
  chapter text not null, pdf_page integer not null check(pdf_page > 0),
  printed_page text, content text not null, reviewed boolean not null default false,
  embedding extensions.vector(384) not null,
  keywords tsvector generated always as (to_tsvector('simple', content)) stored
);
create index if not exists chunks_keywords on chunks using gin(keywords);
create index if not exists chunks_embedding on chunks using hnsw(embedding extensions.vector_cosine_ops);
create index if not exists chunks_book on chunks(book_id,chapter);
alter table textbooks enable row level security;
alter table chunks enable row level security;
revoke all on textbooks, chunks from anon, authenticated;

-- Separate read-only API access from the write-capable offline ingestion identity.
do $$ begin
  if not exists(select 1 from pg_roles where rolname='darsai_reader') then
    create role darsai_reader nologin nobypassrls;
  end if;
  if not exists(select 1 from pg_roles where rolname='darsai_ingest') then
    create role darsai_ingest nologin nobypassrls;
  end if;
end $$;
grant usage on schema public, extensions to darsai_reader, darsai_ingest;
grant select on textbooks, chunks to darsai_reader;
grant select, insert, update, delete on textbooks, chunks to darsai_ingest;
drop policy if exists darsai_textbook_read on textbooks;
create policy darsai_textbook_read on textbooks for select to darsai_reader using (approved and complete);
drop policy if exists darsai_chunk_read on chunks;
create policy darsai_chunk_read on chunks for select to darsai_reader using (
  reviewed and exists(select 1 from textbooks b where b.id=book_id and b.approved and b.complete)
);
drop policy if exists darsai_textbook_ingest on textbooks;
create policy darsai_textbook_ingest on textbooks for all to darsai_ingest using (true) with check (true);
drop policy if exists darsai_chunk_ingest on chunks;
create policy darsai_chunk_ingest on chunks for all to darsai_ingest using (true) with check (true);

create or replace function hybrid_search(q text, v extensions.vector(384), book text,
  selected_chapter text default null, result_count integer default 6)
returns table(id text,book_id text,title text,chapter text,pdf_page integer,
  printed_page text,content text,source_url text,score double precision)
language sql stable security invoker set search_path=public,extensions as $$
with eligible as (
 select c.* from chunks c join textbooks b on b.id=c.book_id
 where b.approved and b.complete and c.reviewed and c.book_id=book
 and (selected_chapter is null or c.chapter=selected_chapter)
), semantic as (
 select id, row_number() over(order by embedding <=> v) r from eligible
 where 1-(embedding <=> v) >= 0.72 order by embedding <=> v limit 30
), keyword as (
 select id,row_number() over(order by ts_rank_cd(keywords,websearch_to_tsquery('simple',q)) desc) r
 from eligible where keywords @@ websearch_to_tsquery('simple',q)
 order by ts_rank_cd(keywords,websearch_to_tsquery('simple',q)) desc limit 30
), fused as (
 select coalesce(s.id,k.id) id, coalesce(1.0/(60+s.r),0)+coalesce(1.0/(60+k.r),0) score
 from semantic s full outer join keyword k using(id)
)
select c.id,c.book_id,b.title,c.chapter,c.pdf_page,c.printed_page,c.content,b.source_url,f.score::double precision
from fused f join chunks c on c.id=f.id join textbooks b on b.id=c.book_id
order by f.score desc,c.id limit least(greatest(result_count,1),12);
$$;
revoke all on function hybrid_search(text,extensions.vector,text,text,integer) from public,anon,authenticated;
grant execute on function hybrid_search(text,extensions.vector,text,text,integer) to darsai_reader;
-- A database administrator must create separate LOGIN identities with private
-- passwords, then GRANT darsai_reader TO the_api_login and
-- GRANT darsai_ingest TO the_ingestion_login. Never grant these roles to
-- anon/authenticated. Do not give the API identity the ingestion role.
