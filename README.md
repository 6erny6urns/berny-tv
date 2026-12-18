# FLUXORA World TV

![FLUXORA World TV](FLUXORA-logo.png)

Playlist M3U gratuite pour Formuler Z10 / MYTVOnline 2 : chaînes locales prioritaires, français, anglais, espagnol, documentaires, concerts, sports et jeunesse.


## Accès direct et nouveautés

- [Playlist principale](https://raw.githubusercontent.com/6erny6urns/berny-tv/main/BERNY-TV.m3u) : même adresse, nom technique conservé pour ne pas interrompre le Z10.
- [Favoris FLUXORA](https://raw.githubusercontent.com/6erny6urns/berny-tv/main/BERNY-TV-FAVORIS.m3u) : jusqu'à 25 chaînes prioritaires par langue (FR/EN/ES), avec ville ou zone éditoriale indiquée dans le nom.
- [Cinéma gratuit à la demande](CINEMA-GRATUIT.md) : annuaire des applications et catalogues officiels.

La liste principale présente le groupe unique 00 Favoris en tête, avec des raccourcis vers les chaînes également présentes dans leur catégorie. Les favoris sont choisis dans une présélection éditoriale (notoriété, diversité des régions, genres et disponibilité), non un classement mondial d'audience. Les flux temporairement en panne ne figurent pas dans ces groupes; le prochain contrôle utilise les candidats de remplacement, et les chaînes prioritaires réintègrent le groupe après validation. Les groupes M3U ne sont pas les étoiles/favoris natifs du lecteur; ceux-ci restent sous le contrôle de l'utilisateur. Les logos de chaînes et identifiants EPG existants sont conservés. Si la ville n'est pas pertinente ou connue, la région/pays de l'édition est indiqué. La version séparée ajoute cette région au nom visible.

## Organisation des groupes

- 00 Favoris
- 01 Québec
- 02 Canada
- 03 France
- 04 Francophonie mondiale
- 05 Monde anglophone
- 06 Monde hispanophone
- 07 Actualités
- 08 Cinéma et séries - Rakuten
- 08 Cinéma et séries - Roku
- 08 Cinéma et séries - Samsung TV Plus
- 08 Cinéma et séries - Sony One
- 08 Cinéma et séries - Xumo
- 08 Cinéma et séries - Vizio
- 08 Cinéma et séries - Plex
- 08 Cinéma et séries - Pluto TV
- 08 Cinéma et séries - Tubi
- 08 Cinéma et séries - Publica
- 08 Cinéma et séries - RTVE
- 08 Cinéma et séries - Autres sources
- 09 Sports
- 10 Documentaires et culture
- 11 Musique et concerts
- 12 Cuisine et voyages
- 13 Jeunesse
- 100 Chaînes à tester

Les groupes vides ne sont pas affichés. Les chaînes non confirmées au Canada sont regroupées sous 100 Chaînes à tester; les catégories internes restent conservées pour le générateur.

## Mise en service

1. Créer un dépôt GitHub public **berny-tv** (aucun mot de passe, MAC, adresse personnelle ou jeton dans les fichiers).
2. Décompresser l'archive en conservant les répertoires, puis téléverser les fichiers à la racine, incluant le dossier caché `.github/workflows`. Si GitHub refuse l'envoi du workflow, créer ce fichier directement dans le dépôt. Activer Actions et les autorisations d'écriture du workflow au besoin.
3. Dans Actions, lancer **Actualiser BERNY TV**. L'exécution quotidienne est prévue à 11 h 23 UTC (heure locale variable selon la saison). Les exécutions planifiées ne sont pas garanties à la minute; GitHub peut les désactiver après inactivité.
4. Ouvrir `BERNY-TV.m3u` et copier son lien **Raw**. Dans le Z10 : MYTVOnline 2 → Connexions → Ajouter une playlist M3U → nom **FLUXORA World TV** → coller ce lien.
5. Appuyer sur **Actualiser** lorsque la liste change. Les identifiants sont stables, mais la conservation des favoris dépend du lecteur.
6. Pour les chaînes locales géorestreintes, ajouter séparément `BERNY-TV-QUEBEC-TEST.m3u`, puis tester à Montréal. Ce fichier n'est pas une liste de chaînes validées.

## Contrôle à Montréal sur le Dell

Installer Python 3 et FFmpeg (ffprobe) depuis leurs sources officielles, vérifier `python --version` et `ffprobe -version`, puis :

```powershell
python build.py --local
```

Le résultat se trouve dans le dossier de sortie choisi. Utiliser le résultat local pour vérifier les chaînes régionales; le travail GitHub, effectué ailleurs, ne peut pas déterminer leur disponibilité chez toi. L'audit CSV indique les échecs, les absences et les flux détectés. Un test ffprobe réussi confirme la présence de vidéo décodable à l'instant du contrôle, sans garantir le contenu, les logos ou la lecture sur le Z10. Les flux peuvent varier selon le territoire, l'appareil et les droits.

## Choix et limites

- Sources : [iptv-org/iptv](https://github.com/iptv-org/iptv). Le fichier channels.json est une sélection restreinte de chaînes gratuites présumées officielles / FAST, et d'hôtes explicitement approuvés. Les liens communautaires ne constituent pas une preuve de licence. Retirer tout flux dont l'autorisation ou la disponibilité est douteuse. Aucun relais vidéo, aucun contournement de DRM ou de restrictions géographiques.
- Les logos et identifiants M3U viennent des listes sources. Les logos sont référencés par URL, pas réhébergés.
- La liste principale inclut les chaînes détectées par ffprobe, les chaînes confirmées localement et temporairement les anciennes chaînes en panne (deux contrôles). En cas de zéro résultat, elle est conservée si elle existait, pour éviter d'écraser une liste utilisable; vérifier l'audit pour sa fraîcheur.
- Les entrées régionales sont isolées pour essai au Québec, même lorsque GitHub ne peut pas les tester. En mode local, les flux régionaux réussis sont intégrés à la liste principale.
- Guide EPG partiel : voir la section EPG ci-dessous. Le guide n'est disponible que pour les identifiants correspondants.
- Les chaînes payantes et les flux provenant de serveurs opaques sont volontairement exclus. Les chaînes gratuites disponibles exclusivement via application officielle ne sont pas nécessairement utilisables en M3U.
- Pour élargir sans fouillis, ajouter dans channels.json un ID stable, le nom affiché, sa catégorie et l'hôte HTTPS autorisé. Le script enrichit également la sélection via des règles FAST restrictives.

La playlist facultative `BERNY-TV-TOUTES-TEST.m3u` contient toute la présélection, y compris les chaînes qui n'ont pas passé le contrôle distant. Elle est destinée uniquement aux essais depuis Montréal : ne pas confondre avec la liste validée.

## BERNY TV Optimum — évolution automatique

- La playlist principale conserve la sélection locale et internationale, et découvre chaque jour les chaînes des trois langues distribuées par des plateformes FAST identifiées (Amagi, Wurl, Ottera, Frequency, Stingray et Tubi).
- Les films, séries, musique, sports, documentaires et actualités sont classés dans des groupes stables. Les entrées adultes, religieuses, shopping, indéfinies, les flux signalés géobloqués sont exclus pour limiter le fouillis.
- Les nouvelles chaînes passent un test vidéo avant leur ajout. Les adresses alternatives provenant d'un hôte approuvé ou d'une plateforme FAST identifiée sont essayées (maximum six par chaîne).
- Une chaîne anciennement disponible est conservée pendant deux contrôles consécutifs infructueux, puis retirée au troisième. Les flux de nouveau disponibles dans les sources peuvent être réintégrés. L'audit indique l'origine et le nombre d'échecs.
- Une chaîne confirmée localement n'est pas réputée contrôlée quotidiennement depuis Montréal. Le test régional inclut également cette chaîne.
- Les sources communautaires et les tests distants ne garantissent ni les droits de diffusion ni la réception canadienne : aucun contournement ou abonnement détourné. Les logos et noms proviennent des sources; le guide XMLTV demeure facultatif et doit être autorisé et avoir les mêmes identifiants.
- La playlist principale conserve son URL; rafraîchir MYTVOnline pour la charger.
- Pour inspecter les candidates sans publier : `python build.py --plan`.

## BERNY TV Ultimate — résolution, guide et Montréal

- À chaque actualisation, six liens candidats au maximum sont testés par chaîne. Une réception locale récente prime, puis la résolution mesurée du premier flux vidéo détecté (hauteur, largeur) ; on conserve le flux précédent en cas d'égalité. Le lecteur peut choisir une autre qualité dans un manifeste adaptatif.
- Enrichissement automatique limité aux hôtes publics identifiés, notamment Trace, Publica, RTVE, Tubi, Samsung TV Plus, France 24 et Africa 24 ; aucun contournement de restrictions.
- Guide : `https://epg.kanya.io/us/guide.xml` est une source XMLTV publique communautaire. Le constructeur vérifie les identifiants et horaires futurs, ajoute le lien à la playlist si des correspondances sont trouvées, sans recopier le catalogue. La couverture est partielle ; consulter la colonne EPG vérifié. Dans MYTVOnline 2, renseigner également cette URL XML dans la connexion M3U si nécessaire.
- Depuis le Dell Windows, télécharger le ZIP du dépôt, l'extraire, installer Python 3 et FFmpeg depuis les sites officiels si absents puis double-cliquer `TESTER-MONTREAL.cmd`. Le test à six workers produit le dossier MONTREAL, sans toucher le dépôt GitHub.
- Transmettre seulement `MONTREAL/montreal-local.csv` à ChatGPT pour intégration au dépôt si souhaitée. Le fichier contient identifiants de chaînes, hash des URL, dates UTC, résultats et résolutions ; aucun identifiant d'appareil ni adresse IP. Le générateur reconnaît ce rapport à la racine (validité 14 jours) pour prioriser les flux réellement reçus localement. Aucun échec local ponctuel ne déclenche une exclusion permanente. L'exécution sur le Dell doit être lancée par l'utilisateur ; le serveur distant ne peut pas tester sa connexion à sa place.




## FLUXORA multisource — essai contrôlé

- Source M3U supplémentaire : https://www.tdtchannels.com/lists/tv.m3u8 (catalogue public). Les entrées sont reliées aux identifiants IPTV-org existants grâce à une sélection nom/hôte explicite dans channels.json.
- Les liens supplémentaires et les liens de secours répertoriés par TDTChannels sont testés avant publication. Les flux non confirmés restent uniquement dans le fichier facultatif de test. Aucun accès protégé, jeton temporaire, flux géobloqué signalé ou hôte inconnu n'est ajouté automatiquement.
- La source TDTChannels est facultative : une panne n'interrompt pas la collecte IPTV-org. Les anciens flux validés restent prioritaires, les nouvelles alternatives sont essayées en cas d'échec.
- Déploiement initial : une sélection de chaînes et d'alternatives en anglais, espagnol et français ; aucune promesse de réception au Canada. Les autres annuaires et services FAST sont des pistes de découverte, pas des sources M3U automatiquement intégrées.
- Le lien utilisateur reste inchangé. L'audit mentionne TDTChannels lorsque le flux provient de cette source.


## FLUXORA Discovery — nouvelle organisation

- Le groupe unique 00 Favoris contient jusqu’à 25 chaînes prioritaires par langue, en plus de leur catégorie d'origine (raccourcis, mêmes identifiants EPG). Le nombre d'entrées n'est donc pas le nombre de chaînes uniques. Certains lecteurs peuvent fusionner ces entrées.
- Les sections cinéma et séries sont fusionnées. 01 Québec et 02 Canada restent visibles si au moins une chaîne y est validée.
- Free-TV est consultée chaque jour en complément de TDTChannels et IPTV-org. Le rapprochement se fait par identifiants stables et hôtes déjà approuvés, pas par nom approximatif. Les candidats québécois et 6ter non validés figurent dans discovery-review.csv, sans liens non autorisés. Le 6ter de M6+ est restreint géographiquement ; pas de contournement.
- Six alternatives au maximum par chaîne, avec priorité à la réception et aux anciens flux fonctionnels, vérification ffprobe des pistes audio/vidéo, recours SD en cas d'échec. La présence de pistes ne prouve pas que tout le contenu est décodable ou visible à Montréal.
- Protection contre une baisse brutale : si la couverture chute de plus de 25 %, la publication est annulée et l'ancienne liste est conservée. Les contrôles GitHub ne simulent pas une connexion québécoise.
- Annuaire légal VOD : voir CINEMA-GRATUIT.md. Le moteur de découverte séparé consulte les films référencés par Wikidata et les fichiers Wikimedia Commons explicitement sous licence libre. Une playlist VOD n'est publiée que si plus de 50 films longs ont été vérifiés. Aucun lien d'application ni lien protégé n'est converti en faux flux vidéo.


## Bibliothèque par source
Un seul groupe 00 Favoris garde la sélection initiale (jusqu'à 25 par langue). Les sections 08 classent les flux existants selon le fournisseur identifiable dans leur adresse ou leur marque ; les autres restent dans Autres sources. Un nom Rakuten/Roku/Samsung indique une provenance technique, pas un abonnement ni un accès au catalogue officiel canadien. Les chaînes régionales non validées sont également accessibles dans Québec/Canada avec le suffixe À tester. Télé-Québec et CPAC font l'objet d'un contrôle du flux candidat public ; le direct de Télé-Québec est aussi disponible sur telequebec.tv, avec DRM sur certains contenus. Aucune garantie de lecture M3U. 6ter demeure non intégrée sans flux canadien autorisé.
