# -*- coding: utf-8 -*-
"""Exporta todas las conversaciones (y briefs) de Upstash a archivos JSON
locales, como respaldo o para retestear offline sin volver a pegarle a Redis.

Uso:  python -m eval.export [carpeta_destino]   (default: export/)
"""

import json
import os
import sys

from eval import upstash


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else "export"
    os.makedirs(destino, exist_ok=True)

    chats = upstash.listar_chats()
    print(f"{len(chats)} conversaciones encontradas.")
    for cid in chats:
        hist = upstash.get_historial(cid)
        with open(os.path.join(destino, f"hist_{cid}.json"), "w", encoding="utf-8") as f:
            json.dump(hist, f, ensure_ascii=False, indent=2)
        brief = upstash.get_brief(cid)
        if brief:
            with open(os.path.join(destino, f"brief_{cid}.json"), "w", encoding="utf-8") as f:
                json.dump(brief, f, ensure_ascii=False, indent=2)
        print(f"  {cid}: {len(hist)} msgs{' + brief' if brief else ''}")

    print(f"Listo. Archivos en ./{destino}/")


if __name__ == "__main__":
    main()
