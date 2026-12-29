import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import baixar  # noqa: E402
import prever  # noqa: E402
from analisar import decompor  # noqa: E402


def base_falsa(n=40):
    meses = pd.period_range("2018-01", periods=n, freq="M")
    linhas = [dict(mes=m, uf=uf, cliente="PF", produto=p, carteira=1e9, inad_rs=1e7 * (1 + i / 10 + k), atraso_rs=5e6)
              for i, m in enumerate(meses) for k, (uf, p) in enumerate([("SP", "Rural"), ("RJ", "Rural"), ("SP", "Veículos")])]
    return pd.DataFrame(linhas)


def test_decomposicao_soma_a_variacao_total():
    a = pd.DataFrame({"p": ["x", "y"], "carteira": [80.0, 20.0], "inad": [1.6, 2.0]})
    b = pd.DataFrame({"p": ["x", "y", "novo"], "carteira": [60.0, 40.0, 10.0], "inad": [1.8, 6.0, 1.0]})
    d = decompor(a, b, ["p"])
    assert (d.efeito_taxa + d.efeito_mix).sum() == pytest.approx(100 * (8.8 / 110 - 3.6 / 100))


def test_decomposicao_sem_mudanca_de_mix_e_toda_taxa():
    a = pd.DataFrame({"p": ["x", "y"], "carteira": [50.0, 50.0], "inad": [1.0, 2.0]})
    d = decompor(a, a.assign(inad=[2.0, 2.0]), ["p"])
    assert d.efeito_mix.sum() == pytest.approx(0) and d.efeito_taxa.sum() == pytest.approx(1.0)


def test_alvo_olha_exatamente_h_meses_a_frente():
    d = prever.montar(base_falsa())
    linha = d[(d.uf == "SP") & (d.produto == "Rural") & (d.mes == "2020-01")].iloc[0]
    futuro = d[(d.uf == "SP") & (d.produto == "Rural") & (d.mes == pd.Period("2020-01") + prever.H)].iloc[0]
    assert linha.alvo == pytest.approx(futuro.taxa - linha.taxa)


def test_mes_faltando_nao_desloca_o_alvo():
    falsa = base_falsa()
    falsa = falsa[~((falsa.mes == "2020-04") & (falsa.uf == "SP"))]
    d = prever.montar(falsa)
    assert np.isnan(d[(d.uf == "SP") & (d.produto == "Rural") & (d.mes == "2020-01")].alvo.iloc[0])


def test_variaveis_nao_incluem_o_futuro():
    x = prever.variaveis(prever.montar(base_falsa()))
    assert not {"futuro", "alvo"} & set(x)


def test_mudar_o_futuro_nao_muda_as_variaveis_do_passado():
    a = base_falsa()
    b = a.copy()
    b.loc[b.mes > "2020-06", ["inad_rs", "atraso_rs"]] *= 7
    da, db = prever.montar(a), prever.montar(b)
    x = [c for c in prever.variaveis(da) if not c.endswith("_cat")]
    pd.testing.assert_frame_equal(da[da.mes <= "2020-06"][x], db[db.mes <= "2020-06"][x])


def test_bloco_incompleto_e_recusado(monkeypatch):
    class Resposta:
        status = 206
        def read(self): return b"123"
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(baixar.urllib.request, "urlopen", lambda *a, **k: Resposta())
    with pytest.raises(OSError):
        baixar.baixar_bloco("https://exemplo", 0, 9)
