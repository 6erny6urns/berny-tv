# BERNY TV – Montréal / Québec

Playlist M3U gratuite pour Formuler Z10 / MYTVOnline 2 : chaînes locales prioritaires, français, anglais, espagnol, documentaires, concerts, sports et jeunesse.

## Mise en service

1. Créer un dépôt GitHub public **berny-tv** (aucun mot de passe, MAC, adresse personnelle ou jeton dans les fichiers).
2. Décompresser l'archive en conservant les répertoires, puis téléverser les fichiers à la racine, incluant le dossier caché `.github/workflows`. Si GitHub refuse l'envoi du workflow, créer ce fichier directement dans le dépôt. Activer Actions et les autorisations d'écriture du workflow au besoin.
3. Dans Actions, lancer **Actualiser BERNY TV**. L'exécution quotidienne est prévue à 11 h 23 UTC (heure locale variable selon la saison). Les exécutions planifiées ne sont pas garanties à la minute; GitHub peut les désactiver après inactivité.
4. Ouvrir `BERNY-TV.m3u` et copier son lien **Raw**. Dans le Z10 : MYTVOnline 2 → Connexions → Ajouter une playlist M3U → nom **BERNY TV** → coller ce lien.
5. Appuyer sur **Actualiser** lorsque la liste change. Les identifiants sont stables, mais la conservation des favoris dépend du lecteur.
6. Pour les chaînes locales géorestreintes, ajouter séparément `BERNY-TV-QUEBEC-TEST.m3u`, puis tester à Montréal. Ce fichier n'est pas une liste de chaînes validées.

## Contrôle à Montréal sur le Dell

Installer Python 3 et FFmpeg (ffprobe) depuis leurs sources officielles, vérifier `python --version` et `ffprobe -version`, puis :

```powershell
python build.py --local
```

Le résultat se trouve dans le dossier du projet. Utiliser le résultat local pour vérifier les chaînes régionales; le travail GitHub, effectué ailleurs, ne peut pas déterminer leur disponibilité chez toi. L'audit CSV indique les échecs, les absences et les flux détectés. Un test ffprobe réussi confirme la présence de vidéo décodable à l'instant du contrôle, sans garantir le contenu, les logos ou la lecture sur le Z10. Les flux peuvent varier selon le territoire, l'appareil et les droits.

## Choix et limites

- Sources : [iptv-org/iptv](https://github.com/iptv-org/iptv). Le fichier channels.json est une sélection restreinte de chaînes gratuites présumées officielles / FAST, et d'hôtes explicitement approuvés. Les liens communautaires ne constituent pas une preuve de licence. Retirer tout flux dont l'autorisation ou la disponibilité est douteuse. Aucun relais vidéo, aucun contournement de DRM ou de restrictions géographiques.
- Les logos et identifiants M3U viennent des listes sources. Les logos sont référencés par URL, pas réhébergés.
- La liste principale n'inclut que les chaînes dont ffprobe a détecté de la vidéo. En cas de zéro résultat, elle est conservée si elle existait, pour éviter d'écraser une liste utilisable; vérifier l'audit pour sa fraîcheur.
- Les entrées régionales sont isolées pour essai au Québec, même lorsque GitHub ne peut pas les tester. En mode local, les flux régionaux réussis sont intégrés à la liste principale.
- Pas d'EPG fourni à ce stade. Si tu disposes d'une source XMLTV autorisée avec les mêmes identifiants tvg-id, la passer dans la variable EPG_URL ou l'entrer séparément dans MYTVOnline.
- Les chaînes payantes et les flux provenant de serveurs opaques sont volontairement exclus. Les chaînes gratuites disponibles exclusivement via application officielle ne sont pas nécessairement utilisables en M3U.
- Pour élargir sans fouillis, ajouter dans channels.json un ID stable, le nom affiché, sa catégorie et l'hôte HTTPS autorisé. Le script actualise uniquement les chaînes sélectionnées, sans importer des milliers de flux.

La playlist facultative `BERNY-TV-TOUTES-TEST.m3u` contient toute la présélection, y compris les chaînes qui n'ont pas passé le contrôle distant. Elle est destinée uniquement aux essais depuis Montréal : ne pas confondre avec la liste validée.
