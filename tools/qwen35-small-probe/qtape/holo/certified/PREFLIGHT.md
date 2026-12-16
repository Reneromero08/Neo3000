# Public commissioning incident · 15 December MST

Controller 1b4e75c on CatCAS at 02:18 UTC on 16 December, before
transfer of any private draw or scientific model request. Ten V16
compatibility boots and the first public OP166 boot ended with
checked returns. The controller then raised ValueError for cache
or status. No fault runs or challenge calls took place. The initial
[attempt ticket](../../../../../lab/neo-infinity-166-20261215-pilot.json)
remains in place. Its unsealed packet did not survive the job exit.
The job manager reported exit 1, 3.148 CPU seconds and 87.3 MiB peak.

The source at 1b4e75c compares the 15 requests with a list of 14 masks.
It omitted the last zero. The independent host test already described
all 15. The solution uses five triples matching that original test.
Only the commissioning ticket suffix and the pilot assertion changed.
The next engineering service seals a separate commission receipt.
The guest, precommitted criteria, draw and experiment ID are unchanged.
