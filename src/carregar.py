"""Converte os CSVs mensais em Parquet, um arquivo por mes (camada bronze).

Carga incremental: cada mes guarda o CRC do CSV de origem. Mes que nao mudou
e pulado; mes revisado pelo Banco Central e carregado de novo.

Uso: python src/carregar.py
"""
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parents[1] / "data"
RAW, BRONZE = DATA / "raw", DATA / "bronze"
COLUNAS = [
    "data_base", "uf", "segmento", "cliente", "cnae_ocupacao", "porte", "modalidade", "submodalidade",
    "origem", "indexador", "numero_de_operacoes", "a_vencer_ate_90_dias", "a_vencer_de_91_ate_360_dias",
    "a_vencer_de_361_ate_1080_dias", "a_vencer_de_1081_ate_1800_dias", "a_vencer_de_1801_ate_5400_dias",
    "a_vencer_acima_de_5400_dias", "carteira_a_vencer", "vencido_de_15_ate_90_dias",
    "vencido_acima_de_90_dias", "carteira_vencida", "carteira_ativa", "carteira_inadimplencia",
    "ativo_problematico",
]


def conferir_colunas(csv: Path) -> None:
    with open(csv, encoding="utf-8-sig") as f:
        achadas = f.readline().strip().replace('"', "").split(";")
    if achadas != COLUNAS:
        raise ValueError(f"{csv.name}: esquema mudou. Diferenca: {set(achadas) ^ set(COLUNAS)}")


def converter(csv: Path, destino: Path) -> int:
    conferir_colunas(csv)
    parcial = destino.with_suffix(".parcial")
    con = duckdb.connect(config={"memory_limit": "4GB"})
    con.execute(f"""
        copy (select * from read_csv('{csv}', delim=';', header=true, quote='"', all_varchar=true))
        to '{parcial}' (format parquet, compression zstd)
    """)
    linhas = con.execute(f"select count(*) from read_parquet('{parcial}')").fetchone()[0]
    con.close()
    parcial.rename(destino)  # so aparece com o nome final quando esta completo
    return linhas


def main() -> None:
    BRONZE.mkdir(parents=True, exist_ok=True)
    caminho = BRONZE / "manifesto.json"
    manifesto = json.loads(caminho.read_text()) if caminho.exists() else {}
    for pacote in sorted(RAW.glob("scrdata_*.zip")):
        if not zipfile.is_zipfile(pacote):
            print(pacote.name, "incompleto, pulei")
            continue
        with zipfile.ZipFile(pacote) as z:
            for item in sorted(z.infolist(), key=lambda i: i.filename):
                mes = re.search(r"(\d{6})", item.filename).group(1)
                destino = BRONZE / f"scr_{mes}.parquet"
                if destino.exists() and manifesto.get(mes, {}).get("crc") == item.CRC:
                    continue
                with tempfile.TemporaryDirectory(dir=DATA) as tmp:
                    csv = Path(tmp) / "mes.csv"
                    with z.open(item) as origem, open(csv, "wb") as saida:
                        shutil.copyfileobj(origem, saida)
                    linhas = converter(csv, destino)
                manifesto[mes] = {"crc": item.CRC, "linhas": linhas}
                caminho.write_text(json.dumps(manifesto, indent=2, sort_keys=True))
                print(mes, linhas, flush=True)


if __name__ == "__main__":
    main()
