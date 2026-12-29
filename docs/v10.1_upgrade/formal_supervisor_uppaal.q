// V-Mimic v10.1 Formal Supervisory Verification Queries (Shared-Spec UPPAAL CTL)
A[] not deadlock
A[] (retries <= MAX_RETRIES)
A[] not (Supervisor.EXECUTE and human_in_zone)
(Supervisor.EXECUTE and estop) --> Supervisor.ESTOP
A[] not (Supervisor.RECOVER and human_in_zone)
(Supervisor.RECOVER and estop) --> Supervisor.ESTOP
A[] not (Supervisor.SUCCESS and holding)
A[] (Supervisor.SUCCESS imply at_target)
E<> Supervisor.SUCCESS
E<> Supervisor.SAFE_STOP
E<> Supervisor.ESTOP
E<> Supervisor.SAFE_PAUSE_HUMAN
E<> Supervisor.CLARIFY
E<> Supervisor.RECOVER
