import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Débogueur interactif uniquement si demandé explicitement, jamais en production
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
