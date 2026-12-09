"""Injecte une faille par famille de contrôle dans votre dépôt NexaNotes (TP 7, jour 3).

Usage, depuis la racine de VOTRE dépôt, sur une NOUVELLE branche :
    git switch -c piege
    python /chemin/vers/piege.py .
    git add -A && git commit -m "test: branche piege" && git push -u origin piege
Puis ouvrez une pull request : chaque job de sécurité doit échouer.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
done = []

# 1. SAST : nouvelle route avec injection SQL
routes = root / "app" / "routes.py"
code = routes.read_text(encoding="utf-8")
if "piege_sqli" not in code:
    code += '''

@bp.get("/notes/by-title")
def piege_sqli():
    title = request.args.get("t", "")
    rows = get_db().execute("SELECT * FROM notes WHERE title = '" + title + "'").fetchall()
    return jsonify([to_dict(r) for r in rows])
'''
    routes.write_text(code, encoding="utf-8")
    done.append("SAST : injection SQL dans app/routes.py (attendu : job sast en échec)")

# 2. Secrets : clé API en clair
(root / "app" / "partner.py").write_text(
    '# Client du partenaire PaperVault\nPAPERVAULT_API_KEY = "pvk_Zt8Lq2Vx7Rm4Kp9Wc3Hn6Bd1Fs5Gj0Ya"\n',
    encoding="utf-8")
done.append("Secrets : clé en clair dans app/partner.py (attendu : job secrets en échec)")

# 3. SCA : retour à une version vulnérable de PyYAML
req = root / "requirements.txt"
txt = req.read_text(encoding="utf-8")
txt = re.sub(r"(?im)^pyyaml==.*$", "pyyaml==5.3.1", txt)
if "pyyaml==5.3.1" not in txt.lower():
    txt += "\npyyaml==5.3.1\n"
req.write_text(txt, encoding="utf-8")
done.append("SCA : pyyaml==5.3.1, CVE-2020-14343 critique (attendu : job sca en échec)")

# 4. Image : conteneur exécuté en root
df = root / "Dockerfile"
d = df.read_text(encoding="utf-8")
d = re.sub(r"(?m)^USER .*\n", "", d)
df.write_text(d, encoding="utf-8")
done.append("Image : instruction USER supprimée du Dockerfile (attendu : scan d'image en échec, DS-0002)")

# 5. IaC Terraform : SSH ouvert au monde
(root / "infra" / "debug.tf").write_text('''resource "aws_security_group" "debug" {
  name        = "nexanotes-debug"
  description = "Debug temporaire"
  ingress {
    description = "SSH debug"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
''', encoding="utf-8")
done.append("IaC : infra/debug.tf ouvre SSH à 0.0.0.0/0 (attendu : job iac en échec, CKV_AWS_24)")

# 6. IaC Kubernetes : pod de debug privilégié
(root / "k8s" / "debug-pod.yaml").write_text('''apiVersion: v1
kind: Pod
metadata:
  name: debug
  namespace: nexanotes
spec:
  containers:
    - name: debug
      image: busybox:latest
      command: ["sleep", "3600"]
      securityContext:
        privileged: true
''', encoding="utf-8")
done.append("IaC : k8s/debug-pod.yaml privilégié (attendu : job iac en échec, CKV_K8S_16)")

print("Failles injectées :")
for line in done:
    print(" -", line)
