"""paired.py's regression rate and noise floor on a hand-worked case. Run: .venv/bin/python test_paired.py"""
from bounds import cp_upper
from paired import rate, regressions, task_cp_upper


def test_regressions_and_noise_floor():
    base, arm = {"t": [1, 1, 0]}, {"t": [1, 0, 0]}
    assert regressions(base, arm, "t", same=False) == (4, 6)   # 2 passing opus epochs x 3 arm epochs, 2 fail each
    assert regressions(base, base, "t", same=True) == (2, 4)   # each passing epoch vs the other two: one fails
    assert rate(["t"], base, arm, False, 100)[:1] == (4 / 6,)
    assert task_cp_upper(["t"], base, arm) == cp_upper(1, 1) == 1.0  # one task, k = ceil(4/6) = 1
    assert abs(cp_upper(0, 30) - (1 - 0.05 ** (1 / 30))) < 1e-9     # zero failures: 1 - alpha^(1/n)


if __name__ == "__main__":
    test_regressions_and_noise_floor(); print("ok")
