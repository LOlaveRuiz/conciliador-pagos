"""Verificación de la firma de los webhooks del procesador.

El procesador firma el cuerpo del pedido con HMAC-SHA256 usando un secreto compartido.
Si la firma no coincide, el aviso no es auténtico y se rechaza.
"""

import hashlib
import hmac


def firmar(cuerpo: bytes, secreto: str) -> str:
    return hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()


def firma_valida(cuerpo: bytes, firma_recibida: str | None, secreto: str) -> bool:
    if not firma_recibida:
        return False
    # compare_digest evita ataques de tiempo al comparar la firma
    return hmac.compare_digest(firmar(cuerpo, secreto), firma_recibida)
