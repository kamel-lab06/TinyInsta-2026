# Exécution dans Google Cloud Shell

## 1. Préparation
Créer une alerte de budget à 20 USD dans la console (ce n'est pas un plafond). Utiliser un projet personnel dédié, avec facturation et Firestore en mode Datastore. Ne pas exécuter sur un projet contenant des données importantes. Le code officiel utilise une clé de session et un jeton de seed de démonstration ; remplacer ces valeurs par des secrets privés avant exposition publique, ne jamais les committer. Ne pas utiliser de données personnelles.

Téléverser le ZIP dans Cloud Shell puis :

```bash
unzip TinyInsta-final.zip
cd TinyInsta-final
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r bench/requirements.txt
gcloud config get-value project
export PROJECT=$(gcloud config get-value project)
gcloud app describe
# si aucune application n'existe : gcloud app create (choisir la région)
gcloud datastore indexes create index.yaml --project "$PROJECT"
# attendre que l'index soit READY dans la console Datastore
gcloud app deploy app.yaml --version auto-r1 --project "$PROJECT"
export HOST=$(gcloud app describe --project "$PROJECT" --format='value(defaultHostname)')
export TEMPLATE="https://{version}-dot-${HOST}"
curl -fsS "https://${HOST}/api/timeline?user=probe"
```

## 2. Jeux de données
Le script génère les 26 jeux exacts. Sur un projet neuf seulement :

```bash
python scripts/campaign.py seed --project "$PROJECT"
curl -fsS "https://${HOST}/api/timeline?user=base_u00000"
```

Vérifier que count vaut 20 et que les auteurs correspondent au compte et ses suivis. En cas de seed interrompu, ne pas relancer sans vérifier ou purger les préfixes ; `--purge-first` efface les jeux du sujet.

## 3. Mesures
Lancer séparément, contrôler les coûts après chaque partie. Les scripts déploient et arrêtent les versions fixes. En cas de coupure Cloud Shell, vérifier et arrêter manuellement les versions fixes. Ne jamais dépasser 4 instances fixes ni 64 clients. Ne pas lancer deux campagnes simultanément.

```bash
python scripts/campaign.py part1 --project "$PROJECT" --host-template "$TEMPLATE"
python scripts/campaign.py part2 --project "$PROJECT" --host-template "$TEMPLATE"
make figures
```

Chaque run dure 45 s (10 s de chauffe exclues). Une répétition par défaut ; pour répéter, utiliser `--repeats 2` dès le départ et surveiller les coûts. Ne pas écraser les journaux existants. Examiner figures/runs.csv : instances observées, erreurs, latences. Si le nombre d'instances diffère, ne pas interpréter le run comme valide. Vérifier les logs Gunicorn et la saturation avant la partie 3.

```bash
# Seulement si la concurrence du worker apparaît comme goulot plausible :
python scripts/campaign.py part3 --project "$PROJECT" --host-template "$TEMPLATE"
make figures
```

L'optimisation utilise 1 worker et 4 threads sur une instance B1, sans modifier la timeline. Si le goulot observé est différent, revoir cette hypothèse. Comparer les résultats et compléter README.md, y compris les verdicts, la facturation, les dates et les limites. Aucun graphique réel n'est fourni avant les mesures.

## 4. Rendu et arrêt
Publier le dépôt sur GitHub/GitLab (sans secrets), conserver raw et figures, déposer l'URL du dépôt et `https://$HOST` sur Madoc. Vérifier les versions actives avec `gcloud app versions list`. Arrêter uniquement les versions de benchmark encore actives (`gcloud app versions stop fixed1`, etc., optimized1 également). Garder la version par défaut fonctionnelle jusqu'à correction. Purger les jeux devenus inutiles après validation. La date de remise du sujet était le 27 novembre 2026 ; vérifier si un dépôt tardif est accepté.
