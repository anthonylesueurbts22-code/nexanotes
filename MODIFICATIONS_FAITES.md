# MODIFICATIONS FAITES · NexaNotes

État de départ analysé : branche `feat/ci`, commit `ed6adca` (« ci: tp maj », 09/12/2026 15:01), identique à ton dossier local.
Analyse et modifications du 09/12/2026.

---

## 1. Ce qui était déjà bon (vérifié, non modifié)

### Jour 1
| Élément | Vérification |
|---|---|
| Workflow `ci.yml` : déclencheurs `push` sur `main` + `pull_request`, `permissions: contents: read` | ✅ Conforme |
| Job `build-test` : checkout, Python 3.12 avec cache pip, `requirements-dev.txt`, `pytest`, image taguée avec le SHA | ✅ Conforme |
| Actions épinglées par SHA complet + version en commentaire (bonus TP 1) | ✅ Les 4 SHA vérifiés avec `git ls-remote` : tous corrects, y compris `codeql-action` (le commit `^{}` et pas l'objet tag) |
| Job `sast` : conteneur Semgrep, `p/python` + `rules/`, `--severity ERROR --error`, SARIF publié avec `if: always()`, `security-events: write` sur ce seul job | ✅ Conforme |
| Job `secrets` : Gitleaks v8.28.0, `fetch-depth: 0`, `--redact` | ✅ Conforme |
| Recherche `/notes/search` en requête paramétrée | ✅ Corrigé |
| Import YAML avec `yaml.safe_load` + erreur 400 | ✅ Corrigé |
| Test anti-injection `x' OR '1'='1` + test refus d'objet Python | ✅ Présents |
| `wsgi.py` : débogueur désactivé par défaut, écoute sur 127.0.0.1 | ✅ Bonne initiative (pas demandé) |
| `config.py` : clé PaperVault lue depuis l'environnement | ✅ Conforme |
| `.gitleaksignore` avec l'empreinte de la clé + commentaire | ✅ Conforme (`4c998b1…:app/config.py:generic-api-key:8`) |

### Jour 2
| Élément | Vérification |
|---|---|
| Job `sca` (Trivy fs, épinglé v0.35.0, `ignore-unfixed`, `exit-code: 1`) | ✅ Conforme |
| Job `image-scan` (`needs: build-test`, `vuln,misconfig,secret`) | ✅ Conforme (puis réorganisé en vague 2, voir plus bas) |
| `requirements.txt` à jour (Flask 3 + Werkzeug 3 ensemble) | ✅ Les tests passent |
| `Dockerfile` : `python:3.12-slim`, multi-étapes, `USER 10001`, `HEALTHCHECK` | ✅ Conforme |
| `.trivyignore` : exception CVE-2024-34069 en commentaire, avec justification, responsable, ticket, `exp:` | ✅ Conforme |
| `SECURITY-POLICY.md` : seuils, délais, exceptions, interdits | ✅ Conforme (complété, voir plus bas) |
| `infra/main.tf` : SSH sur `admin_cidr`, descriptions, sortie HTTPS, S3 (public access block, KMS, versioning, lifecycle, logging) | ✅ Conforme (complété, voir plus bas) |
| Job `iac` (Checkov sur `infra/` et `k8s/`) | ✅ Présent |
| `rules.tsv` à la racine | ✅ Présent |

---

## 2. Problèmes trouvés

| # | Problème | Gravité | Conséquence |
|---|---|---|---|
| P1 | Le Deployment durci et la NetworkPolicy étaient **à la racine** (`deployment.yaml`, `networkpolicy.yaml`) et pas dans `k8s/`. `k8s/deployment.yaml` était **toujours l'original** (`privileged: true`, `nexanotes:latest`). | 🔴 Haute | Le job `iac` scanne `k8s/` : il restait rouge, et le durcissement ne comptait pas. |
| P2 | **Pas de `.checkov.yaml`** | 🔴 Haute | Livrable TP 4 manquant. Certains contrôles non pertinents faisaient échouer `iac`. |
| P3 | **Pas de `.dockerignore`** | 🟠 Moyenne | Livrable TP 3 étape 6 manquant. |
| P4 | **`piege.py` commité dans le dépôt.** Il contient une fausse clé `pvk_…` en clair. | 🔴 Haute | Gitleaks scanne tout l'historique et la signalera, donc le job `secrets` passe au rouge. De plus, l'énoncé demande de lancer le script **depuis l'extérieur** du dépôt. |
| P5 | **Tout le travail est sur `feat/ci`, rien n'est fusionné dans `main`.** `main` ne contient que le pipeline du jour 1 (PR #1). | 🔴 Haute | Les checks obligatoires de `main` et la publication GHCR ne fonctionnent pas tant que ce n'est pas fusionné. |
| P6 | Rien du jour 3 : pas de job `dast`, `sbom` ni `publish`, pas d'organisation en vagues, pas d'en-têtes de sécurité | — | À faire (TP 5 à 7) |
| P7 | `RAPPORT.md` presque vide, lien de dépôt incomplet (manquait `/nexanotes`) | — | À compléter |

---

## 3. Modifications effectuées

### Code de l'application
| Fichier | Modification |
|---|---|
| `app/__init__.py` | Ajout de `@app.after_request` dans `create_app` : en-têtes `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, plus `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Resource-Policy`, `Cache-Control: no-store` (TP 5 étape 5). |
| `tests/test_security_headers.py` | **Nouveau.** Vérifie les 3 en-têtes exigés par `rules.tsv` sur 4 routes, dont une 404. **Résultat : 12 tests passent.** |

### Pipeline (`.github/workflows/ci.yml`), réécrit selon le TP 7
| Changement | Détail |
|---|---|
| Organisation en 3 vagues | Vague 1 : `build-test`, `sast`, `secrets`, `sca`, `iac` en parallèle. Vague 2 : `image-scan`, `sbom` (`needs:` toute la vague 1). Vague 3 : `dast`. |
| Nouveau job `sbom` | Syft v1.38.0 → `sbom.cdx.json` (CycloneDX), affiche le nombre de composants, Grype v0.104.0 `--fail-on high --only-fixed` (même règle que Trivy), SBOM publié en artefact. |
| Nouveau job `dast` | Construit et démarre l'image, attend `/health`, ZAP baseline avec `-c rules.tsv -I`, rapport publié en artefact (`if: always()`), logs de l'appli si échec. |
| Nouveau job `publish` | GHCR, **seulement** sur un push vers `main`, après `dast`, avec `packages: write` sur ce seul job. Tag = SHA du commit. Connexion par `docker login` (aucune action tierce en plus). |
| `upload-artifact` épinglé | `actions/upload-artifact@cf430e03…` `# v7.0.2` (SHA vérifié). Toutes les actions sont épinglées. |
| `concurrency` + `timeout-minutes` | Annule les exécutions obsolètes, et aucun job ne tourne indéfiniment. |
| Inchangé | Le contenu des jobs `build-test`, `sast`, `secrets`, `sca`, `iac`. Aucun `continue-on-error`. |

### Infrastructure
| Fichier | Modification |
|---|---|
| `k8s/deployment.yaml` | **Remplacé** par ta version durcie (corrige P1). J'ai ajouté `initialDelaySeconds`/`periodSeconds` aux sondes et mis le vrai nom d'image `ghcr.io/anthonylesueurbts22-code/nexanotes:1.0.0`. |
| `k8s/networkpolicy.yaml` | **Nouveau** (déplacé depuis la racine et complété) : entrée TCP 5000 seulement, sortie limitée au DNS (`policyTypes: [Ingress, Egress]`). |
| `.checkov.yaml` | **Nouveau** (corrige P2) : 4 contrôles écartés, chacun avec justification et ticket (`CKV_AWS_144`, `CKV2_AWS_62`, `CKV2_AWS_5`, `CKV_K8S_43`). |
| `infra/main.tf` | Ajout d'une politique explicite sur la clé KMS (+ `deletion_window_in_days`), et de `aws_s3_bucket_ownership_controls` en `BucketOwnerEnforced` (ACL désactivées). |
| `.dockerignore` | **Nouveau** (corrige P3) : `.git`, `.venv`, `tests/`, `*.db`, `.env`, plus les rapports du pipeline et l'infra. |

### Sécurité / documentation
| Fichier | Modification |
|---|---|
| `.gitleaksignore` | Ajout de l'empreinte de la fausse clé de `piege.py` (`ed6adca…:piege.py:generic-api-key:33`), avec un commentaire (corrige P4 côté historique). |
| `SECURITY-POLICY.md` | Ajout d'un tableau « job → outil → ce qui bloque » qui couvre aussi `sbom` (Grype) et `dast` (ZAP). |
| `RAPPORT.md` | Rempli pour les 3 jours, rédigé à la première personne, avec emplacements de captures et réponses aux questions des TP. |
| `MODIFICATIONS_FAITES.md` | Ce document. |

---

## 4. Ce qu'il te reste à faire (dans l'ordre)

0. **Remplacer le workflow à la main** : le dossier `.github` ne peut pas être modifié à distance. Copie `C:\Users\HP\Downloads\OneDrive_2_09-12-2026\ci.yml` vers `nexanotes\.github\workflows\ci.yml` (écrase l'ancien).
1. **Supprimer les doublons et le script piège du dépôt** (à lancer depuis le dossier `nexanotes`) :
   ```bash
   git rm deployment.yaml networkpolicy.yaml
   git mv piege.py ../piege.py     # garde le script, mais hors du dépôt
   ```
2. **Lancer les tests en local :** `pytest -q` doit afficher `12 passed`.
3. **Lancer Checkov en local** (`checkov -d infra/ -d k8s/`). Je n'ai pas pu l'exécuter de mon côté. Si un contrôle échoue encore, corrige-le ou ajoute-le dans `.checkov.yaml` avec une justification.
4. **Commit et push sur `feat/ci`**, puis vérifie que tout est vert dans la pull request. Si Gitleaks signale encore `piege.py`, copie l'empreinte **exacte** qu'il affiche dans `.gitleaksignore` (la ligne peut différer).
5. **Fusionner `feat/ci` dans `main`** via une pull request (corrige P5).
6. **Status checks obligatoires de `main`** : ajouter `sca`, `image-scan`, `iac`, `sbom`, `dast` (en plus de `build-test`, `sast`, `secrets`).
7. **Branche piège** : `git switch -c piege`, `python ../piege.py .`, push, PR **sans fusionner**. Note les jobs qui échouent, puis ferme la PR.
8. **Captures d'écran** (dossier `captures/`, noms déjà référencés dans le rapport) :

| Fichier | Ce qu'il faut capturer |
|---|---|
| `01_build-test_vert.png` | PR #1, check `CI / build-test` vert |
| `02_build-test_echec.png` | Log du job en échec avec la ligne `FAILED tests/…` |
| `03_protection_main.png` | Settings › Rules : le ruleset de `main` |
| `04_push_direct_refuse.png` | Terminal : le refus du `git push` sur `main` |
| `05_sast_secrets_echec.png` | PR avec `sast` et `secrets` rouges |
| `06_pipeline_vert_jour1.png` | Même PR, tout vert après correction |
| `07_status_checks_obligatoires.png` | Liste des status checks requis |
| `08_sca_avant.png` | Log Trivy du job `sca` avec le tableau des CVE |
| `09_sca_image-scan_verts.png` | Jobs `sca` et `image-scan` verts |
| `10_checkov_avant.png` | Terminal : `checkov` en local avant correction (récap Passed/Failed) |
| `11_iac_vert.png` | Job `iac` vert |
| `12_dast_echec.png` | Job `dast` rouge (avant l'ajout des en-têtes) |
| `13_dast_vert.png` | Job `dast` vert |
| `14_artefacts.png` | Bas de la page d'exécution : artefacts `sbom-cyclonedx` et `zap-report` |
| `15_pipeline_vagues.png` | Graphe des jobs en 3 vagues |
| `16_pr_piege.png` | PR piège avec les jobs en échec |

9. **Remplacer les 🔶 du rapport** par les vraies valeurs (nombres de CVE, de contrôles Checkov, de composants SBOM, lien d'exécution).
10. **Mini-audit** : récupérer `audit/legacy.yml` sur Teams et remplir la grille.

> Astuce pour la capture 12 : pour obtenir un `dast` rouge, pousse d'abord le nouveau `ci.yml` **sans** les modifications de `app/__init__.py`, puis pousse les en-têtes dans un second commit.
