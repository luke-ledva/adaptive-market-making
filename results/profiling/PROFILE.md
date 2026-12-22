# Simulator profile (dt = 0.000125, Q = 10, GLFT policy, 8,000 steps)

- Full run, 100,000 paths: about 17 s per policy (table build 0.24 s).
- cProfile, 20,000 paths: about 3.5 s total. Random-number generation about 1.5 s (42%); remaining time is per-step
  vectorised arithmetic on arrays of length n_paths.
- Decision: no Numba and no change to draw order. Draw order defines the common-random-number streams, so changing it
  would change every stored result. The measured gain available from draw batching does not justify that change.
- Estimated cost of the primary evaluation: linear in paths × policies × scenarios; roughly 17 s per 100k paths per policy.
