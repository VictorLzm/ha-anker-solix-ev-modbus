# Conditions d'utilisation et avertissement / Terms of use and disclaimer

Version des conditions / Terms version: **2027-01-01**

*English version below. Les deux versions ont la même valeur ; pour les utilisateurs résidant en France, la version française prévaut. / Both versions are equally valid; for users residing in France, the French version prevails.*

---

## Français

En installant, en configurant ou en utilisant cette intégration, vous déclarez avoir lu, compris et accepté les présentes conditions. Si vous ne les acceptez pas, ne l'installez pas et ne l'utilisez pas. Lors de l'installation, l'intégration vous demande d'accepter expressément ces conditions et enregistre chaque acceptation (date, version des conditions, limite choisie, limite déclarée dans l'app Anker) dans votre configuration Home Assistant.

### 1. Nature du projet
1.1. Cette intégration est un **logiciel libre**, publié sous licence MIT (fichier `LICENSE`), développé par des contributeurs bénévoles agissant **à titre non professionnel** et **en dehors de toute activité commerciale**.
1.2. Elle est mise à disposition **à titre entièrement gratuit**. Elle n'est pas vendue. Aucun service payant, aucun support contractuel et aucune maintenance ne sont proposés. Aucune donnée personnelle n'est collectée en contrepartie.
1.3. Les auteurs n'ont aucune obligation de correction, de mise à jour ou de réponse.

### 2. Absence d'affiliation et marques
2.1. Ce projet est **indépendant**. Il n'est ni affilié à Anker Innovations Limited ou à ses filiales, ni approuvé, parrainé ou soutenu par elles.
2.2. « Anker » et « SOLIX » sont des marques de leurs titulaires respectifs. Elles sont citées uniquement pour indiquer la compatibilité du logiciel avec un produit, sans aucune revendication de droits.
2.3. L'intégration utilise exclusivement l'interface **Modbus TCP que le fabricant met à disposition** et qu'il demande d'activer dans son application. Elle se limite à lire les registres de cette interface et à écrire les seuls réglages que le fabricant expose à cet effet (marche/arrêt, intensité maximale). Elle ne modifie pas le micrologiciel, ne passe par aucun service en ligne et ne contourne aucune mesure de protection. Elle n'inclut ni ne redistribue aucun document du fabricant.

### 3. Information sur les risques
Vous êtes informé que cette intégration envoie des commandes à un **équipement électrique de forte puissance**, notamment le démarrage, l'arrêt et le réglage de l'intensité de charge. Un réglage inadapté, une erreur logicielle, une adresse de registre erronée ou une modification du micrologiciel par le fabricant peuvent notamment provoquer :
- une surcharge, un échauffement des câbles et un risque d'incendie ;
- le déclenchement des protections ou une coupure de courant ;
- une charge interrompue, absente ou différente de celle attendue ;
- une surconsommation ou un surcoût d'électricité ;
- des mesures ou des journaux inexacts ou incomplets.

Le logiciel est en **version bêta** : il est encore en cours de test et peut contenir des erreurs. Il n'a été testé que sur une borne A5191 en **monophasé** ; son fonctionnement en **triphasé n'a pas été vérifié**.

Les adresses de registres utilisées proviennent de travaux communautaires et d'observations. Elles n'ont pas été validées par le fabricant.

### 4. Absence de garantie
Dans toute la mesure permise par la loi applicable, le logiciel est fourni **« en l'état »**, sans aucune garantie, expresse ou implicite, notamment de fonctionnement, d'absence d'erreur, d'exactitude des mesures, de compatibilité, de disponibilité ou d'adéquation à un usage particulier.

### 5. Responsabilités de l'utilisateur
5.1. Vous êtes seul responsable :
- du **choix de la puissance et de l'intensité de charge**, qui doivent être adaptées à votre installation (section des câbles, disjoncteur dédié, dispositif différentiel adapté, puissance souscrite) ;
- de la **conformité de votre installation** aux normes et réglementations en vigueur (en France notamment la norme NF C 15-100) et de sa vérification par un **électricien qualifié** ;
- de la surveillance de la charge, de votre véhicule et de votre installation ;
- des automatisations, scripts et réglages que vous créez ;
- de la conservation et de la sécurité des journaux enregistrés sur votre serveur.

5.2. **Plus l'intensité choisie est basse, plus la marge de sécurité est grande** (les câbles et les protections s'échauffent moins) **et plus la charge est lente** ; plus elle est haute, plus la charge est rapide, mais plus l'installation est sollicitée. Repères en monophasé 230 V : 10 A ≈ 2,3 kW, 16 A ≈ 3,7 kW, 32 A ≈ 7,4 kW. En cas de doute, choisissez une valeur basse. Une valeur basse ne rend toutefois pas sûre une installation non conforme ou défectueuse. Baisser la limite ne demande pas de nouvelle acceptation ; l'augmenter, oui.

### 6. Usages exclus
Cette intégration n'est pas conçue pour, et ne doit pas être utilisée dans :
- les **points de recharge ouverts au public** ou exploités dans un cadre professionnel ou commercial ;
- les installations collectives (par exemple en copropriété) sans l'accord du gestionnaire et des personnes concernées ;
- toute situation où une défaillance du logiciel pourrait mettre en danger des personnes.

### 7. Ce n'est pas un dispositif de sécurité
Le plafond de puissance est une **aide logicielle**. Il peut être contourné ou rester sans effet, par exemple en cas de modification depuis l'application du fabricant, de perte de communication, de panne de Home Assistant ou de mise à jour de la borne. Il **ne remplace en aucun cas** les protections électriques de votre installation, qui doivent à elles seules garantir la sécurité.

En particulier, si la borne ne reçoit plus de requête Modbus pendant le délai réglé (120 secondes par défaut), elle **reprend ses propres réglages**, qui peuvent aller jusqu'à sa puissance maximale. Il vous appartient donc de **régler également la limite d'intensité dans l'application du fabricant** (ou par l'installateur), à une valeur adaptée à votre installation : c'est cette limite qui reste active lorsque Home Assistant est arrêté, en panne ou déconnecté.

### 8. Limitation de responsabilité
8.1. Compte tenu du caractère gratuit, bénévole et non professionnel du projet, et dans toute la mesure permise par la loi applicable, les auteurs et contributeurs ne pourront être tenus responsables d'aucun dommage, direct ou indirect, matériel ou immatériel, résultant de l'installation, de l'utilisation ou de l'impossibilité d'utiliser l'intégration. Cela vise notamment les dommages à la borne, au véhicule, à l'installation électrique ou aux biens, l'incendie, la perte de données, le surcoût d'électricité et la perte de garantie du fabricant.
8.2. **Cette limitation ne s'applique pas** lorsque la loi interdit de l'appliquer, notamment en cas de faute lourde ou intentionnelle, pour les dommages corporels causés par une faute, ni aux régimes de responsabilité d'ordre public qui seraient applicables.
8.3. Rien dans les présentes conditions ne prive l'utilisateur des droits impératifs que lui confère la loi de son pays de résidence. Lorsque certaines exclusions ou limitations ne sont pas autorisées, elles s'appliquent dans la seule mesure permise.
8.4. Vous reconnaissez que les auteurs n'auraient pas mis le logiciel gratuitement à disposition sans ces exclusions et limitations, qui reflètent une répartition équilibrée des risques.

### 9. Garantie du fabricant
L'utilisation d'un logiciel tiers et l'activation de Modbus TCP peuvent avoir des conséquences sur la garantie ou le support du fabricant. Il vous appartient de vous renseigner auprès de celui-ci avant toute utilisation.

### 10. Données personnelles
L'intégration fonctionne uniquement sur votre réseau local. Elle n'envoie **aucune donnée** aux auteurs ni à un tiers. Exception : si vous choisissez des appareils à prévenir, les notifications passent par l'application Home Assistant et peuvent transiter par internet et par les serveurs de notification de Google ou d'Apple. Cette fonction est désactivée par défaut. Les auteurs ne réalisent aucun traitement de vos données personnelles. Les journaux sont stockés exclusivement sur votre serveur Home Assistant, sous votre seule responsabilité.

### 11. Versions modifiées
Toute version modifiée, adaptée ou redistribuée par un tiers relève de la seule responsabilité de ce tiers.

### 12. Divisibilité
Si une stipulation des présentes conditions était déclarée nulle ou inapplicable, elle serait réputée non écrite, ou réduite à la portée maximale autorisée, sans affecter la validité des autres stipulations.

---

## English

By installing, configuring or using this integration, you confirm that you have read, understood and accepted these terms. If you do not accept them, do not install or use it. During setup, the integration asks you to accept these terms explicitly and records each acceptance (date, terms version, chosen limit, limit stated for the Anker app) in your Home Assistant configuration.

### 1. Nature of the project
1.1. This integration is **free and open-source software**, released under the MIT license (`LICENSE` file), developed by volunteer contributors acting **in a non-professional capacity** and **outside the course of any commercial activity**.
1.2. It is made available **entirely free of charge**. It is not sold. No paid service, contractual support or maintenance is offered. No personal data is collected in return.
1.3. The authors have no obligation to fix, update or respond.

### 2. No affiliation; trademarks
2.1. This project is **independent**. It is not affiliated with, endorsed, sponsored or supported by Anker Innovations Limited or its subsidiaries.
2.2. "Anker" and "SOLIX" are trademarks of their respective owners, mentioned solely to state compatibility, with no claim of rights.
2.3. The integration only uses the **Modbus TCP interface that the manufacturer provides** and asks users to enable in its app. It only reads that interface's registers and writes only the settings the manufacturer exposes for that purpose (start/stop, maximum current). It does not modify the firmware, uses no online service and circumvents no protection measure. It neither includes nor redistributes any manufacturer document.

### 3. Risk information
You are informed that this integration sends commands to **high-power electrical equipment**, including start, stop and charging-current settings. An unsuitable setting, a software error, a wrong register address or a firmware change by the manufacturer may in particular cause:
- overload, cable overheating and a risk of fire;
- tripped protection devices or power outages;
- a charge that is interrupted, missing or different from what you expect;
- excess electricity consumption or cost;
- inaccurate or incomplete measurements or logs.

The software is in **beta**: it is still being tested and may contain errors. It has only been tested on a **single-phase** A5191 charger; **three-phase operation has not been verified**.

The register addresses used come from community work and observation. They have not been validated by the manufacturer.

### 4. No warranty
TO THE FULLEST EXTENT PERMITTED BY APPLICABLE LAW, THE SOFTWARE IS PROVIDED **"AS IS" AND "AS AVAILABLE"**, WITHOUT WARRANTY OF ANY KIND, EXPRESS, IMPLIED OR STATUTORY, INCLUDING ANY IMPLIED WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, NON-INFRINGEMENT, ACCURACY, AVAILABILITY OR ERROR-FREE OPERATION. THE ENTIRE RISK AS TO THE QUALITY AND PERFORMANCE OF THE SOFTWARE IS WITH YOU.

### 5. User responsibilities
5.1. You alone are responsible for:
- the **charging power and current you choose**, which must suit your installation (cable cross-section, dedicated circuit breaker, suitable residual-current device, contracted power);
- the **compliance of your installation** with applicable codes and regulations, and its inspection by a **qualified electrician**;
- supervising the charge, your vehicle and your installation;
- the automations, scripts and settings you create;
- keeping and securing the logs stored on your server.

5.2. **The lower the current you choose, the wider the safety margin** (cables and protective devices heat up less) **and the slower the charge**; the higher it is, the faster the charge, but the more the installation is stressed. Single-phase 230 V guide: 10 A ≈ 2.3 kW, 16 A ≈ 3.7 kW, 32 A ≈ 7.4 kW. When in doubt, choose a low value. A low value does not, however, make a non-compliant or faulty installation safe. Lowering the limit does not require a new acceptance; raising it does.

### 6. Excluded uses
This integration is not designed for, and must not be used in:
- **publicly accessible charging points** or charging points operated professionally or commercially;
- shared installations (for example in co-owned buildings) without the agreement of the manager and the people concerned;
- any situation where a software failure could endanger people.

### 7. Not a safety device
The power limit is a **software aid**. It may be bypassed or have no effect, for example after a change made in the manufacturer's app, a loss of communication, a Home Assistant failure or a charger update. It **never replaces** the electrical protection of your installation, which alone must ensure safety.

In particular, if the charger receives no Modbus request for the configured timeout (120 seconds by default), it **reverts to its own settings**, which may go up to its maximum power. You must therefore **also set the current limit in the manufacturer's app** (or have your installer do it) to a value suited to your installation: that limit stays active when Home Assistant is stopped, failing or disconnected.

### 8. Limitation of liability
8.1. Given the free, volunteer and non-professional nature of the project, and to the fullest extent permitted by applicable law, the authors and contributors shall not be liable for any damage, direct or indirect, material or immaterial, arising from installing, using or being unable to use the integration. This includes in particular damage to the charger, vehicle, electrical installation or property, fire, data loss, excess electricity cost and loss of the manufacturer's warranty.
8.2. **This limitation does not apply** where the law forbids it, in particular in case of gross negligence or wilful misconduct, to personal injury caused by fault, or to any mandatory liability regime that may apply.
8.3. Nothing in these terms deprives users of the mandatory rights granted to them by the law of their country of residence. Some jurisdictions do not allow the exclusion of implied warranties or the limitation of certain damages; in those jurisdictions, the exclusions and limitations above apply only to the extent permitted, and the authors' liability is limited to the smallest amount the law allows.
8.4. You agree that the authors would not have made the software available free of charge without these exclusions and limitations, which reflect a fair allocation of risk.

### 9. Manufacturer warranty
Using third-party software and enabling Modbus TCP may affect the manufacturer's warranty or support. It is your responsibility to check with the manufacturer before use.

### 10. Personal data
The integration works only on your local network. It sends **no data** to the authors or any third party. Exception: if you choose devices to alert, notifications go through the Home Assistant app and may travel over the internet and through the notification servers of Google or Apple. This feature is off by default. The authors do not process any of your personal data. Logs are stored only on your Home Assistant server, under your sole responsibility.

### 11. Modified versions
Any version modified, adapted or redistributed by a third party is the sole responsibility of that third party.

### 12. Severability
If any provision of these terms is held void or unenforceable, it shall be deemed unwritten, or reduced to the maximum extent permitted, without affecting the validity of the other provisions.
