# xmltvfr-tuliprox

Sert le guide TV de [xmltvfr.fr](https://xmltvfr.fr) à [Tuliprox](https://github.com/euzu/tuliprox) **sans qu'il se mélange au guide du fournisseur IPTV**.

## Le problème

Le guide xmltvfr.fr et celui de beaucoup de fournisseurs utilisent les mêmes identifiants de chaînes (`TF1.fr` d'un côté, `tf1.fr` de l'autre). Quand les deux sont déclarés dans Tuliprox, il les fusionne et garde les programmes des deux sources. Comme les horaires diffèrent d'une ou deux minutes, le guide affiche des programmes en double qui se chevauchent.

## Ce que fait ce service

Toutes les 12 heures, il :

1. télécharge le guide xmltvfr.fr (fichier complet, complété par le fichier France) ;
2. ne garde que les chaînes de la liste [`channels.txt`](channels.txt) ;
3. préfixe leurs identifiants : `TF1.fr` devient `xfr.TF1.fr` ;
4. sert le résultat en HTTP sur `http://<machine>:8095/xmltvfr.xml.gz`.

Dans Tuliprox, les chaînes pointent vers les identifiants `xfr.…` : elles ne reçoivent plus que le guide xmltvfr. Le guide du fournisseur reste utilisé pour toutes les autres chaînes.

Si xmltvfr.fr est indisponible, le guide précédent reste servi.

## Installation (Dockhand ou Docker Compose)

```yaml
services:
  xmltvfr-tuliprox:
    image: ghcr.io/dominolechat/xmltvfr-tuliprox:latest
    container_name: xmltvfr-tuliprox
    environment:
      - TZ=Europe/Paris
    ports:
      - "8095:8080"
    restart: unless-stopped
```

Vérification : `http://<machine>:8095/health` répond `ok` dès que le premier guide est prêt (quelques secondes).

## Réglage de Tuliprox

Dans `source.yml`, bloc `epg:` de l'input :

```yaml
  epg:
    sources:
    - url: http://<machine>:8095/xmltvfr.xml.gz
      priority: -1
    - url: auto
      priority: 0
```

Le mapping doit donner aux chaînes les identifiants préfixés (`@epg_channel_id = "xfr.TF1.fr"`).

## Variables d'environnement

| Variable | Défaut | Rôle |
|:--|:--|:--|
| `XMLTVFR_INTERVAL` | `12` | Heures entre deux mises à jour |
| `XMLTVFR_CHANNELS` | liste `channels.txt` | Identifiants à garder, séparés par des virgules, ou `all` pour tout garder |
| `XMLTVFR_PREFIX` | `xfr.` | Préfixe ajouté aux identifiants |
| `XMLTVFR_SOURCES` | guide complet, puis guide France | URLs des guides, la première l'emporte pour une même chaîne |
| `XMLTVFR_PORT` | `8080` | Port HTTP dans le conteneur |

## Développement

Python 3, bibliothèque standard uniquement.

```bash
python3 -m unittest discover -s tests -v
```

L'image est construite et publiée sur `ghcr.io` par GitHub Actions à chaque modification de `main` et chaque lundi. Elle est testée avant publication avec un vrai téléchargement de xmltvfr.fr.

Merci à [XML TV Fr](https://github.com/racacax/XML-TV-Fr), projet gratuit qui vit de dons.
