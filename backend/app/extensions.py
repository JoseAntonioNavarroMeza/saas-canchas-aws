from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _client_ip():
    # Detrás de nginx/CloudFront usamos ProxyFix, así que remote_addr ya es la IP real.
    return get_remote_address()


limiter = Limiter(key_func=_client_ip)
