"""Baixa os arquivos anuais do SCR.data, do Banco Central.

- Retoma um download interrompido de onde parou.
- So aceita o arquivo depois de testar a integridade do zip.
- Nao baixa de novo o que nao mudou: compara o tamanho com o do servidor.

Uso: python src/baixar.py 2017 2026
"""
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
URL = "https://www.bcb.gov.br/pda/desig/scrdata_{ano}.zip"
TENTATIVAS = 6
BLOCO = 8 * 1024 * 1024  # conexoes longas com o servidor perdem velocidade; blocos curtos nao


def info_remota(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r:
        return {"tamanho": int(r.headers["Content-Length"]), "modificado": r.headers.get("Last-Modified")}


def integro(arquivo: Path, tamanho: int) -> bool:
    if not arquivo.exists() or arquivo.stat().st_size != tamanho:
        return False
    try:
        with zipfile.ZipFile(arquivo) as z:
            return z.testzip() is None
    except zipfile.BadZipFile:
        return False


def baixar_bloco(url: str, inicio: int, fim: int) -> bytes:
    pedido = urllib.request.Request(url, headers={"Range": f"bytes={inicio}-{fim}"})
    with urllib.request.urlopen(pedido, timeout=60) as r:
        if r.status != 206:
            raise OSError(f"servidor ignorou o intervalo (status {r.status})")
        dados = r.read()
    if len(dados) != fim - inicio + 1:
        raise OSError("bloco incompleto")
    return dados


def baixar(ano: int, manifesto: dict) -> str:
    url, destino = URL.format(ano=ano), RAW / f"scrdata_{ano}.zip"
    remoto = info_remota(url)
    if manifesto.get(str(ano)) == remoto and destino.exists():
        return "sem mudanca"
    if integro(destino, remoto["tamanho"]):
        manifesto[str(ano)] = remoto
        return "ja estava completo"
    # Se o arquivo local e maior que o remoto, ele e de outra versao.
    if destino.exists() and destino.stat().st_size >= remoto["tamanho"]:
        destino.unlink()
    falhas = 0
    while falhas < TENTATIVAS:
        inicio = destino.stat().st_size if destino.exists() else 0
        if inicio >= remoto["tamanho"]:
            if integro(destino, remoto["tamanho"]):
                manifesto[str(ano)] = remoto
                return "baixado"
            destino.unlink()
            falhas += 1
            continue
        try:
            with open(destino, "ab") as f:
                f.write(baixar_bloco(url, inicio, min(inicio + BLOCO, remoto["tamanho"]) - 1))
        except OSError as erro:
            falhas += 1
            print(ano, "bloco falhou, tentando de novo:", erro, flush=True)
            time.sleep(2 ** falhas)
    raise RuntimeError(f"{ano}: arquivo incompleto depois de {TENTATIVAS} falhas")


def main(inicio: int, fim: int) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    caminho = RAW / "manifesto.json"
    manifesto = json.loads(caminho.read_text()) if caminho.exists() else {}
    for ano in range(inicio, fim + 1):
        print(ano, baixar(ano, manifesto), flush=True)
        caminho.write_text(json.dumps(manifesto, indent=2))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
