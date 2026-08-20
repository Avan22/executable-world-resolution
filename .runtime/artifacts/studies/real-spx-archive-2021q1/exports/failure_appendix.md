# Failure Appendix

## Rule Results
- benchmark_equivalence: triggered=False | severity=HARD_KILL | metric=0.0 | threshold=0.25 | message=benchmark stack matches EWR too closely to justify a new primitive
- no_flat_rank_divergence: triggered=True | severity=HARD_KILL | metric=0.0 | threshold=0.75 | message=flat classical-rank dates do not show material EWR movement and thesis-label divergence
- chart_instability: triggered=True | severity=HARD_KILL | metric=0.0 | threshold=0.9 | message=chart perturbations destabilize labels or partition topology
- quote_instability: triggered=True | severity=HARD_KILL | metric=inf | threshold=0.2 | message=one-tick quote perturbations move key pairwise costs too much
- contamination_cap_failure: triggered=True | severity=HARD_KILL | metric=0.0 | threshold=0.05 | message=contamination-constrained portfolios do not improve realized nuisance control enough
- duplication_invariance_failure: triggered=False | severity=HARD_KILL | metric=0.0 | threshold=1e-06 | message=duplicating economically collinear contracts changes materially relevant results
- failure_state_suppression: triggered=False | severity=HARD_KILL | metric=0.0 | threshold=0.0 | message=friendly thesis outputs were emitted where first-class failure states were required
