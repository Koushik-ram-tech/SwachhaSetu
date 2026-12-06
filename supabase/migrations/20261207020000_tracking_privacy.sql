-- Live vehicle location privacy (D44). When sharing stops, for any reason (driver
-- stops, ends duty, signs out, is taken off duty, the vehicle breaks down or is
-- reassigned), the last position is erased. Only the latest position is ever kept.

create or replace function public.vehicle_locations_forget()
returns trigger
language plpgsql
as $$
begin
  if not new.sharing then
    new.latitude := null;
    new.longitude := null;
    new.accuracy_m := null;
    new.recorded_at := null;
    new.low_accuracy := false;
    new.geom := null;
  end if;
  return new;
end;
$$;

drop trigger if exists vehicle_locations_forget on public.vehicle_locations;
create trigger vehicle_locations_forget
  before insert or update on public.vehicle_locations
  for each row execute function public.vehicle_locations_forget();

-- Faster lookups for the supervisor's day board.
create index if not exists duty_runs_day_idx on public.duty_runs (service_date, assignee_id);
create index if not exists musters_day_idx on public.musters (service_date, user_id);

-- Routine duties name where the crew musters.
alter table public.routine_duties add column if not exists mustering_point_id uuid references public.mustering_points (id);
