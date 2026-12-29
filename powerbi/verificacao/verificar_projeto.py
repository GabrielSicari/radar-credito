"""Confere o projeto do Power BI sem abrir o Power BI Desktop: indentacao do TMDL, nomes e referencias.

Uso: python powerbi/verificacao/verificar_projeto.py (so usa a biblioteca padrao)
"""
import csv
import json
import re
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1]
DEF = PASTA / "RadarCredito.SemanticModel/definition"
REL = PASTA / "RadarCredito.Report/definition"
NOME = r"(?:'((?:[^']|'')+)'|([^\s.=']+))"
erros: list[str] = []


def checar(ok: bool, texto: str) -> None:
    if not ok:
        erros.append(texto)


def nome(m: re.Match, i: int = 1) -> str:
    return (m[i] or m[i + 1]).replace("''", "'")


def ler_modelo() -> dict:
    tabelas = {}
    for arq in sorted((DEF / "tables").glob("*.tmdl")):
        linhas = arq.read_text(encoding="utf-8").split("\n")
        t = {"colunas": {}, "medidas": {}, "itens": {}, "m": "", "arquivo": arq.name}
        atual, anterior = None, 0
        for i, linha in enumerate(linhas, 1):
            if not linha.strip():
                continue
            tabs = len(linha) - len(linha.lstrip("\t"))
            checar(not linha[tabs:].startswith(" ") or tabs >= 3, f"{arq.name}:{i} espaco onde deveria haver TAB")
            checar(tabs <= anterior + 2, f"{arq.name}:{i} indentacao pula niveis")
            anterior, corpo = tabs, linha.strip()
            if corpo.startswith("///"):
                continue
            if tabs == 0 and (m := re.match(rf"table {NOME}$", corpo)):
                checar(nome(m) not in tabelas, f"tabela repetida: {nome(m)}")
                tabelas[nome(m)] = t
            elif tabs == 1 and (m := re.match(rf"column {NOME}$", corpo)):
                checar(nome(m) not in t["colunas"], f"coluna repetida: {arq.name} {nome(m)}")
                atual = t["colunas"].setdefault(nome(m), {})
            elif tabs == 1 and (m := re.match(rf"measure {NOME} =(.*)$", corpo)):
                checar(nome(m) not in t["medidas"], f"medida repetida: {nome(m)}")
                atual = t["medidas"].setdefault(nome(m), {"dax": m[3]})
            elif tabs == 2 and (m := re.match(rf"calculationItem {NOME} =(.*)$", corpo)):
                atual = t["itens"].setdefault(nome(m), {"dax": m[3]})
            elif tabs == 1 and corpo.startswith("partition"):
                atual = {}
                t["m"] = "\n".join(linhas[i:])
            elif atual is not None and "dax" in atual and tabs >= 3 and not re.match(r"(ordinal|formatStringDefinition)\b", corpo):
                atual["dax"] += "\n" + corpo
            elif atual is not None and (m := re.match(r"(\w+): (.+)$", corpo)) and tabs == 2:
                atual[m[1]] = m[2].strip("'")
    return tabelas


def conferir_dax(tabelas: dict) -> int:
    medidas = {m for t in tabelas.values() for m in t["medidas"]}
    contagem = 0
    for t in tabelas.values():
        for onde, objeto in (t["medidas"] | t["itens"]).items():
            dax = re.sub(r'"(?:[^"]|"")*"', '""', objeto["dax"])
            checar(dax.count("(") == dax.count(")"), f"{onde}: parenteses nao fecham")
            for tab, col in re.findall(r"'([^']+)'\[([^\]]+)\]", dax):
                contagem += 1
                checar(tab in tabelas and col in tabelas[tab]["colunas"], f"{onde}: nao existe '{tab}'[{col}]")
            sem_colunas = re.sub(r"'[^']+'\[[^\]]+\]", "", dax)
            for tab in re.findall(r"'([^']+)'", sem_colunas):
                checar(tab in tabelas, f"{onde}: nao existe a tabela '{tab}'")
            for med in re.findall(r"\[([^@\]][^\]]*)\]", sem_colunas):
                contagem += 1
                checar(med in medidas, f"{onde}: nao existe a medida [{med}]")
    return contagem


def conferir_fontes(tabelas: dict) -> None:
    for tab, t in tabelas.items():
        for col, c in t["colunas"].items():
            checar("dataType" in c and "sourceColumn" in c, f"{tab}[{col}] sem tipo ou origem")
            checar(c.get("sortByColumn", col) in t["colunas"], f"{tab}[{col}] ordena por coluna que nao existe")
        if m := re.search(r'LerCsv\("([^"]+)"', t["m"]):
            with open(PASTA / "dados" / m[1], encoding="utf-8", newline="") as f:
                cabecalho = next(csv.reader(f))
            tipadas = re.findall(r'\{"(\w+)", ([\w. ]+)\}', t["m"])
            for c, _ in tipadas:
                checar(c in cabecalho, f"{tab}: o Power Query tipa {c}, que nao esta em {m[1]}")
            tipos = {"type date": "dateTime", "Int64.Type": "int64", "type number": "double", "type text": "string"}
            for col, c in t["colunas"].items():
                checar(tipos.get(dict(tipadas).get(c["sourceColumn"])) == c["dataType"], f"{tab}[{col}]: tipo diferente no Power Query")
    texto = (DEF / "relationships.tmdl").read_text(encoding="utf-8")
    for bloco in re.split(r"\n\s*\n(?=relationship)", texto):
        lados = [(nome(m, 2), nome(m, 4)) for m in re.finditer(rf"(from|to)Column: {NOME}\.{NOME}", bloco)]
        if len(lados) != 2 or not all(a in tabelas and b in tabelas[a]["colunas"] for a, b in lados):
            erros.append(f"relacao invalida: {lados}")
            continue
        checar("crossFilteringBehavior" not in bloco, f"relacao nas duas direcoes: {lados}")
        # O lado 1 precisa ter chave unica.
        fonte = re.search(r'LerCsv\("([^"]+)"', tabelas[lados[1][0]]["m"])
        if fonte:
            with open(PASTA / "dados" / fonte[1], encoding="utf-8", newline="") as f:
                valores = [x[tabelas[lados[1][0]]["colunas"][lados[1][1]]["sourceColumn"]] for x in csv.DictReader(f)]
            checar(len(valores) == len(set(valores)), f"chave repetida em {lados[1]}")
    refs = {nome(m) for m in re.finditer(rf"^ref table {NOME}$", (DEF / "model.tmdl").read_text(encoding="utf-8"), re.M)}
    checar(refs == set(tabelas), f"model.tmdl e arquivos de tabela divergem: {refs ^ set(tabelas)}")


def conferir_relatorio(tabelas: dict) -> int:
    campos = 0

    def visitar(no, apelidos, arq):
        nonlocal campos
        if isinstance(no, list):
            for x in no:
                visitar(x, apelidos, arq)
        elif isinstance(no, dict):
            if "From" in no:
                apelidos = apelidos | {x["Name"]: x["Entity"] for x in no["From"] if "Entity" in x}
            for tipo, onde in (("Column", "colunas"), ("Measure", "medidas")):
                if isinstance(no.get(tipo), dict) and "Property" in no[tipo]:
                    fonte = no[tipo]["Expression"]["SourceRef"]
                    tab, prop = fonte.get("Entity") or apelidos.get(fonte.get("Source")), no[tipo]["Property"]
                    campos += 1
                    checar(tab in tabelas and prop in tabelas[tab][onde], f"{arq}: nao existe {tab}[{prop}]")
            for x in no.values():
                visitar(x, apelidos, arq)

    paginas = json.loads((REL / "pages/pages.json").read_text(encoding="utf-8"))["pageOrder"]
    checar(set(paginas) == {p.name for p in (REL / "pages").iterdir() if p.is_dir()}, "pages.json diverge das pastas")
    for pag in paginas:
        p = json.loads((REL / "pages" / pag / "page.json").read_text(encoding="utf-8"))
        caixas = {}
        for arq in sorted((REL / "pages" / pag / "visuals").glob("*/visual.json")):
            v = json.loads(arq.read_text(encoding="utf-8"))
            visitar(v, {}, f"{pag}/{v['name']}")
            q = v["position"]
            checar(v["name"] == arq.parent.name, f"{arq}: nome diferente da pasta")
            checar(q["x"] >= 0 and q["y"] >= 0 and q["x"] + q["width"] <= p["width"] and q["y"] + q["height"] <= p["height"],
                   f"{pag}/{v['name']} sai da pagina")
            for outro, r in caixas.items():
                separado = (q["x"] >= r["x"] + r["width"] or r["x"] >= q["x"] + q["width"]
                            or q["y"] >= r["y"] + r["height"] or r["y"] >= q["y"] + q["height"])
                checar(separado, f"{pag}: {v['name']} fica por cima de {outro}")
            caixas[v["name"]] = q
        for i in p.get("visualInteractions", []):
            checar({i["source"], i["target"]} <= set(caixas), f"{pag}: interacao com visual que nao existe: {i}")
    return campos


if __name__ == "__main__":
    modelo = ler_modelo()
    refs = conferir_dax(modelo)
    conferir_fontes(modelo)
    campos = conferir_relatorio(modelo)
    print(f"{len(modelo)} tabelas, {sum(len(t['medidas']) for t in modelo.values())} medidas, "
          f"{refs} referencias em DAX e {campos} campos no relatorio conferidos")
    print("\n".join(erros) if erros else "Nenhum erro")
    sys.exit(bool(erros))
