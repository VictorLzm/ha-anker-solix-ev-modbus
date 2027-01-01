# Anker SOLIX EV Charger (Modbus TCP) pour Home Assistant

*[English](README.md) · Français*

[![Downloads](https://img.shields.io/github/downloads/VictorLzm/ha-anker-solix-ev-modbus/total?label=downloads)](https://github.com/VictorLzm/ha-anker-solix-ev-modbus/releases) [![Latest release](https://img.shields.io/github/v/release/VictorLzm/ha-anker-solix-ev-modbus)](https://github.com/VictorLzm/ha-anker-solix-ev-modbus/releases/latest)

> 🧪 **BÊTA : version de test, encore en cours de validation. Des bugs sont possibles ; ne comptez pas dessus pour la sécurité.**
>
> ⚠️ **Projet non officiel, non affilié à Anker. Fourni gratuitement « en l'état », sans aucune garantie. Utilisation à vos risques.**
> Lisez [DISCLAIMER.md](DISCLAIMER.md) avant installation. Licence MIT ([LICENSE](LICENSE)).

Intégration locale pour la borne **Anker SOLIX V1 Smart EV Charger (A5191)**. Aucune ligne de YAML : on donne l'IP, c'est tout.

## Installation
1. Dans l'app Anker : borne > Réglages > Intégrations > activer **Modbus TCP**, noter l'IP.
   **Réglez aussi la limite d'intensité dans l'app Anker** à une valeur adaptée à votre installation : si Home Assistant s'arrête, la borne reprend ses propres réglages au bout de 120 s, et c'est cette limite qui s'applique.
<!-- ha-marketplace:exclude-start -->
2. Installer l'intégration :
   - **Home Assistant 2026.11 ou plus récent**, avec le Marketplace intégré : [![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     ou à la main : Paramètres > Marketplace > **Ajouter grâce à un lien** > coller `https://github.com/VictorLzm/ha-anker-solix-ev-modbus` > installer. Le Marketplace demande de connecter un compte GitHub pour l'ajouter, puis pour trouver ses mises à jour.
   - **Versions plus anciennes** (2025.9 à 2026.10), avec HACS : [![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     ou à la main : HACS > ⋮ > Dépôts personnalisés > ajouter `https://github.com/VictorLzm/ha-anker-solix-ev-modbus`, type *Intégration* > installer, puis redémarrer Home Assistant.
   - **Manuel** : copier `custom_components/anker_solix_ev` dans `config/custom_components/`, puis redémarrer Home Assistant.
<!-- ha-marketplace:exclude-end -->
3. [![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=anker_solix_ev)

   ou à la main : Paramètres > Appareils et services > Ajouter une intégration > **Anker SOLIX EV Charger** > saisir l'IP, puis choisir l'intensité maximale et accepter l'avertissement, choisir quoi journaliser, quand et combien de temps, et enfin quels téléphones prévenir (les valeurs par défaut conviennent).

La borne n'accepte que **2 clients Modbus** à la fois : retirez tout hub `modbus:` YAML qui pointe déjà sur elle.

**L'IP de la borne a changé ?** Ne supprimez pas l'intégration : refaites l'étape 3 avec la nouvelle IP. Home Assistant reconnaît la borne, enregistre la nouvelle adresse et garde vos réglages. Pour l'éviter, réservez une IP fixe à la borne dans votre box.

## Ce que vous obtenez
- Capteurs : statut, puissance, intensité, tension, énergie et durée de session, énergie totale chargée (à ajouter au tableau de bord Énergie, comme appareil), puissance max configurée, puissance max atteinte pendant la session, température, échange borne-voiture (signal pilote), voiture branchée ou non (pas encore vérifié avec une vraie voiture), taille du journal.
- Contrôle : curseur **Intensité max de charge** en A, l'unité de la borne (de 6 A jusqu'à la limite choisie), lié au champ **Puissance max de charge (équivalent)** en kW : modifier l'un fait bouger l'autre (les kW sont arrondis vers le bas à l'ampère entier). Interrupteur **Recharge** (démarrer / arrêter) ; il reste allumé quand la voiture met la charge en pause.
- **Intensité maximale choisie par l'utilisateur** à l'installation (et dans les options), avec un **avertissement de sécurité à accepter** : l'intensité doit être adaptée à l'installation électrique (câble, disjoncteur, différentiel, abonnement) et l'utilisateur en est seul responsable. Augmenter la limite redemande l'acceptation ; la baisser, non. Chaque acceptation (date, version des conditions, limite choisie, limite déclarée dans l'app Anker) est conservée dans un historique, dans la configuration de Home Assistant.
- La borne n'est jamais laissée au-dessus de cette limite, même quand elle se remet seule à pleine puissance après une perte de communication. Une valeur plus basse réglée au curseur n'est pas retenue après une telle perte : pour un plafond durable, baissez la limite dans les options.
- Le capteur « puissance max configurée » est indicatif : consigne × 230 V × phases (monophasé : 16 A ≈ 3,7 kW, 32 A ≈ 7,4 kW).
- Événement `anker_solix_ev_session` (`type: session_start | session_end`) pour vos automatisations.
- **Notifications sur le téléphone** (facultatif, à l'installation ou dans Configurer) : charge terminée, borne en erreur, autre borne à la même IP. Vous choisissez les appareils et les alertes ; rien n'est envoyé tant qu'aucun appareil n'est choisi. Le nom, l'emplacement et l'adresse IP de la borne n'y figurent que si vous l'autorisez. Il faut l'application Home Assistant et Home Assistant 2026.5 ou plus récent ; les messages peuvent passer par les serveurs de notification de Google ou d'Apple.
- **Télécharger les diagnostics** (page de l'appareil, menu ⋮) : réglages et dernière lecture dans un fichier à joindre à un signalement de bug ; l'adresse IP, le numéro de série et les téléphones choisis sont masqués.

## Journal
Réglé à l'installation, puis dans **Configurer > Journal**. Pour l'ouvrir : bouton **Lien de téléchargement du journal** de l'appareil, qui affiche une notification (cloche 🔔 en bas à gauche) avec un lien de téléchargement (CSV) valable une heure.

- Données au choix, écrites dans `config/anker_solix_ev/<numéro de série>.csv` (séparateur `;`).
- Toutes les X minutes / heures / jours, et/ou à heures fixes (`08:00, 13:00, 20:00`), et/ou au début et à la fin de chaque charge. Le compte « toutes les X » repart de zéro quand Home Assistant redémarre : pour une ligne par jour ou moins, utilisez les heures fixes.
- Conservation X jours / semaines / années, ou `0` = depuis la création.
- Langue du journal : anglais, français ou espagnol (en-têtes, événements, statuts ; virgule décimale en français et en espagnol, pour Excel).
- En bas des réglages du journal, une **estimation de la taille** : lignes par jour, taille maximale avec la conservation choisie, ou Mo par an quand tout est gardé, et jours avant l'alerte. Elle se met à jour en direct à chaque changement, avant d'enregistrer.
- Au-delà de N Mo (20 Mo par défaut), une **réparation** apparaît dans Paramètres > Corrections : télécharger une copie, puis relever le seuil ou raccourcir la conservation en quelques clics. Un capteur « Taille du journal » est là pour vos propres alertes.
- Si vous changez la liste des données ou la langue, l'ancien fichier est conservé sous un autre nom, sans limite de durée : supprimez-le à la main dans `config/anker_solix_ev`.
- Si le journal ne peut pas être écrit (disque plein par exemple), une notification apparaît dans Home Assistant. La charge continue.

## Registres
Basé sur le protocole Anker V1.0.0, gains corrigés sur matériel réel (intensité ×10, températures ×10, consigne 21001 en 0,1 A). Testé uniquement sur une A5191 en **monophasé**, firmware 1.0.6. **Le triphasé n'a pas été testé** : les valeurs et les conversions en kW peuvent y être fausses. Les retours sont bienvenus.

**Uniquement le Modbus.** L'intégration se contente d'utiliser l'interface Modbus TCP qu'Anker fournit et documente pour sa borne : elle lit ses registres et n'écrit que les réglages qu'Anker expose à cet effet (marche/arrêt, intensité maximale). Pas de cloud, pas de modification du micrologiciel, pas de fonction cachée.

## Tests
`python tests/test_anker.py` (avec un Python où Home Assistant est installé).

Pour essayer l'intégration sans vraie borne : `python tests/fake_charger.py`, puis ajoutez-la dans Home Assistant avec l'IP `127.0.0.1` et le port `5020`. Tapez `start`, `amps 32`, `refuse`… pour la piloter.

## Avertissement légal
Projet libre, gratuit, bénévole et non commercial, sans lien avec Anker Innovations ni approbation de sa part ; « Anker » et « SOLIX » sont des marques de leurs titulaires. Logiciel fourni « en l'état », sans garantie ; dans les limites permises par la loi, les auteurs ne sont pas responsables des dommages liés à son utilisation. Le réglage de puissance relève de la seule responsabilité de l'utilisateur et ne remplace pas les protections électriques. Non destiné aux bornes ouvertes au public ni à un usage professionnel. Conditions complètes (FR / EN) : [DISCLAIMER.md](DISCLAIMER.md).

<details>
<summary>Conditions d'utilisation complètes (version 2027-01-01)</summary>

*Copie de [DISCLAIMER.md](DISCLAIMER.md), qui fait foi.*

En installant, en configurant ou en utilisant cette intégration, vous déclarez avoir lu, compris et accepté les présentes conditions. Si vous ne les acceptez pas, ne l'installez pas et ne l'utilisez pas. Lors de l'installation, l'intégration vous demande d'accepter expressément ces conditions et enregistre chaque acceptation (date, version des conditions, limite choisie, limite déclarée dans l'app Anker) dans votre configuration Home Assistant.

#### 1. Nature du projet
1.1. Cette intégration est un **logiciel libre**, publié sous licence MIT (fichier `LICENSE`), développé par des contributeurs bénévoles agissant **à titre non professionnel** et **en dehors de toute activité commerciale**.
1.2. Elle est mise à disposition **à titre entièrement gratuit**. Elle n'est pas vendue. Aucun service payant, aucun support contractuel et aucune maintenance ne sont proposés. Aucune donnée personnelle n'est collectée en contrepartie.
1.3. Les auteurs n'ont aucune obligation de correction, de mise à jour ou de réponse.

#### 2. Absence d'affiliation et marques
2.1. Ce projet est **indépendant**. Il n'est ni affilié à Anker Innovations Limited ou à ses filiales, ni approuvé, parrainé ou soutenu par elles.
2.2. « Anker » et « SOLIX » sont des marques de leurs titulaires respectifs. Elles sont citées uniquement pour indiquer la compatibilité du logiciel avec un produit, sans aucune revendication de droits.
2.3. L'intégration utilise exclusivement l'interface **Modbus TCP que le fabricant met à disposition** et qu'il demande d'activer dans son application. Elle se limite à lire les registres de cette interface et à écrire les seuls réglages que le fabricant expose à cet effet (marche/arrêt, intensité maximale). Elle ne modifie pas le micrologiciel, ne passe par aucun service en ligne et ne contourne aucune mesure de protection. Elle n'inclut ni ne redistribue aucun document du fabricant.

#### 3. Information sur les risques
Vous êtes informé que cette intégration envoie des commandes à un **équipement électrique de forte puissance**, notamment le démarrage, l'arrêt et le réglage de l'intensité de charge. Un réglage inadapté, une erreur logicielle, une adresse de registre erronée ou une modification du micrologiciel par le fabricant peuvent notamment provoquer :
- une surcharge, un échauffement des câbles et un risque d'incendie ;
- le déclenchement des protections ou une coupure de courant ;
- une charge interrompue, absente ou différente de celle attendue ;
- une surconsommation ou un surcoût d'électricité ;
- des mesures ou des journaux inexacts ou incomplets.

Le logiciel est en **version bêta** : il est encore en cours de test et peut contenir des erreurs. Il n'a été testé que sur une borne A5191 en **monophasé** ; son fonctionnement en **triphasé n'a pas été vérifié**.

Les adresses de registres utilisées proviennent de travaux communautaires et d'observations. Elles n'ont pas été validées par le fabricant.

#### 4. Absence de garantie
Dans toute la mesure permise par la loi applicable, le logiciel est fourni **« en l'état »**, sans aucune garantie, expresse ou implicite, notamment de fonctionnement, d'absence d'erreur, d'exactitude des mesures, de compatibilité, de disponibilité ou d'adéquation à un usage particulier.

#### 5. Responsabilités de l'utilisateur
5.1. Vous êtes seul responsable :
- du **choix de la puissance et de l'intensité de charge**, qui doivent être adaptées à votre installation (section des câbles, disjoncteur dédié, dispositif différentiel adapté, puissance souscrite) ;
- de la **conformité de votre installation** aux normes et réglementations en vigueur (en France notamment la norme NF C 15-100) et de sa vérification par un **électricien qualifié** ;
- de la surveillance de la charge, de votre véhicule et de votre installation ;
- des automatisations, scripts et réglages que vous créez ;
- de la conservation et de la sécurité des journaux enregistrés sur votre serveur.

5.2. **Plus l'intensité choisie est basse, plus la marge de sécurité est grande** (les câbles et les protections s'échauffent moins) **et plus la charge est lente** ; plus elle est haute, plus la charge est rapide, mais plus l'installation est sollicitée. Repères en monophasé 230 V : 10 A ≈ 2,3 kW, 16 A ≈ 3,7 kW, 32 A ≈ 7,4 kW. En cas de doute, choisissez une valeur basse. Une valeur basse ne rend toutefois pas sûre une installation non conforme ou défectueuse. Baisser la limite ne demande pas de nouvelle acceptation ; l'augmenter, oui.

#### 6. Usages exclus
Cette intégration n'est pas conçue pour, et ne doit pas être utilisée dans :
- les **points de recharge ouverts au public** ou exploités dans un cadre professionnel ou commercial ;
- les installations collectives (par exemple en copropriété) sans l'accord du gestionnaire et des personnes concernées ;
- toute situation où une défaillance du logiciel pourrait mettre en danger des personnes.

#### 7. Ce n'est pas un dispositif de sécurité
Le plafond de puissance est une **aide logicielle**. Il peut être contourné ou rester sans effet, par exemple en cas de modification depuis l'application du fabricant, de perte de communication, de panne de Home Assistant ou de mise à jour de la borne. Il **ne remplace en aucun cas** les protections électriques de votre installation, qui doivent à elles seules garantir la sécurité.

En particulier, si la borne ne reçoit plus de requête Modbus pendant le délai réglé (120 secondes par défaut), elle **reprend ses propres réglages**, qui peuvent aller jusqu'à sa puissance maximale. Il vous appartient donc de **régler également la limite d'intensité dans l'application du fabricant** (ou par l'installateur), à une valeur adaptée à votre installation : c'est cette limite qui reste active lorsque Home Assistant est arrêté, en panne ou déconnecté.

#### 8. Limitation de responsabilité
8.1. Compte tenu du caractère gratuit, bénévole et non professionnel du projet, et dans toute la mesure permise par la loi applicable, les auteurs et contributeurs ne pourront être tenus responsables d'aucun dommage, direct ou indirect, matériel ou immatériel, résultant de l'installation, de l'utilisation ou de l'impossibilité d'utiliser l'intégration. Cela vise notamment les dommages à la borne, au véhicule, à l'installation électrique ou aux biens, l'incendie, la perte de données, le surcoût d'électricité et la perte de garantie du fabricant.
8.2. **Cette limitation ne s'applique pas** lorsque la loi interdit de l'appliquer, notamment en cas de faute lourde ou intentionnelle, pour les dommages corporels causés par une faute, ni aux régimes de responsabilité d'ordre public qui seraient applicables.
8.3. Rien dans les présentes conditions ne prive l'utilisateur des droits impératifs que lui confère la loi de son pays de résidence. Lorsque certaines exclusions ou limitations ne sont pas autorisées, elles s'appliquent dans la seule mesure permise.
8.4. Vous reconnaissez que les auteurs n'auraient pas mis le logiciel gratuitement à disposition sans ces exclusions et limitations, qui reflètent une répartition équilibrée des risques.

#### 9. Garantie du fabricant
L'utilisation d'un logiciel tiers et l'activation de Modbus TCP peuvent avoir des conséquences sur la garantie ou le support du fabricant. Il vous appartient de vous renseigner auprès de celui-ci avant toute utilisation.

#### 10. Données personnelles
L'intégration fonctionne uniquement sur votre réseau local. Elle n'envoie **aucune donnée** aux auteurs ni à un tiers. Exception : si vous choisissez des appareils à prévenir, les notifications passent par l'application Home Assistant et peuvent transiter par internet et par les serveurs de notification de Google ou d'Apple. Cette fonction est désactivée par défaut. Les auteurs ne réalisent aucun traitement de vos données personnelles. Les journaux sont stockés exclusivement sur votre serveur Home Assistant, sous votre seule responsabilité.

#### 11. Versions modifiées
Toute version modifiée, adaptée ou redistribuée par un tiers relève de la seule responsabilité de ce tiers.

#### 12. Divisibilité
Si une stipulation des présentes conditions était déclarée nulle ou inapplicable, elle serait réputée non écrite, ou réduite à la portée maximale autorisée, sans affecter la validité des autres stipulations.

</details>

## Crédits
Les adresses des registres Modbus ont été recoupées avec les projets communautaires [ha-anker-solix-v1-modbus](https://github.com/ChristophGoth/ha-anker-solix-v1-modbus) et [homeassistant-anker-solix-ev](https://github.com/blasteffect/homeassistant-anker-solix-ev), puis vérifiées sur une vraie borne. Aucun code de ces projets n'est repris. Le document de protocole d'Anker n'est pas redistribué. L'icône (`brand/`) est un dessin original fait pour ce projet, sous la même licence MIT ; elle n'utilise aucun logo de fabricant.
