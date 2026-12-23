[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# Sunshine Toolbox

Maintenance, réparation et configuration de Sunshine OS dans une seule fenêtre, écrite de zéro en Python (PyQt6). Elle propose les domaines de la Garuda Toolbox (maintenance, composants système, paramètres, jeux, noyaux, démarrage, diagnostics, réinitialisation de la configuration, services, applications) avec les outils propres à Sunshine en dessous. Aucun code, paquet, dépôt ni clé d'autres distributions n'est utilisé.

* **Une file visible.** Ajoutez des tâches, réordonnez-les ou supprimez-les, examinez-les, puis elles s'exécutent l'une après l'autre avec sortie en direct, un résultat pour chaque étape et un historique. Quand une étape échoue, la suite est retenue (sauf si vous demandez de continuer), et ce qui n'a pas réussi reste dans la file.
* **Tout est donnée.** `catalogue/*.toml` décrit chaque tâche : listes d'arguments de commande (jamais une chaîne shell), modèles de paramètres, textes de confirmation, et si elle nécessite root, un terminal ou fonctionne en session live.
* **Privilèges restreints.** La fenêtre s'exécute sous votre identité. Les étapes root passent à `sunshine-toolbox-helper` via polkit ; il charge le catalogue depuis le répertoire système appartenant à root, revérifie chaque id et paramètre, refuse toute la file si une entrée est incorrecte, s'exécute avec un environnement propre, prend un verrou et journalise dans `/var/log/sunshine/toolbox.log`.
* **Ligne de commande :** `sunshine-toolbox --list`, `sunshine-toolbox --run clean.cache mirrors.arch update.system [--dry-run]`.

Tests (catalogue, tentatives d'injection, exécuteur, assistant système et la fenêtre elle-même hors écran) : `tests/run.sh`.
