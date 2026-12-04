"""Extract: baixa o CSV oficial da ANEEL e registra um manifesto da carga."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import config


def _calcular_sha256(caminho: Path) -> str:
    """Calcula a 'impressão digital' do arquivo, lendo em pedaços de 1 MB."""
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for pedaco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(pedaco)
    return h.hexdigest()


def _baixar(url: str, destino: Path, tentativas: int = 3) -> None:
    """Download em streaming, com novas tentativas se a conexão falhar."""
    temporario = destino.with_suffix(".part")

    for tentativa in range(1, tentativas + 1):
        try:
            # timeout=(conexão, leitura): 15s para o servidor responder, 60s entre um pedaço e outro
            with requests.get(url, stream=True, timeout=(15, 60)) as resposta:
                resposta.raise_for_status()
                with temporario.open("wb") as f:
                    for pedaco in resposta.iter_content(chunk_size=1024 * 1024):
                        f.write(pedaco)
            temporario.replace(destino)   # só vira o arquivo "oficial" quando terminou inteiro
            return
        except requests.RequestException as erro:
            if tentativa == tentativas:
                raise RuntimeError(f"Falha ao baixar após {tentativas} tentativas") from erro
            espera = 2 ** tentativa       # 2s, 4s, 8s...
            print(f"  tentativa {tentativa} falhou ({erro}); tentando de novo em {espera}s")
            time.sleep(espera)


def extrair(forcar: bool = False) -> Path:
    """Coloca o CSV bruto em data/raw/ e grava um manifest.json ao lado."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    destino = config.RAW_DIR / config.RAW_FILENAME

    if destino.exists() and not forcar:
        print(f"  {destino.name} já existe; use forcar=True para baixar de novo")
    else:
        print("  baixando da ANEEL...")
        _baixar(config.CSV_URL, destino)

    manifesto = {
        "arquivo": destino.name,
        "origem": config.CSV_URL,
        "bytes": destino.stat().st_size,
        "sha256": _calcular_sha256(destino),
        "extraido_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    caminho_manifesto = config.RAW_DIR / "manifest.json"
    caminho_manifesto.write_text(json.dumps(manifesto, indent=2), encoding="utf-8")

    print(f"  {manifesto['bytes'] / 1e6:.1f} MB, sha256 {manifesto['sha256'][:12]}...")
    return destino


if __name__ == "__main__":
    extrair()
