from qnet import spawn_seeds
from study.common import Seeds


def test_spawned_seeds_are_reproducible_and_wide():
    seeds = spawn_seeds(7, 5)
    assert seeds == spawn_seeds(7, 5)
    assert len(set(seeds)) == 5
    assert max(seeds) > 2**64


def test_experiment_seeds_are_distinct():
    """Зерна всіх прогонів різних експериментів не збігаються."""
    used = [
        Seeds.VERIFICATION,
        Seeds.RECHECK,
        Seeds.PILOT,
        Seeds.ENSEMBLE,
        Seeds.REPLICATION_PILOT,
        Seeds.PROPOSALS,
        Seeds.PERFORMANCE,
        *(Seeds.ANOVA + k for k in range(3)),
        *(Seeds.OPTIMIZATION + 10 * n + m for n in range(4, 10) for m in range(4)),
    ]
    for base in (Seeds.REGRESSION_WIDE, Seeds.REGRESSION_MAIN):
        used += [base + j for j in range(8)] + [base + 50 + j for j in range(8)]
    assert len(used) == len(set(used))
