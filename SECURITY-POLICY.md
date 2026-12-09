# Politique de gestion des vulnérabilités · NexaNotes

Version 1.0 · relue en pull request comme le code · appliquée par le pipeline (`.github/workflows/ci.yml`).

## Seuils appliqués par le pipeline

| Criticité | Dans le pipeline | Délai de correction | Exception possible |
|---|---|---|---|
| Critical | Bloquant | 7 jours | Oui, validée par le RSSI |
| High | Bloquant si un correctif existe (`ignore-unfixed`) | 30 jours | Oui, justifiée et datée |
| Medium | Informatif | 90 jours | Backlog de l'équipe |
| Low | Informatif | Au fil de l'eau | Non nécessaire |
| Présente dans le catalogue CISA KEV ou EPSS élevé | Bloquant quel que soit le score | Immédiat | Non |

## Contrôles et seuils par job

| Job | Outil | Ce qui bloque |
|---|---|---|
| `sast` | Semgrep (`p/python` + `rules/`) | Tout finding de gravité ERROR |
| `secrets` | Gitleaks (historique complet) | Tout secret non déclaré dans `.gitleaksignore` |
| `sca` | Trivy fs | CVE CRITICAL/HIGH avec correctif disponible |
| `iac` | Checkov (Terraform + Kubernetes) | Tout contrôle en échec non listé dans `.checkov.yaml` |
| `image-scan` | Trivy image | CVE, mauvaise configuration ou secret CRITICAL/HIGH |
| `sbom` | Syft + Grype | CVE HIGH ou plus avec correctif (`--only-fixed`, même règle que Trivy) |
| `dast` | ZAP baseline | Règles en `FAIL` dans `rules.tsv` (CSP, clickjacking, X-Content-Type-Options) |

## Exceptions

Une exception est **individuelle** (un identifiant CVE ou un contrôle Checkov), **justifiée**, **datée** et **attribuée** :

- vulnérabilités : fichier `.trivyignore`, avec `exp:AAAA-MM-JJ` (le pipeline rebloque à l'expiration) ;
- infrastructure : fichier `.checkov.yaml` (`skip-check`), chaque ligne commentée avec son ticket.

Interdits : `continue-on-error: true` sur un job de sécurité, seuil abaissé pour tout le dépôt, exception sans date.

## Responsabilités

- L'équipe de développement corrige dans les délais ci-dessus.
- L'équipe sécurité valide les exceptions Critical et revoit les exceptions chaque mois.
