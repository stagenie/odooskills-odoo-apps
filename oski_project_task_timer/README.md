# Task Timer (`oski_project_task_timer`)

Start, pause and stop a timer on a project task; stopping it records a
timesheet line for you.

## How it works

- **Start / Pause / Resume / Stop** buttons in the task form header, and a
  small badge with play, pause and stop buttons on the kanban card.
- One timer per user and per task. Two people can time the same task, each
  with their own timer. Starting a timer on another task pauses the one that
  runs: a user has one running timer at a time.
- Elapsed time is computed on the server from the start, the pauses and the
  stop; the badge only counts the seconds since the page was loaded.
- **Stop** freezes the timer and opens a dialog: the measured time rounded up
  to the step (1, 5 or 15 minutes, *Timesheets > Settings*), the date and a
  description (the task name by default), all editable. *Record Time* creates
  the timesheet line through the normal timesheet creation, as the current
  user, with his employee. *Discard Timer* stops it without a line; closing the
  dialog leaves the timer paused.
- A forgotten timer is stopped automatically (scheduled action every 15
  minutes) once it has run longer than the maximum set in the settings
  (12 hours by default, 0 = never). **No timesheet line is created**; the
  owner gets a to-do activity on the task with the measured time.

## Security

- Users with *Timesheets: User: own timesheets only* use timers. A timer
  belongs to its user: nobody else can pause, resume or stop it (refused on
  the server, `AccessError`). Timers cannot be created or edited directly
  (RPC included): only the task buttons, the stop dialog and the scheduled
  action change them, after checking the owner.
- *Timesheets: User: all timesheets* (approvers) read every timer in
  *Timesheets > Task Timers*, without being able to drive them.

## Limits

- The user needs an active employee, with the same rule as any timesheet
  line: one employee among the active companies, or, if he has several, the
  one of the task's company (of the current company for a task without
  company); otherwise the timer refuses to start.
- A running timer is paused when its owner starts another one, even if it
  belongs to a company that is not active in the company switcher.
- Time is recorded in hours (the company time unit of timesheets); the
  dialog does not split a timer that crossed midnight into two days.
- No timer on archived tasks; open timers (running or paused) of a task
  archived later are stopped by the scheduled action, with an activity and
  no line.
- The auto-stop runs every 15 minutes, so a timer can exceed the maximum by up
  to 15 minutes before it is stopped; the activity shows the real time.
- No timer on private tasks (tasks without project) or on projects without
  timesheets.
