// V-Mimic v10.0 Formal Supervisory Verification Queries (UPPAAL CTL)
A[] not deadlock
A[] (retries <= MAX_RETRIES)
A[] not (Supervisor.EXECUTE and human_in_zone)
A[] not (Supervisor.EXECUTE and estop)
A[] not (Supervisor.SUCCESS and holding)
E<> Supervisor.SUCCESS
E<> Supervisor.SAFE_STOP
E<> Supervisor.ESTOP
