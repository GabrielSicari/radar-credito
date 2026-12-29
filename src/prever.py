"""Alerta antecipado: onde a inadimplencia vai estar daqui a 3 meses?

Unidade: UF x cliente (PF/PJ) x produto. Alvo: variacao da taxa em 3 meses.
Backtest que anda no tempo: em cada corte, o modelo so ve meses cujo resultado
ja era conhecido naquela data. Comparamos com a regra simples "fica igual a hoje"
e com "repete a tendencia dos ultimos 3 meses".
"""
import json
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
H = 3                       # horizonte, em meses: ver docs/decisoes.md
CARTEIRA_MINIMA = 50e6      # recortes menores oscilam por poucos contratos
PROVA_FINAL = pd.Period("2023-01", "M")
CHAVE = ["uf", "cliente", "produto"]
PARAMS = dict(objective="regression_l1", learning_rate=0.03, num_leaves=15, min_data_in_leaf=200,
              feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=10,
              verbose=-1, seed=7, deterministic=True, num_threads=2)


def carregar(banco: str) -> pd.DataFrame:
    with duckdb.connect(banco, read_only=True) as c:
        df = c.sql("""select mes, uf, cliente, produto, carteira_ativa::double as carteira,
                             carteira_inadimplente::double as inad_rs, vencido_15_90::double as atraso_rs
                      from fct_carteira""").df()
    df["mes"] = pd.to_datetime(df["mes"]).dt.to_period("M")
    return df


def montar(df: pd.DataFrame) -> pd.DataFrame:
    # Grade completa: sem ela, "3 linhas atras" poderia nao ser "3 meses atras".
    meses = pd.period_range(df.mes.min(), df.mes.max(), freq="M")
    chaves = df[CHAVE].drop_duplicates()
    d = chaves.merge(pd.DataFrame({"mes": meses}), how="cross").merge(df, how="left", on=CHAVE + ["mes"])
    d = d.sort_values(CHAVE + ["mes"]).reset_index(drop=True)
    d["taxa"] = 100 * d.inad_rs / d.carteira.where(d.carteira > 0)
    d["atraso"] = 100 * d.atraso_rs / d.carteira.where(d.carteira > 0)
    g = d.groupby(CHAVE, sort=False)
    for k in (1, 3, 6, 12):
        d[f"d_taxa_{k}"] = d.taxa - g.taxa.shift(k)
        d[f"d_atraso_{k}"] = d.atraso - g.atraso.shift(k)
    d["cresc_12"] = np.log(d.carteira / g.carteira.shift(12).where(lambda s: s > 0))
    d["cresc_3"] = np.log(d.carteira / g.carteira.shift(3).where(lambda s: s > 0))
    # Contexto: o que acontece com o mesmo produto no pais.
    br = df.groupby(["mes", "cliente", "produto"])[["carteira", "inad_rs", "atraso_rs"]].sum().reset_index()
    br["br_taxa"] = 100 * br.inad_rs / br.carteira
    br["br_atraso"] = 100 * br.atraso_rs / br.carteira
    br = br.sort_values("mes")
    for k in (3, 12):
        ant = br[["mes", "cliente", "produto", "br_taxa", "br_atraso"]].copy()
        ant["mes"] = ant.mes + k
        br = br.merge(ant, how="left", on=["mes", "cliente", "produto"], suffixes=("", f"_{k}"))
        br[f"br_d_taxa_{k}"] = br.br_taxa - br[f"br_taxa_{k}"]
        br[f"br_d_atraso_{k}"] = br.br_atraso - br[f"br_atraso_{k}"]
    cols = ["br_taxa", "br_atraso", "br_d_taxa_3", "br_d_taxa_12", "br_d_atraso_3", "br_d_atraso_12"]
    d = d.merge(br[["mes", "cliente", "produto"] + cols], how="left", on=["mes", "cliente", "produto"])
    d["gap_br"] = d.taxa - d.br_taxa
    d["mes_ano"] = d.mes.dt.month
    d["log_carteira"] = np.log1p(d.carteira)
    d["futuro"] = d.groupby(CHAVE, sort=False).taxa.shift(-H)
    d["alvo"] = d.futuro - d.taxa
    for c in ("cliente", "produto"):
        d[c + "_cat"] = d[c].astype("category")
    return d[(d.carteira >= CARTEIRA_MINIMA) & d.d_taxa_12.notna()]


def variaveis(d: pd.DataFrame) -> list[str]:
    fora = {"mes", "uf", "cliente", "produto", "carteira", "inad_rs", "atraso_rs", "futuro", "alvo"}
    return [c for c in d.columns if c not in fora]


def peso(d: pd.DataFrame) -> pd.Series:
    return np.sqrt(d.carteira)


def treinar(tr: pd.DataFrame, x: list[str]) -> lgb.Booster:
    return lgb.train(PARAMS, lgb.Dataset(tr[x], tr.alvo, weight=peso(tr)), 400)


def backtest(d: pd.DataFrame, inicio: str = "2020-01") -> pd.DataFrame:
    x, saidas = variaveis(d), []
    ultimo = d[d.alvo.notna()].mes.max()
    for corte in pd.period_range(inicio, ultimo, freq="M")[::3]:
        # So entra no treino quem ja teve o resultado observado ate o corte.
        tr = d[(d.mes + H <= corte) & d.alvo.notna()]
        te = d[(d.mes == corte) & d.alvo.notna()].copy()
        assert (tr.mes + H).max() <= corte
        te["prev"] = treinar(tr, x).predict(te[x])
        saidas.append(te)
    return pd.concat(saidas)


def metricas(b: pd.DataFrame) -> dict:
    w = b.carteira
    mae = lambda p: float(np.average((b.alvo - p).abs(), weights=w))
    b = b.copy()
    # Alerta: em cada corte, os 10% com maior alta prevista. Piora real: os 10% que mais subiram.
    alto = lambda s: s.rank(ascending=False, method="first") <= np.ceil(0.10 * len(s))
    por = b.groupby("mes")
    b["piorou"] = por.alvo.transform(alto).astype(bool)
    r = {"mae_modelo": mae(b.prev), "mae_fica_igual": mae(0), "mae_tendencia": mae(b.d_taxa_3.fillna(0)),
         "cortes": int(b.mes.nunique()), "previsoes": len(b)}
    b["extra"] = b.d_atraso_3.fillna(0)
    for nome, col in {"modelo": "prev", "tendencia": "d_taxa_3", "nivel_atual": "taxa", "atraso_curto": "extra"}.items():
        r[f"captura_{nome}"] = float(b.piorou[por[col].transform(alto).astype(bool)].mean())
    forte = b.alvo.abs() > 0.2  # movimentos que mudam decisao; abaixo disso e ruido
    r["acerta_direcao"] = float(((b.prev > 0) == (b.alvo > 0))[forte].mean())
    r["acerta_direcao_atraso"] = float(((b.extra > 0) == (b.alvo > 0))[forte].mean())
    r["movimentos_fortes"] = int(forte.sum())
    return r


def por_ano(b: pd.DataFrame) -> list[dict]:
    return [{"ano": int(a), **metricas(g)} for a, g in b.groupby(b.mes.dt.year)]


if __name__ == "__main__":
    d = montar(carregar(str(RAIZ / "data/radar.duckdb")))
    b = backtest(d)
    # Escolhas de modelo foram feitas so com 2020 a 2022. De 2023 em diante e a prova final.
    m = metricas(b[b.mes >= PROVA_FINAL])
    dev = metricas(b[b.mes + H < PROVA_FINAL])
    print(json.dumps({"prova_final": m, "desenvolvimento": dev}, indent=1))
    print(pd.DataFrame(por_ano(b)).round(3).to_string())
    x = variaveis(d)
    final = treinar(d[d.alvo.notna()], x)
    atual = d[d.mes == d.mes.max()].copy()
    atual["prev"] = final.predict(atual[x])
    saida = RAIZ / "data/saida"; saida.mkdir(exist_ok=True)
    b.drop(columns=["cliente_cat", "produto_cat"]).assign(mes=b.mes.astype(str)).to_parquet(saida / "backtest.parquet")
    atual.drop(columns=["cliente_cat", "produto_cat"]).assign(mes=atual.mes.astype(str)).to_parquet(saida / "alerta.parquet")
    imp = pd.Series(final.feature_importance("gain"), x).sort_values(ascending=False)
    print((100 * imp / imp.sum()).round(1).head(12).to_string())
    (saida / "metricas.json").write_text(json.dumps(
        {"prova_final": m, "desenvolvimento": dev, "horizonte": H, "por_ano": por_ano(b), "importancia": (imp / imp.sum()).round(4).to_dict(),
         "mes_base": str(d.mes.max())}, indent=1))
