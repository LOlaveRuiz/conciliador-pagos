"""Simula al procesador de pagos: envía un webhook firmado a la API local.

Uso:
    python ejemplos/firmar_webhook.py evt_001 pago.aprobado ORD-1001
"""

import hashlib
import hmac
import json
import os
import sys
import urllib.request

API = os.getenv("API_URL", "http://localhost:8000")
SECRETO = os.getenv("WEBHOOK_SECRET", "secreto-de-desarrollo")


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit("Uso: python ejemplos/firmar_webhook.py <id_evento> <tipo> <referencia>")
    evento_id, tipo, referencia = sys.argv[1:]

    cuerpo = json.dumps({"id": evento_id, "tipo": tipo, "referencia": referencia}).encode()
    firma = hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()

    pedido = urllib.request.Request(
        f"{API}/webhooks/procesador",
        data=cuerpo,
        headers={"Content-Type": "application/json", "X-Firma": firma},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido) as respuesta:
            print(respuesta.status, respuesta.read().decode())
    except urllib.error.HTTPError as error:
        print(error.code, error.read().decode())


if __name__ == "__main__":
    main()
