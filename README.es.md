[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# Sunshine Toolbox

Mantenimiento, reparación y configuración de Sunshine OS en una sola ventana, escrita desde cero en Python (PyQt6). Ofrece las áreas de la Garuda Toolbox (mantenimiento, componentes del sistema, ajustes, juegos, kernels, arranque, diagnóstico, restablecimiento de la configuración, servicios, aplicaciones) con las herramientas propias de Sunshine por debajo. No se usa código, paquetes, repositorios ni claves de otras distribuciones.

* **Una cola que puedes ver.** Añade tareas, reordénalas o elimínalas, revísalas y se ejecutan una tras otra con salida en vivo, un resultado por cada paso y un historial. Cuando un paso falla, el resto se retiene (salvo que pidas continuar), y lo que no tuvo éxito permanece en la cola.
* **Todo son datos.** `catalogue/*.toml` describe cada tarea: listas de argumentos de comandos (nunca una cadena de shell), patrones de parámetros, textos de confirmación y si necesita root, un terminal o funciona en la sesión en vivo.
* **Privilegios mínimos.** La ventana se ejecuta como tú. Los pasos con root van a `sunshine-toolbox-helper` mediante polkit; este carga el catálogo del directorio del sistema propiedad de root, vuelve a comprobar cada id y parámetro, rechaza toda la cola si una entrada es incorrecta, se ejecuta con un entorno limpio, mantiene un bloqueo y registra en `/var/log/sunshine/toolbox.log`.
* **Línea de comandos:** `sunshine-toolbox --list`, `sunshine-toolbox --run clean.cache mirrors.arch update.system [--dry-run]`.

Pruebas (catálogo, intentos de inyección, ejecutor, ayudante del sistema y la propia ventana fuera de pantalla): `tests/run.sh`.
