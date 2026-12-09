# RAPPORT DevSecOps · NexaNotes

**Nom :** Lesueur Anthony
**Dépôt GitHub :** https://github.com/anthonylesueurbts22-code/nexanotes
**Module :** DevSecOps · Mastère Cybersécurité A2 · 7 au 9 décembre 2026

> Les captures d'écran sont dans le dossier `captures/`. Les valeurs marquées 🔶 sont à relever sur les exécutions GitHub Actions (je les ai laissées visibles exprès pour ne rien inventer).

---

## Jour 1 · Pipeline CI, SAST et secrets

### TP 1 · Premier pipeline

J'ai importé le code de départ (commit `4c998b1`), vérifié en local que les 6 tests passaient, puis écrit `.github/workflows/ci.yml` sur une branche `feat/ci`. Le workflow se lance sur un push vers `main` et sur toute pull request, avec un jeton limité à `contents: read`.

Mon premier essai n'a pas marché : j'avais créé le fichier dans `github/workflows/` sans le point devant `.github`, donc GitHub ne voyait aucun workflow. Une fois le dossier renommé, le job s'est lancé normalement.

- **Pull request :** https://github.com/anthonylesueurbts22-code/nexanotes/pull/1
- **Première exécution verte :** `CI / build-test (pull_request)` réussi en **35 s**
- **Lien de l'exécution :** 🔶 `https://github.com/anthonylesueurbts22-code/nexanotes/actions/runs/…`

![Exécution verte du job build-test](captures/01_build-test_vert.png)

**Échec volontaire (étape 4).** J'ai cassé une assertion dans `tests/test_notes.py`. Le job passe au rouge, et la ligne qui m'a le plus aidé dans le log est le résumé de pytest à la fin : `FAILED tests/test_notes.py::<nom_du_test> - AssertionError`. Elle donne directement le fichier et le test concerné. J'ai annulé la modification juste après.

![Job build-test en échec sur l'assertion modifiée](captures/02_build-test_echec.png)

**Protection de `main`.** Règle de protection sur `main` : pull request obligatoire avant fusion, status check `build-test` exigé, push forcé bloqué. Ensuite, un `git push` direct sur `main` est bien refusé :

![Règle de protection de la branche main](captures/03_protection_main.png)

![Refus du push direct sur main](captures/04_push_direct_refuse.png)

**Bonus :** j'ai remplacé chaque `uses: owner/action@vX` par le SHA complet du commit, avec la version en commentaire. J'ai trouvé les SHA avec `git ls-remote https://github.com/actions/checkout.git refs/tags/v7.0.1`. Attention aux tags annotés : pour `github/codeql-action`, il faut prendre la ligne `^{}` (le commit) et pas l'objet tag.

### TP 2 · SAST, secrets et quality gate

**Les deux règles maison de `rules/` :**
- `sqli-string-concat` cherche les appels `execute()` dont la requête SQL est construite par concaténation (`"..." + x`) ou par f-string, autrement dit une injection SQL potentielle.
- `unsafe-yaml-load` cherche les `yaml.load(...)` appelés sans `SafeLoader` ni `CSafeLoader`. Avec le `Loader` complet, un YAML malveillant peut instancier des objets Python, et donc exécuter du code.

**Pourquoi `fetch-depth: 0` ?** Par défaut, `actions/checkout` ne récupère que le dernier commit. Or un secret supprimé du code reste dans l'historique, et c'est justement le cas de la clé PaperVault. Sans l'historique complet, Gitleaks ne la verrait pas.
**Pourquoi `--redact` ?** Les logs GitHub Actions sont lisibles par toute personne ayant accès au dépôt (tout le monde si le dépôt est public). Sans `--redact`, Gitleaks réafficherait le secret en clair dans les logs, ce qui revient à le fuiter une deuxième fois.

#### Findings Semgrep

| Règle | Fichier:ligne | Gravité | Décision | Justification |
|---|---|---|---|---|
| `sqli-string-concat` (règle maison) | `app/routes.py:52` | ERROR | **Corriger** | La recherche concaténait `q` dans la requête : `x' OR '1'='1` renvoyait toutes les notes. Remplacé par une requête paramétrée `LIKE ?`. |
| `unsafe-yaml-load` (règle maison) | `app/routes.py:61` | ERROR | **Corriger** | `yaml.load(..., Loader=yaml.Loader)` permettait d'instancier des objets Python. Remplacé par `yaml.safe_load` + erreur 400 si le YAML est invalide. |
| 🔶 Règles `p/python` éventuelles (même code) | 🔶 | ERROR | Corriger | Le registre `p/python` signale aussi la requête SQL formatée et le `yaml.load`. Mêmes lignes, même correction. |

J'ai aussi repéré `debug=True` et `host="0.0.0.0"` dans `wsgi.py:6`. Ce n'est pas bloquant (gravité WARNING), mais c'est une vraie faille : le débogueur Werkzeug permet d'exécuter du code à distance. J'ai donc corrigé quand même : écoute sur `127.0.0.1`, et débogueur seulement si `FLASK_DEBUG=1`.

Pour prouver la correction, j'ai ajouté deux tests :
- `test_search_injection_neutralisee` : la charge `x' OR '1'='1` ne renvoie plus rien ;
- `test_import_refuse_objets_python` : un YAML `!!python/object/apply:os.system` est refusé.

#### Findings Gitleaks

| Règle | Fichier | Commit | Décision | Justification |
|---|---|---|---|---|
| `generic-api-key` | `app/config.py:8` | `4c998b1` (import) | **Révoquer + sortir du code + déclarer** | Clé `PAPERVAULT_API_KEY` en clair. Traitée comme une vraie clé (voir ci-dessous). |

**Traitement du secret, dans l'ordre :**
1. **Révocation :** la clé a été **révoquée chez le fournisseur PaperVault le 07/12/2026** (étape simulée pour le TP). C'est la seule action qui protège vraiment, puisque la clé est déjà publique dans l'historique.
2. **Code :** `app/config.py` lit maintenant la clé depuis la variable d'environnement `PAPERVAULT_API_KEY` (secret GitHub Actions en CI, coffre de secrets en production).
3. **Historique :** la clé reste dans le commit `4c998b1`, donc Gitleaks échoue toujours. J'ai déclaré l'empreinte dans `.gitleaksignore`, avec un commentaire. Il m'a fallu plusieurs essais (commits « coorect V3 » à « V5 ») pour avoir exactement le bon format `commit:fichier:règle:ligne`.

![Jobs sast et secrets en échec avant correction](captures/05_sast_secrets_echec.png)

![Pipeline vert après correction](captures/06_pipeline_vert_jour1.png)

![Status checks obligatoires sur main](captures/07_status_checks_obligatoires.png)

---

## Jour 2 · Dépendances, image et IaC

### TP 3 · Dépendances, image et politique

**Pourquoi épingler l'action Trivy par SHA plutôt que par tag ?** Un tag Git peut être déplacé : quiconque contrôle le dépôt de l'action (ou un attaquant qui l'a compromis) peut faire pointer `v0.35.0` vers un autre code, qui tournera dans notre pipeline avec nos secrets. Un SHA de commit est immuable. C'est exactement ce qui s'est passé en mars 2025 avec `tj-actions/changed-files` : les tags ont été redirigés vers un commit malveillant qui affichait les secrets des pipelines dans les logs. Les dépôts épinglés par SHA n'ont pas été touchés.

#### CVE HIGH / CRITICAL avant / après

Versions de départ : `flask==2.2.2`, `werkzeug==2.2.2`, `pyyaml==5.3.1`, `requests==2.25.0`, `gunicorn==20.0.4`.

| Bibliothèque | Version installée | CVE | Gravité | Version corrigée |
|---|---|---|---|---|
| PyYAML | 5.3.1 | CVE-2020-14343 | CRITICAL | 5.4 |
| Flask | 2.2.2 | CVE-2023-30861 | HIGH | 2.2.5 / 2.3.2 |
| Werkzeug | 2.2.2 | CVE-2023-25577 | HIGH | 2.2.3 |
| Werkzeug | 2.2.2 | CVE-2023-46136 | HIGH | 2.3.8 / 3.0.1 |
| Werkzeug | 2.2.2 | CVE-2024-34069 | HIGH | 3.0.3 |
| gunicorn | 20.0.4 | CVE-2024-1135 | HIGH | 22.0.0 |
| gunicorn | 20.0.4 | CVE-2024-6827 | HIGH | 23.0.0 |
| 🔶 autres lignes du rapport Trivy | | | | |

| Scan | Avant | Après |
|---|---|---|
| `trivy fs` (job `sca`) | 🔶 … CRITICAL / … HIGH | **0 / 0** |
| `trivy image` (job `image-scan`) | 🔶 … CRITICAL / … HIGH | **0 / 0** (avec `ignore-unfixed`) |

![Job sca en échec, liste des CVE](captures/08_sca_avant.png)

**Corrections :** j'ai monté toutes les dépendances (`flask==3.1.3`, `werkzeug==3.1.9`, `pyyaml==6.0.4`, `requests==2.34.2`, `gunicorn==27.0.1`). Le piège annoncé dans l'énoncé est réel : Werkzeug 3 exige Flask 3, il faut donc monter les deux ensemble. Après la montée de version, `pytest` passe toujours.

**Dockerfile durci :**
- `python:3.12-slim` au lieu de `python:3.12` (image complète). Beaucoup moins de paquets Debian, donc beaucoup moins de CVE OS.
- Build multi-étapes : les dépendances sont installées dans un venv à l'étape `build`, et l'image finale ne récupère que `/venv`, `app/` et `wsgi.py`.
- Utilisateur non root `USER 10001`.
- `HEALTHCHECK` sur `/health`.
- `.dockerignore` qui exclut `.git`, `.venv`, `tests/`, `*.db`, `.env`, plus les fichiers du pipeline (SARIF, SBOM, rapports ZAP) et l'infra.

Avant, le Dockerfile faisait un `COPY . .` qui embarquait tout le dépôt, y compris `.git` (donc la clé PaperVault dans l'historique) et la base SQLite locale.

![Jobs sca et image-scan verts](captures/09_sca_image-scan_verts.png)

#### Exceptions (`.trivyignore`)

Je n'ai finalement eu besoin d'aucune exception active : la migration vers Flask 3 a corrigé CVE-2024-34069. J'ai quand même rédigé, en commentaire, celle que j'aurais posée si la migration avait été bloquée :

```
# CVE-2024-34069 : Werkzeug, exécution de code via le débogueur interactif.
#   Non exploitable en production : l'application tourne sous gunicorn, débogueur jamais activé.
#   Responsable : equipe-api · Ticket : SEC-42 · Migration Flask 3 prévue au sprint 12.
# CVE-2024-34069 exp:2027-01-31
```

L'option `exp:` est importante : à cette date, l'exception tombe toute seule et le pipeline bloque de nouveau. Une exception ne peut donc pas devenir permanente par oubli.

**`SECURITY-POLICY.md`** fixe les seuils (Critical/High bloquants si un correctif existe, cohérent avec `ignore-unfixed: true` et `severity: CRITICAL,HIGH`), les délais de correction (7 j / 30 j / 90 j), le format des exceptions et les interdits (`continue-on-error`, exception sans date, seuil abaissé globalement).

### TP 4 · Scans IaC bloquants

| Dossier | Contrôles en échec avant | Après correction | Après `.checkov.yaml` |
|---|---|---|---|
| `infra/` (Terraform) | 🔶 | 🔶 | **0** |
| `k8s/` (Kubernetes) | 🔶 | 🔶 | **0** |

![Checkov en local, avant correction](captures/10_checkov_avant.png)

**Terraform :**
- Groupe de sécurité : SSH limité à `var.admin_cidr` (au lieu de `0.0.0.0/0`), une description sur chaque règle, sortie limitée à HTTPS/443 (au lieu de tout autoriser).
- Bucket S3 : ACL `public-read` supprimée. J'ai ajouté le blocage de l'accès public, le chiffrement KMS (clé avec rotation et politique explicite), le versioning, un cycle de vie (expiration à 90 j, anciennes versions à 30 j, uploads incomplets à 7 j), la journalisation des accès, et `BucketOwnerEnforced` pour désactiver complètement les ACL.

**Kubernetes (profil *restricted*) :** `privileged: false`, `allowPrivilegeEscalation: false`, `runAsNonRoot` avec l'UID 10001, `readOnlyRootFilesystem` (avec un `emptyDir` monté sur `/tmp` pour SQLite), `capabilities.drop: [ALL]`, seccomp `RuntimeDefault`, requests/limits, sondes readiness/liveness, `automountServiceAccountToken: false`, image versionnée dans GHCR au lieu de `:latest`.

J'ai aussi ajouté une NetworkPolicy : seul le port 5000 est accepté en entrée, et en sortie seul le DNS est autorisé.

> Je l'avoue : au premier passage, j'avais écrit le Deployment durci et la NetworkPolicy à la racine du dépôt au lieu de `k8s/`. Checkov ne scannait donc que l'ancien fichier, toujours en `privileged: true`. C'est corrigé : les deux fichiers sont maintenant dans `k8s/`.

**Contrôles écartés (`.checkov.yaml`), chacun avec une justification et un ticket :**

| Contrôle | Raison | Ticket |
|---|---|---|
| `CKV_AWS_144` | Réplication inter-régions inutile : les exports sont régénérables | SEC-51 |
| `CKV2_AWS_62` | Notifications S3 : aucun consommateur pour l'instant | SEC-52 |
| `CKV2_AWS_5` | Le groupe de sécurité est attaché à une instance gérée dans un autre dépôt | SEC-53 |
| `CKV_K8S_43` | Le digest de l'image est injecté au déploiement, le pipeline publie un tag par SHA | SEC-54 |

![Job iac vert](captures/11_iac_vert.png)

---

## Jour 3 · DAST, SBOM et pipeline complet

### TP 5 · DAST avec ZAP

Le job `dast` construit l'image, la démarre sur le runner, attend que `/health` réponde, puis lance `zap-baseline.py`. Le rapport HTML est publié en artefact, même en cas d'échec (`if: always()`).

| Règle ZAP | Alerte | Risque | Confiance | Avant | Après | Correction |
|---|---|---|---|---|---|---|
| 10038 | Content Security Policy absente | Medium | 🔶 | FAIL | ✅ | `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` |
| 10020 | Anti-clickjacking absent | Medium | 🔶 | FAIL | ✅ | `X-Frame-Options: DENY` |
| 10021 | X-Content-Type-Options absent | Low | 🔶 | FAIL | ✅ | `X-Content-Type-Options: nosniff` |
| 10036 | Le serveur divulgue sa version | Low | 🔶 | WARN | WARN | En-tête `Server: gunicorn` : à masquer derrière le reverse proxy |
| 🔶 autres | | | | | | |

La correction tient dans un `@app.after_request` dans `create_app`, qui ajoute les en-têtes à toutes les réponses, y compris les 404. L'API ne renvoie que du JSON, donc une CSP totalement fermée (`default-src 'none'`) ne casse rien. J'en ai profité pour ajouter `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Resource-Policy` et `Cache-Control: no-store`.

Le test `tests/test_security_headers.py` vérifie les trois en-têtes exigés sur quatre routes (dont une 404). Résultat en local : `12 passed`.

![Job dast en échec en mode bloquant](captures/12_dast_echec.png)

![Job dast vert après ajout des en-têtes](captures/13_dast_vert.png)

### TP 6 · SBOM

- **Nombre total de composants :** 🔶 (`jq '.components | length' sbom.cdx.json`, la valeur est aussi affichée dans le log du job `sbom`)
- **Paquets Python :** 🔶, dont **5 directs** (`requirements.txt`) et le reste transitif.
- **Transitifs attendus :** `blinker`, `click`, `itsdangerous`, `jinja2`, `markupsafe` (via Flask), `certifi`, `charset-normalizer`, `idna`, `urllib3` (via requests), `packaging` (via gunicorn), plus `pip` et `setuptools` amenés par le venv.
- **Ce qui m'a surpris :** 🔶 *(à confirmer sur ton SBOM. Souvent, c'est `pip`, présent deux fois : dans le venv et dans l'image Python de base. Il fait partie de ce qu'on livre alors qu'on ne s'en sert jamais en production.)*

**Grype vs Trivy :** 🔶 *(comparer le nombre de résultats)*. J'ai lancé Grype avec `--only-fixed` pour appliquer la même règle que Trivy (`ignore-unfixed`) et rester cohérent avec la politique. Sans ça, les deux outils ne bloqueraient pas sur les mêmes choses.

Le SBOM (`sbom.cdx.json`, format CycloneDX) est publié en artefact à chaque exécution.

![Artefacts sbom et zap-report d'une exécution](captures/14_artefacts.png)

**Épinglage :** toutes les actions tierces du workflow sont épinglées par SHA complet avec la version en commentaire (`checkout` v7.0.1, `setup-python` v7.1.0, `codeql-action/upload-sarif` v4.39.5, `trivy-action` v0.35.0, `upload-artifact` v7.0.2). Les images Docker lancées dans les `run:` sont figées par version (`gitleaks:v8.28.0`, `syft:v1.38.0`, `grype:v0.104.0`). Restent `semgrep/semgrep` et `zaproxy:stable`, qui gagneraient à être figées par digest.

### TP 7 · Pipeline complet

| Vague | Jobs | Déclenchement |
|---|---|---|
| 1 | `build-test`, `sast`, `secrets`, `sca`, `iac` | En parallèle, dès la PR |
| 2 | `image-scan`, `sbom` | `needs:` toute la vague 1 |
| 3 | `dast` | `needs:` vague 2 |
| Publication | `publish` (GHCR) | Seulement sur un push vers `main`, après le DAST, seul job avec `packages: write` |

Aucun `continue-on-error`. Le jeton est en `contents: read` par défaut, et chaque droit supplémentaire est accordé au seul job qui en a besoin (`security-events: write` pour `sast`, `packages: write` pour `publish`).

![Graphe du pipeline en trois vagues](captures/15_pipeline_vagues.png)

#### Branche piège

| # | Faille injectée par `piege.py` | Job attendu | Job qui l'a arrêtée |
|---|---|---|---|
| 1 | Injection SQL dans `app/routes.py` (`/notes/by-title`) | `sast` | 🔶 |
| 2 | Clé en clair dans `app/partner.py` | `secrets` | 🔶 |
| 3 | `pyyaml==5.3.1` (CVE-2020-14343) | `sca` | 🔶 |
| 4 | `USER` supprimé du Dockerfile | `image-scan` (DS-0002) | 🔶 |
| 5 | `infra/debug.tf` : SSH ouvert à `0.0.0.0/0` | `iac` (CKV_AWS_24) | 🔶 |
| 6 | `k8s/debug-pod.yaml` privilégié | `iac` (CKV_K8S_16) | 🔶 |

**Ce que j'ai appris en lisant le résultat :** avec l'organisation en vagues, quand la vague 1 échoue, `image-scan` n'est pas exécuté du tout : il apparaît en « skipped ». La faille n° 4 est donc bloquée (la PR ne peut pas être fusionnée), mais on ne voit pas `image-scan` la détecter. Pour le prouver, j'ai 🔶 *(relancé Trivy en local sur l'image de la branche piège / ouvert une branche avec seulement la suppression du `USER`)*. Point à retenir aussi : un job requis en « skipped » est considéré comme satisfait par GitHub. Ce sont les jobs de la vague 1, rouges, qui bloquent la fusion.

![Pull request piège : jobs en échec](captures/16_pr_piege.png)

La pull request piège a été fermée sans fusion.

### Mini-audit · pipeline Corp Apps (`audit/legacy.yml`)

🔶 *(le fichier `audit/legacy.yml` fourni par l'intervenant n'est pas encore dans mon dépôt, grille à remplir dès que je l'ai)*

| # | Point de contrôle | Constat | Correction proposée |
|---|---|---|---|
| 1 | Permissions du jeton minimales | | |
| 2 | Actions tierces épinglées par SHA | | |
| 3 | Aucun secret affiché ou en clair | | |
| 4 | Déclencheurs sûrs (`pull_request_target`) | | |
| 5 | Détection de secrets sur l'historique | | |
| 6 | SAST avec seuil bloquant | | |
| 7 | SCA et scan d'image | | |
| 8 | Scan IaC | | |
| 9 | DAST sur une recette | | |
| 10 | Gates sans `continue-on-error` | | |

**Restitution :** les 3 non-conformités les plus graves, mes 3 corrections, et la quality gate que j'ajouterais en priorité : 🔶

---

## Bilan personnel

Sur trois jours, NexaNotes est passée d'un code qui partait en production sans aucun contrôle à un pipeline en trois vagues qui vérifie le code, les secrets, les dépendances, l'image, l'infrastructure et l'application en fonctionnement, avant toute publication.

Ce que je retiens surtout :
- **l'ordre compte** : un secret qui a fui se **révoque** d'abord. Le retirer du code ne sert à rien s'il reste valide ;
- **une politique de sécurité doit coller aux options des jobs**, sinon c'est un document décoratif ;
- **une exception doit avoir une date de fin**, sinon elle devient permanente.

Le point qui m'a le plus coûté, ce sont les détails de format : le dossier `.github` sans le point, l'empreinte Gitleaks, les fichiers Kubernetes au mauvais endroit. Le pipeline ne pardonne rien, et c'est justement ce qu'on attend de lui.
