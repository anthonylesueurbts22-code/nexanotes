import os

DATABASE = os.environ.get("NEXANOTES_DB", "nexanotes.db")
SECRET_KEY = os.environ.get("NEXANOTES_SECRET_KEY", "dev-only-change-me")

# Clé d'accès au service d'export "PaperVault" : fournie par l'environnement
# (secret GitHub Actions, coffre de secrets en production), jamais dans le code.
# L'ancienne clé commitée a été RÉVOQUÉE chez le fournisseur (voir RAPPORT.md).
PAPERVAULT_API_KEY = os.environ.get("PAPERVAULT_API_KEY", "")
