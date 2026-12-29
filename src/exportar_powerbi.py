"""Gera os CSVs que alimentam o modelo do Power BI e a tabela de conferencia das medidas.

Os CSVs ficam no repositorio, entao o relatorio abre em qualquer computador sem instalar nada.
Nenhuma taxa vai pronta: o Power BI recebe os valores em reais e calcula a razao das somas.
"""
import json
from pathlib import Path

import duckdb
import pandas as pd

from analisar import carteira, decompor
from conferir import comparar, oficial

RAIZ = Path(__file__).resolve().parents[1]
BANCO = str(RAIZ / "data/radar.duckdb")
SAIDA = RAIZ / "data/saida"
PASTA = RAIZ / "powerbi"
BASE = "2024-12-31"
CHAVE = ["cliente", "produto"]
CARTEIRA_ALERTA = 5e8  # mesmo corte usado no painel
LIMITE_MB = 6

UFS = {
    "Norte": {"AC": "Acre", "AM": "Amazonas", "AP": "Amapá", "PA": "Pará", "RO": "Rondônia", "RR": "Roraima",
              "TO": "Tocantins"},
    "Nordeste": {"AL": "Alagoas", "BA": "Bahia", "CE": "Ceará", "MA": "Maranhão", "PB": "Paraíba", "PE": "Pernambuco",
                 "PI": "Piauí", "RN": "Rio Grande do Norte", "SE": "Sergipe"},
    "Centro-Oeste": {"DF": "Distrito Federal", "GO": "Goiás", "MS": "Mato Grosso do Sul", "MT": "Mato Grosso"},
    "Sudeste": {"ES": "Espírito Santo", "MG": "Minas Gerais", "RJ": "Rio de Janeiro", "SP": "São Paulo"},
    "Sul": {"PR": "Paraná", "RS": "Rio Grande do Sul", "SC": "Santa Catarina"},
}
# (cliente, nome na origem, faixa curta, ordem). Ordem ate 7: renda informada de pessoa fisica.
PORTES = [
    ("PF", "Até 1 salário mínimo", "Até 1 SM", 1), ("PF", "Mais de 1 a 2 salários mínimos", "1 a 2 SM", 2),
    ("PF", "Mais de 2 a 3 salários mínimos", "2 a 3 SM", 3), ("PF", "Mais de 3 a 5 salários mínimos", "3 a 5 SM", 4),
    ("PF", "Mais de 5 a 10 salários mínimos", "5 a 10 SM", 5), ("PF", "Mais de 10 a 20 salários mínimos", "10 a 20 SM", 6),
    ("PF", "Acima de 20 salários mínimos", "Acima de 20 SM", 7), ("PF", "Sem rendimento", "Sem rendimento", 8),
    ("PF", "Indisponível", "Renda não informada", 9), ("PJ", "Micro", "Micro", 10), ("PJ", "Pequeno", "Pequeno", 11),
    ("PJ", "Médio", "Médio", 12), ("PJ", "Grande", "Grande", 13), ("PJ", "Indisponível", "Porte não informado", 14),
]


def fim_do_mes(s: pd.Series) -> pd.Series:
    return pd.PeriodIndex(s, freq="M").to_timestamp(how="end").strftime("%Y-%m-%d")


def dimensoes(con: duckdb.DuckDBPyConnection, fim: str) -> dict[str, pd.DataFrame]:
    # Produto em ordem de peso na alta: as primeiras colunas da matriz sao as que importam.
    d = decompor(carteira(con, BASE, CHAVE), carteira(con, fim, CHAVE), CHAVE)
    ordem = (d.efeito_taxa + d.efeito_mix).groupby(d.produto).sum().sort_values(ascending=False).index
    return {
        "dim_produto": pd.DataFrame({"produto_id": range(1, len(ordem) + 1), "produto": ordem}),
        "dim_cliente": pd.DataFrame({"cliente": ["PF", "PJ"], "nome": ["Pessoa física", "Pessoa jurídica"]}),
        "dim_uf": pd.DataFrame([(uf, nome, reg) for reg, d in UFS.items() for uf, nome in d.items()],
                               columns=["uf", "estado", "regiao"]).sort_values("uf"),
        "dim_porte": pd.DataFrame([(o, c, n, f) for c, n, f, o in PORTES], columns=["porte_id", "cliente", "porte", "faixa"]),
    }


def fatos(con: duckdb.DuckDBPyConnection, dim: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    con.register("p", dim["dim_produto"])
    con.register("t", dim["dim_porte"])
    valores = """round(sum(carteira_ativa))::bigint as carteira_ativa,
                 round(sum(carteira_inadimplente))::bigint as carteira_inadimplente,
                 round(sum(vencido_15_90))::bigint as vencido_15_90"""
    cart = con.sql(f"""select strftime(mes, '%Y-%m-%d') as mes, uf, cliente, produto_id, {valores}
                       from fct_carteira join p using (produto) group by all order by all""").df()
    porte = con.sql(f"""select strftime(mes, '%Y-%m-%d') as mes, porte_id, i.cliente, {valores}
                        from int_carteira_mensal i join t using (cliente, porte) group by all order by all""").df()

    b = pd.read_parquet(SAIDA / "backtest.parquet").merge(dim["dim_produto"], on="produto")
    b["mes"] = fim_do_mes(b.mes)
    # As mesmas janelas de src/prever.py. O corte de out/2022 fica fora das duas: o resultado dele cai em 2023.
    b["fase"] = "Entre as duas"
    b.loc[b.mes >= "2023", "fase"] = "Prova final"
    b.loc[b.mes < "2022-10", "fase"] = "Desenvolvimento"
    b["erro_modelo"] = b.carteira * (b.alvo - b.prev).abs()
    b["erro_fica_igual"] = b.carteira * b.alvo.abs()
    b["erro_tendencia"] = b.carteira * (b.alvo - b.d_taxa_3.fillna(0)).abs()
    b["movimentos_fortes"] = (b.alvo.abs() > 0.2).astype(int)
    b["acertos_direcao"] = ((b.prev > 0) == (b.alvo > 0)).astype(int) * b.movimentos_fortes
    b["previsoes"] = 1
    soma = ["carteira", "erro_modelo", "erro_fica_igual", "erro_tendencia", "previsoes", "movimentos_fortes", "acertos_direcao"]
    teste = b.groupby(["mes", "fase", "cliente", "produto_id"])[soma].sum().round().astype("int64").reset_index()

    a = pd.read_parquet(SAIDA / "alerta.parquet").merge(dim["dim_produto"], on="produto")
    a["mes"] = fim_do_mes(a.mes)
    grande = a.carteira >= CARTEIRA_ALERTA
    # Zero: carteira pequena demais para entrar na lista de alertas.
    a["posicao"] = a.prev.where(grande).rank(ascending=False, method="first").fillna(0).astype("int64")
    a["inadimplente"] = a.inad_rs.round().astype("int64")
    a["carteira"] = a.carteira.round().astype("int64")
    a["variacao_prevista"] = a.prev.round(4)
    alerta = a.sort_values(["posicao", "uf", "cliente", "produto_id"])[
        ["mes", "uf", "cliente", "produto_id", "posicao", "carteira", "inadimplente", "variacao_prevista"]]

    o = oficial()
    serie = pd.DataFrame({"mes": fim_do_mes(o.index), "taxa_oficial": o.values})
    return {"fato_carteira": cart, "fato_porte": porte, "fato_backtest": teste, "fato_alerta": alerta, "fato_serie_oficial": serie}


def esperados(con: duckdb.DuckDBPyConnection, fim: str) -> list[dict]:
    """Valores calculados no banco original, sem passar pelos CSVs.

    `filtro` e um filtro em DAX. Quando e um dicionario, representa uma linha de um grafico aberto por essas colunas.
    """
    d = decompor(carteira(con, BASE, CHAVE), carteira(con, fim, CHAVE), CHAVE)
    d["total"] = d.efeito_taxa + d.efeito_mix
    met = json.loads((SAIDA / "metricas.json").read_text())["prova_final"]
    conf = comparar(BANCO).diferenca.abs()
    b = pd.read_parquet(SAIDA / "backtest.parquet")
    b = b[b.mes >= "2023"]
    por_corte = b.assign(m=b.carteira * (b.alvo - b.prev).abs(), s=b.carteira * b.alvo.abs()).groupby("mes")[["m", "s"]].sum()

    def um(sql: str, *p) -> float:
        return float(con.execute(sql, list(p)).fetchone()[0])

    def taxa(mes: str, filtro: str = "true", coluna: str = "carteira_inadimplente", tabela: str = "fct_carteira") -> float:
        return um(f"select sum({coluna})::double / sum(carteira_ativa)::double from {tabela} where mes = ?::date and {filtro}", mes)

    def soma(coluna: str, mes: str) -> float:
        return um(f"select sum({coluna})::double / 1e9 from fct_carteira where mes = ?::date", mes)

    um_ano = str((pd.Timestamp(fim) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)).date())
    media12 = um("""select avg(t) from (select sum(carteira_inadimplente)::double / sum(carteira_ativa)::double t
                    from fct_carteira where mes > ?::date and mes <= ?::date group by mes)""", um_ano, fim)
    uf1, tx1 = con.execute("""select uf, sum(carteira_inadimplente)::double / sum(carteira_ativa)::double t
                              from fct_carteira where mes = ?::date group by 1 order by 2 desc limit 1""", [fim]).fetchone()
    # Mesma decomposicao, mas dentro de um estado: o peso de cada produto e calculado sobre a carteira do estado.
    def no_estado(mes: str) -> pd.DataFrame:
        return con.execute("""select cliente, produto, sum(carteira_ativa)::double as carteira,
                              sum(carteira_inadimplente)::double as inad from fct_carteira
                              where mes = ?::date and uf = 'MT' group by all""", [mes]).df()
    mt = decompor(no_estado(BASE), no_estado(fim), CHAVE)
    rural = d[(d.cliente == "PF") & (d.produto == "Rural")].iloc[0]
    rural_pf = {"'Cliente'[Cliente]": "PF", "'Produto'[Produto]": "Rural"}
    data = "'Calendário'[Data] = DATE({}, {}, {})"
    dez, ano24 = data.format(2024, 12, 31), "'Calendário'[Ano] = 2024"
    linhas = [
        ("Inadimplência %", "Brasil, último mês", "", taxa(fim), "%"),
        ("Inadimplência %", "Brasil, dez/2024", dez, taxa(BASE), "%"),
        ("Inadimplência %", "Brasil, ano de 2024 (tem de dar dezembro)", ano24, taxa(BASE), "%"),
        ("Inadimplência % no mês base", "Brasil", "", taxa(BASE), "%"),
        ("Atraso curto %", "Brasil, último mês", "", taxa(fim, coluna="vencido_15_90"), "%"),
        ("Inadimplência % (12 meses antes)", "Brasil", "", taxa(um_ano), "%"),
        ("Variação em 12 meses (p.p.)", "Brasil", "", 100 * (taxa(fim) - taxa(um_ano)), "p.p."),
        ("Inadimplência % (média de 12 meses)", "Brasil", "", media12, "%"),
        ("Carteira (R$ bi)", "Brasil, último mês", "", soma("carteira_ativa", fim), "R$ bi"),
        ("Valor inadimplente (R$ bi)", "Brasil, último mês", "", soma("carteira_inadimplente", fim), "R$ bi"),
        ("Valor inadimplente (R$ bi)", "Brasil, dez/2024", dez, soma("carteira_inadimplente", BASE), "R$ bi"),
        ("Variação desde o mês base (p.p.)", "Brasil", "", 100 * (taxa(fim) - taxa(BASE)), "p.p."),
        ("Efeito taxa (p.p.)", "Brasil", "", d.efeito_taxa.sum(), "p.p."),
        ("Efeito mix (p.p.)", "Brasil", "", d.efeito_mix.sum(), "p.p."),
        ("Contribuição para a alta (p.p.)", "Brasil", "", d.total.sum(), "p.p."),
        ("Efeito taxa (p.p.)", "Rural de pessoa física", rural_pf, rural.efeito_taxa, "p.p."),
        ("Efeito mix (p.p.)", "Rural de pessoa física", rural_pf, rural.efeito_mix, "p.p."),
        ("Contribuição para a alta (p.p.)", "Rural de pessoa física", rural_pf, rural.total, "p.p."),
        ("Participação na alta %", "Rural de pessoa física", rural_pf, rural.total / d.total.sum(), "%"),
        ("Efeito taxa (p.p.)", "Mato Grosso", "'UF'[Sigla] = \"MT\"", mt.efeito_taxa.sum(), "p.p."),
        ("Efeito mix (p.p.)", "Mato Grosso", "'UF'[Sigla] = \"MT\"", mt.efeito_mix.sum(), "p.p."),
        ("Posição do estado", f"Estado com a maior taxa ({uf1})", {"'UF'[Sigla]": uf1}, 1.0, "n"),
        ("Inadimplência %", "Rural de pessoa física", rural_pf, taxa(fim, "cliente = 'PF' and produto = 'Rural'"), "%"),
        ("Inadimplência %", f"Maior taxa entre os estados ({uf1})", f"'UF'[Sigla] = \"{uf1}\"", tx1, "%"),
        ("Inadimplência % por porte", "PF com renda acima de 20 salários", "'Porte'[Ordem] = 7",
         taxa(fim, "cliente = 'PF' and porte = 'Acima de 20 salários mínimos'", tabela="int_carteira_mensal"), "%"),
        ("Diferença média para a oficial (p.p.)", "Todos os meses", "", conf.mean(), "p.p."),
        ("Maior diferença para a oficial (p.p.)", "Todos os meses", "", conf.max(), "p.p."),
        ("Erro do modelo (p.p.)", "Prova final, 2023 a 2026", "", met["mae_modelo"], "p.p."),
        ("Erro da regra simples (p.p.)", "Prova final, 2023 a 2026", "", met["mae_fica_igual"], "p.p."),
        ("Erro de repetir a tendência (p.p.)", "Prova final, 2023 a 2026", "", met["mae_tendencia"], "p.p."),
        ("Ganho sobre a regra simples %", "Prova final, 2023 a 2026", "", 1 - met["mae_modelo"] / met["mae_fica_igual"], "%"),
        ("Acerto de direção %", "Prova final, 2023 a 2026", "", met["acerta_direcao"], "%"),
        ("Previsões avaliadas", "Prova final, 2023 a 2026", "", float(met["previsoes"]), "n"),
        ("Trimestres em que o modelo ganhou", "Prova final, 2023 a 2026", "", float((por_corte.m < por_corte.s).sum()), "n"),
    ]
    return [{"medida": m, "contexto": c, "filtro": f, "valor": v, "unidade": u} for m, c, f, v, u in linhas]


def escrever(v: float, unidade: str) -> str:
    n = {"%": f"{100 * v:,.3f}%", "p.p.": f"{v:,.3f} p.p.", "R$ bi": f"R$ {v:,.1f} bi", "n": f"{v:,.0f}"}[unidade]
    return n.replace(",", "_").replace(".", ",").replace("_", ".").replace("p,p,", "p.p.")


def conferencia(linhas: list[dict], tamanhos: dict[str, int], fim: str) -> str:
    corpo = "\n".join(f"| {x['medida']} | {x['contexto']} | {escrever(x['valor'], x['unidade'])} |" for x in linhas)
    arquivos = "\n".join(f"| `{k}.csv` | {n:,} |".replace(",", ".") for k, n in tamanhos.items())
    return f"""# Conferência das medidas

Valores calculados no banco DuckDB do projeto, sem passar pelos CSVs nem pelo Power BI. Cada medida do relatório tem de
mostrar o mesmo número, sem filtros além do contexto indicado. Último mês: {fim[5:7]}/{fim[:4]}. Mês base: 12/2024.

| Medida no Power BI | Contexto | Valor esperado |
|---|---|---|
{corpo}

O efeito taxa do rural de pessoa física é 0,60 ponto. Somando o efeito mix, que é levemente negativo, a contribuição
total fica em 0,59.

## Linhas por arquivo

| Arquivo | Linhas |
|---|---|
{arquivos}

Gerado por `src/exportar_powerbi.py`. Para refazer a conta com as fórmulas DAX do modelo, veja
`verificacao/conferir_dax.mjs`.
"""


if __name__ == "__main__":
    c = duckdb.connect(BANCO, read_only=True)
    fim = c.execute("select strftime(max(mes), '%Y-%m-%d') from fct_carteira").fetchone()[0]
    dim = dimensoes(c, fim)
    tabelas = dim | fatos(c, dim)
    dados = PASTA / "dados"
    dados.mkdir(parents=True, exist_ok=True)
    for nome, df in tabelas.items():
        df.to_csv(dados / f"{nome}.csv", index=False, encoding="utf-8", lineterminator="\n")
    # O arredondamento para reais inteiros nao pode mudar o total do mes, e nenhum recorte pode sumir nos joins.
    for nome in ("fato_carteira", "fato_porte"):
        no_csv = int(tabelas[nome].query("mes == @fim").carteira_ativa.sum())
        no_banco = float(c.execute("select sum(carteira_ativa) from fct_carteira where mes = ?::date", [fim]).fetchone()[0])
        assert abs(no_csv - no_banco) < 1e4, (nome, no_csv, no_banco)
    linhas = esperados(c, fim)
    (PASTA / "verificacao").mkdir(exist_ok=True)
    (PASTA / "verificacao/esperado.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (PASTA / "conferencia.md").write_text(conferencia(linhas, {k: len(v) for k, v in tabelas.items()}, fim), encoding="utf-8")
    mb = sum(f.stat().st_size for f in dados.glob("*.csv")) / 1e6
    assert mb < LIMITE_MB, f"{mb:.1f} MB"
    print(f"{len(tabelas)} arquivos, {mb:.1f} MB em {dados}")
