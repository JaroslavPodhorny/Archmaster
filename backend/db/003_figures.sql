-- A problem's figure, described as data (backend/core/figures.py draws it).
alter table problems add column if not exists figure jsonb;
