import pytest

EXPECTED = {
    "Content-Security-Policy": "frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
}


@pytest.mark.parametrize("path", ["/health", "/notes", "/notes/999", "/route-inconnue"])
def test_entetes_de_securite_sur_toutes_les_reponses(client, path):
    """Les en-têtes exigés par rules.tsv (10038, 10020, 10021) sont présents, y compris sur les 404."""
    r = client.get(path)
    for name, fragment in EXPECTED.items():
        assert name in r.headers, f"{name} absent sur {path}"
        assert fragment in r.headers[name]
