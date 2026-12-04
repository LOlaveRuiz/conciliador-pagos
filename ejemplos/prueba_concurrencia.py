"""Envía muchos pedidos idénticos al mismo tiempo y verifica que se cree un solo cobro.

Requiere la API corriendo contra PostgreSQL (por ejemplo, con `docker compose up`).

Uso:
    python ejemplos/prueba_concurrencia.py          # 40 pedidos en paralelo
    python ejemplos/prueba_concurrencia.py 100      # 100 pedidos en paralelo
"""

import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

API = os.getenv("API_URL", "http://localhost:8000")


def main() -> None:
    cantidad = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    clave = str(uuid.uuid4())
    referencia = f"PRUEBA-{clave[:8]}"
    cuerpo = json.dumps({"referencia": referencia, "monto": 5990}).encode()

    def enviar(_):
        pedido = urllib.request.Request(
            f"{API}/cobros",
            data=cuerpo,
            headers={"Content-Type": "application/json", "Idempotency-Key": clave},
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido) as r:
                return r.status, json.loads(r.read())["id"]
        except urllib.error.HTTPError as error:
            return error.code, None

    with ThreadPoolExecutor(cantidad) as ejecutor:
        resultados = list(ejecutor.map(enviar, range(cantidad)))

    codigos = sorted({codigo for codigo, _ in resultados})
    ids = {id_ for _, id_ in resultados if id_ is not None}

    print(f"Pedidos enviados: {cantidad}")
    print(f"Códigos de respuesta: {codigos}")
    print(f"Cobros distintos creados: {len(ids)}")
    print("OK: un solo cobro" if len(ids) == 1 and set(codigos) <= {200, 201} else "FALLÓ")


if __name__ == "__main__":
    main()
