# Runtime and Candidate Cost Summary

No timing smoke was run. Candidate cost is computed from existing v3 logs and candidate metrics. The selection cost is linear in the number of generated candidates times the number of gate attacks.

- `full_medtrace`: median candidates/image `65`, average generated `65`, average default-gate pass `39.9`, time/image mean `32.75` seconds from `wall_time_s` when available.
- `full_medtrace_jpeg50_gate`: median candidates/image `65`, average generated `65`, average default-gate pass `39.9`, time/image mean `32.75` seconds from `wall_time_s` when available.

This supports an offline provenance-adaptation use case. It does not support a real-time claim.
