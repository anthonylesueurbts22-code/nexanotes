"""NexaNotes : API de prise de notes (application pédagogique VOLONTAIREMENT vulnérable)."""
from flask import Flask

from . import config, db
from .routes import bp

# En-têtes de sécurité ajoutés à toutes les réponses (TP 5, correction des alertes ZAP).
# L'API ne renvoie que du JSON : aucune ressource externe n'est nécessaire, d'où une CSP fermée.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",  # ZAP 10038
    "X-Frame-Options": "DENY",  # ZAP 10020 (anti-clickjacking)
    "X-Content-Type-Options": "nosniff",  # ZAP 10021
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(config)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    app.register_blueprint(bp)

    @app.after_request
    def add_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    return app
