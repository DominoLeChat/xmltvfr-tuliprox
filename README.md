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

## Sources gratuites iptv-org

Le service produit aussi `http://<machine>:8095/iptvorg.m3u` : les flux gratuits **officiels** des chaînes de
`channels.txt` trouvés dans [iptv-org](https://github.com/iptv-org/iptv) (listes France, Pluto TV, Rakuten TV,
Samsung TV Plus et Monaco), mis à jour avec le guide.

Ne sont gardés que les flux servis par la chaîne elle-même ou une plateforme gratuite officielle (liste
`HOTES_OFFICIELS` de [`iptvorg.py`](iptvorg.py)), dans la langue de la chaîne, en continu, sans en-têtes
particuliers. Les rediffusions de serveurs inconnus, nombreuses dans iptv-org pour les chaînes françaises, sont
écartées. Deux flux au plus par chaîne, la meilleure résolution d'abord. [`iptvorg.txt`](iptvorg.txt) relie les
identifiants iptv-org à ceux de xmltvfr quand ils diffèrent (TFX = `NT1.fr`).

Chaque flux porte l'identifiant du guide (`xfr.Arte.fr`) et un nom unique (`Arte (iptv-org)`).

Avec [tuliprox-scanner](https://github.com/DominoLeChat/tuliprox-scanner) 1.8.0 ou plus, il suffit de coller
l'adresse de la liste dans ses **Réglages › Sources gratuites** : il fait les deux étapes ci-dessous tout seul. À la
main :

1. dans `source.yml`, une entrée M3U, ajoutée aux entrées de la cible :

   ```yaml
   inputs:
     - name: iptvorg
       type: m3u
       url: http://<machine>:8095/iptvorg.m3u
       epg:
         sources:
         - url: http://<machine>:8095/xmltvfr.xml.gz
   ```

2. dans les groupes de secours (`failover.yml`), ajouter chaque flux au groupe de sa chaîne. Les lignes prêtes à
   coller sont sur `http://<machine>:8095/iptvorg-failover.yml` :

   ```yaml
   - { input: iptvorg, name: "Arte (iptv-org)" }
   ```

Le scanner teste ces flux comme ceux du fournisseur et ne les met devant que s'ils sont meilleurs ou si ceux du
fournisseur tombent.

## Variables d'environnement

| Variable | Défaut | Rôle |
|:--|:--|:--|
| `XMLTVFR_INTERVAL` | `12` | Heures entre deux mises à jour |
| `XMLTVFR_CHANNELS` | liste `channels.txt` | Identifiants à garder, séparés par des virgules, ou `all` pour tout garder |
| `XMLTVFR_PREFIX` | `xfr.` | Préfixe ajouté aux identifiants |
| `XMLTVFR_SOURCES` | guide complet, puis guide France | URLs des guides, la première l'emporte pour une même chaîne |
| `XMLTVFR_PORT` | `8080` | Port HTTP dans le conteneur |
| `IPTVORG_SOURCES` | listes iptv-org France, Pluto, Rakuten, Samsung, Monaco | Listes à filtrer, séparées par des virgules, ou `off` |
| `IPTVORG_HOTES` | | Serveurs officiels à accepter en plus, séparés par des virgules |
| `IPTVORG_ENTREE` | `iptvorg` | Nom de l'entrée Tuliprox dans `iptvorg-failover.yml` |

## Développement

Python 3, bibliothèque standard uniquement.

```bash
python3 -m unittest discover -s tests -v
```

L'image est construite et publiée sur `ghcr.io` par GitHub Actions à chaque modification de `main` et chaque lundi. Elle est testée avant publication avec un vrai téléchargement de xmltvfr.fr.

Merci à [XML TV Fr](https://github.com/racacax/XML-TV-Fr), projet gratuit qui vit de dons.
