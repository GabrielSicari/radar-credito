"""De onde veio a alta? Separa efeito taxa (o produto piorou) de efeito mix (a carteira mudou de cara).

Decomposicao simetrica: pesos medios entre os dois periodos. As parcelas somam exatamente a variacao total.
"""
import duckdb
import pandas as pd


def decompor(antes: pd.DataFrame, depois: pd.DataFrame, chave: list[str]) -> pd.DataFrame:
    """antes/depois: chave, carteira, inad. Devolve efeitos em pontos percentuais."""
    d = antes.merge(depois, on=chave, how="outer", suffixes=("_0", "_1")).fillna(0)
    tot0, tot1 = d.carteira_0.sum(), d.carteira_1.sum()
    r_total = (d.inad_0.sum() / tot0 + d.inad_1.sum() / tot1) / 2
    w0, w1 = d.carteira_0 / tot0, d.carteira_1 / tot1
    r0 = (d.inad_0 / d.carteira_0.where(d.carteira_0 > 0))
    r1 = (d.inad_1 / d.carteira_1.where(d.carteira_1 > 0))
    # Produto que nao existia em uma das pontas: sem taxa propria, a diferenca e toda mix.
    r0, r1 = r0.fillna(r1), r1.fillna(r0)
    d["taxa_0"], d["taxa_1"] = 100 * r0, 100 * r1
    d["efeito_taxa"] = 100 * (r1 - r0) * (w0 + w1) / 2
    d["efeito_mix"] = 100 * (w1 - w0) * ((r0 + r1) / 2 - r_total)
    return d.sort_values("efeito_taxa", ascending=False).reset_index(drop=True)


def carteira(con: duckdb.DuckDBPyConnection, mes: str, chave: list[str]) -> pd.DataFrame:
    return con.execute(f"""select {', '.join(chave)}, sum(carteira_ativa)::double as carteira,
                                  sum(carteira_inadimplente)::double as inad
                           from fct_carteira where mes = ?::date group by all""", [mes]).df()
