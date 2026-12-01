# TinyInsta passe-t-elle à l’échelle ? — Benchmark 2026

## 1. Montage

Application publique : https://stately-bulwark-516101-v8.ew.r.appspot.com/.
Projet GCP : `stately-bulwark-516101-v8`. App Engine Standard, région `europe-west`, Firestore en mode Datastore `eur3`. Version publique initiale `auto-r1` (F1, autoscaling plafonné à 10 instances). Versions expérimentales B1 à scaling manuel : `fixed1-r2`, `fixed2`, `fixed4`, `optimized1`, sans promotion. `fixed1-r2` remplace `fixed1` après des difficultés de démarrage. Toutes les versions expérimentales sont arrêtées à la fin des mesures.

Mesures retenues : 30 novembre et 1er décembre 2026. Client : Google Cloud Shell (emplacement physique exact non relevé), Python 3.12.3, Locust 2.47.0. Runtime serveur Python 3.12. Chaque run dure nominalement 45 s, précédé de cinq réponses HTTP 200 de vérification. Boucle fermée sans réflexion, comptes distincts par utilisateur Locust. Une répétition par configuration pour limiter les dépenses. Les 10 premières secondes des journaux sont exclues des figures ; seules les requêtes démarrées à la concurrence cible sont retenues. La durée analysée s'étend du début de cette fenêtre à la dernière fin de requête enregistrée. Débit utile = succès/durée ; débit total = tentatives retenues/durée. Les latences médianes portent sur les succès.

Les journaux et métadonnées sont dans `raw/`, les scripts dans `scripts/` et `bench/`. Régénération des cinq figures et de leurs CSV depuis le répertoire du projet :

```bash
source .venv/bin/activate
make figures
```

## 2. Résultats

### Partie 1 — Coût d’une requête

**Hypothèses.** U devrait peu influencer la latence grâce aux accès par clé et index. P devrait avoir peu d'effet puisque les requêtes limitent le nombre de posts retournés. F peut accroître le travail de fusion et déclencher le chemin de repli. Dans `get_timeline`, une lecture utilisateur fournit les abonnements ; le code tente une requête IN sur les auteurs suivis et l'utilisateur lui-même, limitée à 20 résultats. En cas d'échec, il interroge séparément les auteurs, trie les résultats puis conserve 20 posts.

Protocole : N=C=1 ; U=100, 1000, 10000 (P=F=20) ; P=10,100,1000 (U=100,F=20) ; F=5 à 100 par pas de 5 (U=120,P=20).

![Figure 1a — Temps serveur selon U et P](figures/fig1a.png)

| Facteur | Valeurs | Temps serveur médian (ms) |
|---|---|---|
| U | 100 / 1000 / 10000 | 27,00 / 28,10 / 27,00 |
| P | 10 / 100 / 1000 | 26,80 / 27,00 / 28,40 |

Une multiplication par 100 de U ne change pas la médiane aux extrémités. Pour P, elle ne l'augmente que de 6 %. Les hypothèses sont compatibles avec les mesures sur ces plages, sans démontrer une invariance universelle.

![Figure 1b — Latences selon F](figures/fig1b.png)

De F=5 à F=25, le temps serveur passe de 24,45 à 28,70 ms. À F=30 il atteint 552,75 ms (facteur 19,26 par rapport à F=25), puis 1807,60 ms à F=100. La croissance après la rupture est globalement forte, non strictement monotone. Le passage à 31 auteurs (F+1) est compatible avec une limite de la requête IN et un repli vers des requêtes séquentielles ; le chemin effectif n'a cependant pas été journalisé. L'augmentation est essentiellement dans le temps serveur et non dans le surcoût client–serveur.

**Lectures et coût théorique.** Pour un jeu complet, IN retourne 1+min(20,(F+1)P) entités ; le repli retourne 1+(F+1)min(P,20). U n'intervient pas directement. Ces nombres ne sont pas un comptage de lectures facturées : index, requêtes échouées et règles de facturation peuvent modifier le total. Pour un tarif régional r USD/100 000 lectures, le coût des seules lectures d'un million de timelines est 10 × L × r USD, hors gratuité.

| Configuration | Entités IN / repli | Coût IN / repli (USD, en fonction de r) |
|---|---:|---:|
| Balayage U, P=F=20 | 21 / 421 | 210r / 4210r |
| P=10, F=20 | 21 / 211 | 210r / 2110r |
| P=100 ou 1000, F=20 | 21 / 421 | 210r / 4210r |
| F=5, P=20 | 21 / 121 | 210r / 1210r |
| F=30, P=20 | 21 / 621 | 210r / 6210r |
| F=100, P=20 | 21 / 2021 | 210r / 20210r |

Pour tout F du balayage, le coût du repli est 10(1+20(F+1))r USD. Le tarif exact eur3 reste à confirmer dans le sélecteur régional de la [grille officielle Datastore](https://cloud.google.com/datastore/pricing). À titre illustratif uniquement, pour r=0,06 USD, les coûts seraient 12,60 USD pour IN, 252,60 USD pour le repli de base et 1212,60 USD pour F=100. Ces montants ne sont pas les coûts observés de la campagne.

### Partie 2 — Capacité

**Hypothèse.** Le débit augmente puis plafonne lorsque les ressources de traitement saturent. Avec des instances indépendantes et une distribution équilibrée, le débit maximal devrait croître proportionnellement à N. Le lancement `gunicorn -b :$PORT main:app` utilise normalement un worker synchrone en l'absence de surcharge de configuration ; les attentes Datastore peuvent limiter le parallélisme. Le nombre de workers effectif n'a pas été vérifié dans les logs.

Protocole : jeu base (U=1000,P=F=20), N=1,2,4, C=1,2,4,8,16,32,64.

![Figure 2a — Débit selon C et N](figures/fig2a.png)

| N | Maximum observé (req/s) | C du maximum | Accélération | Efficacité |
|---:|---:|---:|---:|---:|
| 1 | 30,72 | 32 | 1 | 100 % |
| 2 | 42,88 | 16 | 1,40 | 69,8 % |
| 4 | 91,61 | 32 | 2,98 | 74,6 % |

Pour N=1, un plateau autour de 23–25 req/s apparaît dès C=2, avec un pic isolé à C=32. Pour N=2, le plateau est autour de 38–43 req/s à partir de C=16 ; pour N=4, le maximum est atteint à C=32, puis le débit diminue. Le critère de 95 % du maximum observé donne respectivement C=32,16,32, mais le pic isolé de N=1 rend ce critère fragile. Les maxima ne constituent pas une estimation robuste de capacité stable. Le gain horizontal est sous-linéaire selon ces maxima ; répartition imparfaite, ressources partagées et variabilité sont des explications possibles, non isolées expérimentalement.

![Figure 2b — Latence et loi de Little](figures/fig2b.png)

À C=64, la médiane passe de 2610,70 ms (N=1) à 623,50 ms (N=4), soit une division par 4,19. La hausse de latence malgré des temps serveur proches de 30 ms est compatible avec une attente avant traitement. La loi de Little prédit une moyenne W=C/X, non une médiane. Le CSV fournit la moyenne et le débit total. À N=1,C=8, moyenne 325,89 ms contre 328,90 ms prédits ; à N=1,C=64, 2647,78 contre 2863,14 ms ; à N=4,C=64, 757,47 contre 776,65 ms. La relation reste approximativement vérifiée en saturation. Les requêtes non terminées et les effets de frontière de la fenêtre peuvent expliquer une partie des écarts.

### Partie 3 — Corriger et re-mesurer

**Hypothèse.** Quatre threads peuvent mieux recouvrir les attentes d'E/S et réduire la file d'attente sans augmenter le nombre d'instances. La configuration `app-optimized.yaml` remplace la commande initiale par `gunicorn --workers 1 --worker-class gthread --threads 4 -b :$PORT main:app`. Même runtime, classe B1, jeu base, N=1 et grille de C. Version séparée `optimized1`, non promue.

![Figure 3 — Débit avant et après](figures/fig3.png)

| C | Avant (req/s) | Après (req/s) | Gain relatif |
|---:|---:|---:|---:|
| 1 | 22,73 | 26,96 | +18,6 % |
| 2 | 23,79 | 29,51 | +24,0 % |
| 4 | 23,65 | 30,19 | +27,7 % |
| 8 | 24,32 | 30,32 | +24,7 % |
| 16 | 24,57 | 29,71 | +20,9 % |
| 32 | 30,72 | 28,21 | −8,2 % |
| 64 | 22,35 | 28,33 | +26,8 % |

Six configurations progressent, mais le maximum observé n'augmente pas (30,32 contre 30,72 req/s). À C=64, la médiane diminue de 2610,70 à 2116,55 ms (18,9 %). L'hypothèse est partiellement soutenue, sans preuve causale : une seule répétition, mesures à des dates différentes et amélioration déjà visible à C=1. Les 7 runs initiaux totalisent 8 erreurs contre 26 après optimisation sur les journaux complets. La correction ne change pas la sémantique métier ; elle peut augmenter la mémoire, la pression sur Datastore et les risques liés à l'état partagé. Aucun surcoût spécifique aux threads n'a été isolé. Le problème de F élevé n'est pas résolu.

## 3. Tableau des verdicts

| Dimension | Passe à l'échelle ? | Jusqu'où ? | Pourquoi | Preuve |
|---|---|---|---|---|
| U | Oui sur la plage | 100–10000 | Accès sélectifs | Fig. 1a |
| P | Oui sur la plage | 10–1000 | Résultats limités | Fig. 1a |
| F | Non | Rupture entre 25 et 30 | Repli probable et fan-out | Fig. 1b |
| N | Partiellement | 1–4 | Parallélisme, gain sous-linéaire | Fig. 2a |

## 4. Validité

1. **Instances réelles.** Les 54 runs satisfont le critère du script, notamment le nombre d'identifiants `X-Instance` distincts attendu dans la fenêtre analysée : 26 runs à N=1 en partie 1, sept pour chacun de N=1,2,4 en partie 2, sept à N=1 en partie 3. Cela ne garantit pas une répartition équilibrée. Voir `figures/runs.csv`.
2. **Indépendance.** Une seule répétition, ordre croissant par balayage, données réutilisées, caches et conditions réseau variables. Les vérifications de disponibilité et l'exclusion des dix premières secondes réduisent les effets de démarrage sans supprimer les biais. Les pics et creux isolés ne sont pas des preuves de mécanisme.
3. **Réseau.** La médiane de la différence client–serveur vaut 14,10 ms sur base en partie 1, soit environ 33 % de la médiane client de 43 ms. Ce proxy inclut aussi proxy HTTP, attente et autres traitements ; la part réseau pure n'est pas isolée. À F=100, 13,60 ms pour 1822,05 ms de latence client, soit environ 0,75 %.
4. **Échecs.** Un statut non-200 ou une exception est un échec. Sur les journaux complets retenus : partie 1, 0/11432 ; partie 2, 43/38254 ; partie 3, 26/9206. Total 69/58892 (0,117 %). 47 erreurs DNS et 22 connexions refusées, toutes sans réponse HTTP (statut 0). La fenêtre des figures ne contient qu'un échec, en partie 3. Une tentative initiale archivée dans `diagnostics/` avait notamment 2720 HTTP 500 ; elle est exclue des figures, mais pas du périmètre financier. La disponibilité initiale est une explication possible. Le client ne valide pas systématiquement la sémantique JSON.
5. **Chemin exercé.** Le code cible la timeline et les jeux exacts ; les vérifications préalables contrôlent HTTP 200, les en-têtes et le nombre de posts retournés. Le chemin IN/repli n'a pas été directement instrumenté ni la correspondance exhaustive avec les posts attendus vérifiée. La rupture constitue un indice, pas une preuve. Les logs de démarrage Gunicorn et métriques CPU n'ont pas été exploités pour isoler le goulot.
6. **Coût.** Voir section suivante. Les volumes facturés de lectures, écritures et heures d'instance n'ont pas été relevés séparément ; les modèles théoriques ne les remplacent pas.

## 5. Coût de la campagne

Rapport Google Cloud consulté le 1er décembre 2026, période du 27 novembre au 1er décembre, regroupements par service et par projet. Le projet est confirmé par son ID. Le coût affiché est de 1,58 € (App Engine), entièrement compensé par 1,58 € d'autres remises ; total net 0,00 €. Aucun montant Datastore distinct n'apparaît. La facturation est provisoire et peut être actualisée. Elle couvre le projet sur la période, y compris les tentatives et déploiements, pas uniquement les 54 runs retenus. Les heures d'instance et opérations Datastore exactes ne sont pas isolées. Les benchmarks nominaux représentent au minimum 45 s × (26+7×(1+2+4)+7), soit 3690 secondes-instance (environ 1,03 h), hors démarrages, attentes, warmups et tentatives antérieures ; ce n'est pas le volume facturé. Le budget d'alerte est de 18 €, non un plafond automatique. Le coût observé avant remises représente 8,8 % de ce budget. Les versions fixes ont été arrêtées ; la version publique demeure disponible pour la correction.

## 6. Sécurisation après les benchmarks

Le 1er décembre 2026, la version auto-secure a remplacé auto-r1. La route /admin/seed a été désactivée en retirant le jeton et en refusant les accès sans jeton configuré. Le refus HTTP 403 et le fonctionnement de la timeline ont été vérifiés. Cette correction est postérieure aux benchmarks et ne modifie pas les résultats expérimentaux. La version initiale a été supprimée.
