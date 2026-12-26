"""Les chiffres publies par les anciens rapports doivent etre retrouves sans importer leur code."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import benchmarks as B


@pytest.fixture(scope="module")
def T(): return B.supertrend(B.nq_complet())


def test_nombre(T): assert len(T[T.jour <= "2026-12-23"]) == 9705


@pytest.mark.parametrize("a,z,net_a,net_c", [("2011-01-01", "2018-12-31", 42891, 55881), ("2019-01-01", "2022-12-31", 36335, 46129), ("2023-01-01", "2026-09-25", 15135, 19447)])
def test_gains(T, a, z, net_a, net_c):
    x = T[(T.jour >= a) & (T.jour <= z)]; assert abs(x.gain.sum() - net_a) < 2 and abs(x.gain[x.c_inverse].sum() - net_c) < 2
