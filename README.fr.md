# Anker SOLIX EV Charger (Modbus TCP) pour Home Assistant

*[English](README.md) · Français*

> 🧪 **BÊTA : version de test, encore en cours de validation. Des bugs sont possibles ; ne comptez pas dessus pour la sécurité.**
>
> ⚠️ **Projet non officiel, non affilié à Anker. Fourni gratuitement « en l'état », sans aucune garantie. Utilisation à vos risques.**
> Lisez [DISCLAIMER.md](DISCLAIMER.md) avant installation. Licence MIT ([LICENSE](LICENSE)).

Intégration locale pour la borne **Anker SOLIX V1 Smart EV Charger (A5191)**. Aucune ligne de YAML : on donne l'IP, c'est tout.

## Installation
1. Dans l'app Anker : borne > Réglages > Intégrations > activer **Modbus TCP**, noter l'IP.
   **Réglez aussi la limite d'intensité dans l'app Anker** à une valeur adaptée à votre installation : si Home Assistant s'arrête, la borne reprend ses propres réglages au bout de 120 s, et c'est cette limite qui s'applique.
2. Installer l'intégration :
   - **HACS** : [![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     ou à la main : HACS > ⋮ > Dépôts personnalisés > ajouter `https://github.com/VictorLzm/ha-anker-solix-ev-modbus`, type *Intégration* > installer, puis redémarrer Home Assistant.
   - **Manuel** : copier `custom_components/anker_solix_ev` dans `config/custom_components/`, puis redémarrer Home Assistant.
3. [![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=anker_solix_ev)

   ou à la main : Paramètres > Appareils et services > Ajouter une intégration > **Anker SOLIX EV Charger** > saisir l'IP, puis choisir l'intensité maximale et accepter l'avertissement, et enfin choisir quoi journaliser, quand et combien de temps (les valeurs par défaut conviennent).

La borne n'accepte que **2 clients Modbus** à la fois : retirez tout hub `modbus:` YAML qui pointe déjà sur elle.

## Ce que vous obtenez
- Capteurs : statut, puissance, intensité, tension, énergie et durée de session, puissance max configurée, puissance max atteinte pendant la session, température, signal CP, taille du journal.
- Contrôle : curseur **Intensité max de charge** en A, l'unité de la borne (de 6 A jusqu'à la limite choisie), lié au champ **Puissance max de charge (équivalent)** en kW : modifier l'un fait bouger l'autre (les kW sont arrondis vers le bas à l'ampère entier). Interrupteur **Recharge** (démarrer / arrêter).
- **Intensité maximale choisie par l'utilisateur** à l'installation (et dans les options), avec un **avertissement de sécurité à accepter** : l'intensité doit être adaptée à l'installation électrique (câble, disjoncteur, différentiel, abonnement) et l'utilisateur en est seul responsable. Augmenter la limite redemande l'acceptation ; la baisser, non. Chaque acceptation (date, version des conditions, limite choisie) est conservée dans un historique, dans la configuration de Home Assistant.
- La borne n'est jamais laissée au-dessus de cette limite, même quand elle se remet seule à pleine puissance après une perte de communication.
- Le capteur « puissance max configurée » est indicatif : consigne × 230 V × phases (monophasé : 16 A ≈ 3,7 kW, 32 A ≈ 7,4 kW).
- Événement `anker_solix_ev_session` (`type: session_start | session_end`) pour vos automatisations.

## Journal
Réglé à l'installation, puis dans **Configurer > Journal**. Pour l'ouvrir : bouton **Ouvrir le journal** de l'appareil, qui affiche une notification avec un lien de téléchargement (CSV) valable une heure.

- Données au choix, écrites dans `config/anker_solix_ev/<numéro de série>.csv` (séparateur `;`).
- Toutes les X minutes / heures / jours, et/ou à heures fixes (`08:00, 13:00, 20:00`), et/ou au début et à la fin de chaque charge.
- Conservation X jours / semaines / années, ou `0` = depuis la création.
- Langue du journal : anglais, français ou espagnol (en-têtes, événements, statuts ; virgule décimale en français et en espagnol, pour Excel).
- En bas des réglages du journal, une **estimation de la taille** : lignes par jour, taille maximale avec la conservation choisie, ou Mo par an quand tout est gardé, et jours avant l'alerte. Pour la recalculer après un changement, cochez « Recalculer seulement l'estimation » puis « Valider » : rien n'est enregistré tant que la case est cochée.
- Au-delà de N Mo (20 Mo par défaut), une **réparation** apparaît dans Paramètres > Corrections : télécharger une copie, puis relever le seuil ou raccourcir la conservation en quelques clics. Un capteur « Taille du journal » est là pour vos propres alertes.
- Si vous changez la liste des données, l'ancien fichier est conservé sous un autre nom.

## Registres
Basé sur le protocole Anker V1.0.0, gains corrigés sur matériel réel (intensité ×10, températures ×10, consigne 21001 en 0,1 A). Testé uniquement sur une A5191 en **monophasé**, firmware 1.0.6. **Le triphasé n'a pas été testé** : les valeurs et les conversions en kW peuvent y être fausses. Les retours sont bienvenus.

**Uniquement le Modbus.** L'intégration se contente d'utiliser l'interface Modbus TCP qu'Anker fournit et documente pour sa borne : elle lit ses registres et n'écrit que les réglages qu'Anker expose à cet effet (marche/arrêt, intensité maximale). Pas de cloud, pas de modification du micrologiciel, pas de fonction cachée.

## Tests
`python tests/test_anker.py` (avec un Python où Home Assistant est installé).

## Avertissement légal
Projet libre, gratuit, bénévole et non commercial, sans lien avec Anker Innovations ni approbation de sa part ; « Anker » et « SOLIX » sont des marques de leurs titulaires. Logiciel fourni « en l'état », sans garantie ; dans les limites permises par la loi, les auteurs ne sont pas responsables des dommages liés à son utilisation. Le réglage de puissance relève de la seule responsabilité de l'utilisateur et ne remplace pas les protections électriques. Non destiné aux bornes ouvertes au public ni à un usage professionnel. Conditions complètes (FR / EN) : [DISCLAIMER.md](DISCLAIMER.md).

## Crédits
Les adresses des registres Modbus ont été recoupées avec les projets communautaires [ha-anker-solix-v1-modbus](https://github.com/ChristophGoth/ha-anker-solix-v1-modbus) et [homeassistant-anker-solix-ev](https://github.com/blasteffect/homeassistant-anker-solix-ev), puis vérifiées sur une vraie borne. Aucun code de ces projets n'est repris. Le document de protocole d'Anker n'est pas redistribué. L'icône (`brand/`) est un dessin original fait pour ce projet, sous la même licence MIT ; elle n'utilise aucun logo de fabricant.
