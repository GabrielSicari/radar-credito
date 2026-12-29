"""Confere a taxa calculada aqui com a serie oficial do Banco Central (SGS 21082).

As duas nascem de recortes diferentes (o SCR.data deixa parte das operacoes de fora),
entao a igualdade exata nao e esperada. Diferenca acima do limite indica erro no pipeline.
"""
import json
import sys
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.21082/dados?formato=json&dataInicial=01/01/2017&dataFinal=31/12/2030"
LIMITE = 0.30  # pontos percentuais


def oficial() -> pd.Series:
    arq = RAIZ / "data/externo/sgs_21082.json"
    if not arq.exists():
        arq.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL, timeout=60) as r:
            arq.write_bytes(r.read())
    d = pd.DataFrame(json.loads(arq.read_text()))
    return pd.Series(d.valor.astype(float).values, pd.to_datetime(d.data, dayfirst=True).dt.to_period("M"))


def calculada(banco: str) -> pd.Series:
    with duckdb.connect(banco, read_only=True) as c:
        d = c.sql("""select mes, 100 * sum(carteira_inadimplente)::double / sum(carteira_ativa)::double as taxa
                     from fct_carteira group by 1 order by 1""").df()
    return pd.Series(d.taxa.values, pd.to_datetime(d.mes).dt.to_period("M"))


def comparar(banco: str) -> pd.DataFrame:
    d = pd.DataFrame({"calculada": calculada(banco), "oficial": oficial()}).dropna()
    d["diferenca"] = d.calculada - d.oficial
    return d


if __name__ == "__main__":
    d = comparar(str(RAIZ / "data/radar.duckdb"))
    pior = d.diferenca.abs().max()
    print(f"{len(d)} meses | correlacao {d.calculada.corr(d.oficial):.4f} | "
          f"diferenca media {d.diferenca.abs().mean():.2f} p.p. | maior {pior:.2f} p.p.")
    sys.exit(int(pior > LIMITE))
