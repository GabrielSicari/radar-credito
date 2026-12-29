"""Gera o arquivo leve que alimenta o painel publico (nenhum dado bruto vai para o navegador)."""
import json
from pathlib import Path

import duckdb
import pandas as pd

from analisar import carteira, decompor
from conferir import comparar

RAIZ = Path(__file__).resolve().parents[1]
BANCO = str(RAIZ / "data/radar.duckdb")
BASE = "2024-12-31"


def r(x, n=2):
    return None if pd.isna(x) else round(float(x), n)


if __name__ == "__main__":
    c = duckdb.connect(BANCO, read_only=True)
    fim = str(c.sql("select max(mes) m from fct_carteira").df().m[0])[:10]
    s = c.sql("""select mes, cliente, produto, sum(carteira_ativa)::double / 1e9 a,
                        sum(carteira_inadimplente)::double / 1e9 i
                 from fct_carteira group by all order by mes""").df()
    s["mes"] = pd.to_datetime(s.mes).dt.strftime("%Y-%m")
    meses = sorted(s.mes.unique())
    series = [{"c": k[0], "p": k[1],
               "a": [r(v, 2) for v in g.set_index("mes").a.reindex(meses).fillna(0)],
               "i": [r(v, 3) for v in g.set_index("mes").i.reindex(meses).fillna(0)]}
              for k, g in s.groupby(["cliente", "produto"])]
    d = decompor(carteira(c, BASE, ["cliente", "produto"]), carteira(c, fim, ["cliente", "produto"]), ["cliente", "produto"])
    uf = c.execute("""select uf, cliente, produto,
                             sum(carteira_ativa) filter (where mes = ?::date)::double / 1e9 a0,
                             sum(carteira_inadimplente) filter (where mes = ?::date)::double / 1e9 i0,
                             sum(carteira_ativa) filter (where mes = ?::date)::double / 1e9 a1,
                             sum(carteira_inadimplente) filter (where mes = ?::date)::double / 1e9 i1
                      from fct_carteira group by all""", [BASE, BASE, fim, fim]).df().fillna(0)
    met = json.loads((RAIZ / "data/saida/metricas.json").read_text())
    b = pd.read_parquet(RAIZ / "data/saida/backtest.parquet")
    media = lambda g, col: (g.carteira * col).sum() / g.carteira.sum()
    bt = [{"m": m, "mod": r(media(g, (g.alvo - g.prev).abs()), 3), "base": r(media(g, g.alvo.abs()), 3)}
          for m, g in b.groupby("mes")]
    al = pd.read_parquet(RAIZ / "data/saida/alerta.parquet")
    al = al[al.carteira >= 5e8].sort_values("prev", ascending=False).head(12)
    conf = comparar(BANCO)
    saida = {
        "base": BASE[:7], "fim": fim[:7], "meses": meses, "series": series,
        "linhas": int(c.sql("select sum(recortes) n from int_carteira_mensal").df().n[0]),
        "oficial": [r(v) for v in conf.oficial.reindex(pd.PeriodIndex(meses, freq="M"))],
        "conferencia": {"media": r(conf.diferenca.abs().mean()), "pior": r(conf.diferenca.abs().max()), "meses": len(conf)},
        "decomposicao": [[x.cliente, x.produto, r(x.taxa_0), r(x.taxa_1), r(x.efeito_taxa, 3), r(x.efeito_mix, 3),
                          r(x.carteira_1 / 1e9, 1)] for x in d.itertuples()],
        "uf": [[x.uf, x.cliente, x.produto, r(x.a0, 3), r(x.i0, 4), r(x.a1, 3), r(x.i1, 4)] for x in uf.itertuples() if x.a0 + x.a1 > 0.0005],
        "backtest": bt, "metricas": {k: met[k] for k in ("prova_final", "desenvolvimento", "por_ano")},
        "alerta": [[x.uf, x.cliente, x.produto, r(x.carteira / 1e9, 2), r(x.taxa), r(x.prev)] for x in al.itertuples()],
    }
    alvo = RAIZ / "docs/painel.json"
    alvo.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")))
    print(alvo, alvo.stat().st_size // 1024, "KB", "| efeito taxa", d.efeito_taxa.sum().round(2), "mix", d.efeito_mix.sum().round(2))
