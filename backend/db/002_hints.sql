-- A hint that points the way without giving the answer, shown before the solution.
-- The explanation of each choice option is kept in problems.options ([{text, why}, ...]).
alter table solutions add column if not exists hint text;
