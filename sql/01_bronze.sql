-- Bronze: land each raw file exactly as received, every column as text,
-- plus where it came from and when it was loaded. Nothing is fixed here.
create schema if not exists bronze;

create or replace table bronze.customers as
select *, 'customers.csv' as _source_file, now() as _loaded_at
from read_csv('data/raw/customers.csv', all_varchar = true);

create or replace table bronze.usage as
select *, 'usage.csv' as _source_file, now() as _loaded_at
from read_csv('data/raw/usage.csv', all_varchar = true);

create or replace table bronze.assignments as
select *, 'assignments.csv' as _source_file, now() as _loaded_at
from read_csv('data/raw/assignments.csv', all_varchar = true);

create or replace table bronze.cancellations as
select *, 'cancellations.csv' as _source_file, now() as _loaded_at
from read_csv('data/raw/cancellations.csv', all_varchar = true);
