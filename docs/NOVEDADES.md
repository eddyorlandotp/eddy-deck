# Novedades por versión

Resumen de cada beta, de la más reciente a la más antigua. Los documentos enlazados detallan pruebas y límites.

## Beta 13 · 2.2.11

Beta 13 añade **salida de sonido de Windows**, **barra de volumen general** en Inicio y Música, y **Encender por LAN** desde Android incluso cuando la PC esté desconectada. Conserva las mejoras de reconexión de beta 12.

El encendido requiere una red local y hardware configurado para Wake-on-LAN; enviar la señal no confirma que haya arrancado. Tailscale solo no despierta equipos apagados desde internet. Consulta [audio, encendido y límites de beta 13](AUDIO-ENCENDIDO-BETA13.md).

## Beta 12 · 2.2.10

Beta 12 hace que la conexión se repare sola:

- Los accesos directos ya no pueden saltar a una versión antigua con otra identidad, y se corrigen solos en cada arranque.
- Las copias anteriores quedan desactivadas.
- Un vigilante sin permisos de administrador vuelve a abrir Eddy Deck si se cerró por un fallo, y avisa si un antivirus lo quitó. No lo reinstala sin ti.
- El supervisor tolera pausas cortas de la PC.
- El celular explica por qué no conecta: PC apagada, Eddy Deck cerrado o bloqueado, Tailscale apagado u otra copia.

Consulta [la resiliencia y sus límites](RESILIENCIA-BETA12.md).

Xbox registra un identificador para abrirse y otro para su ventana. Se añadió la correspondencia exacta, comprobada en su manifiesto instalado, sin asociar otras aplicaciones o widgets de ese paquete.

Si una aplicación bloquea su ventana principal con un aviso o diálogo, Eddy Deck lo señala y conserva esa decisión pendiente. No intenta mover ni cerrar esa ventana desde los controles normales.

## Beta 11 · 2.2.9

Beta 11 unifica todos los selectores, incorpora la descarga verificada de instaladores desde GitHub y corrige fallos de guardado, cancelación y aperturas que pedían permisos. La campaña de pruebas clasifica todo el catálogo y distingue aplicaciones observadas, controles confirmados, permisos, inicio de sesión y casos pendientes. Consulta [el recorrido y sus límites](RECORRIDO-BETA11.md) y [las actualizaciones de GitHub](ACTUALIZACIONES-GITHUB.md).

## Beta 10 · 2.2.8

Beta 10 corrige el bloqueo de rutinas al maximizar Roblox: su ventana no declara los botones habituales, pero acepta maximizarse. Ahora se comprueba el resultado real. Al abrir una aplicación puedes elegir **Traer al frente** (predeterminado, también para botones/rutinas anteriores) o **Dejar que Windows decida**. La opción se guarda en botones y pasos de apertura; mover y controlar música conservan su comportamiento. Si eliges **Minimizada**, tiene prioridad. Consulta [aperturas y primer plano](APERTURAS-BETA10.md).

## Beta 9 · 2.2.7

Beta 9 corrige la identidad distinta entre arranques desde Codex y desde Windows: todos usan ahora `%USERPROFILE%\.eddydeck`. Conserva certificados, vinculación, botones y rutinas; las carpetas anteriores permanecen como respaldo. Mejora la búsqueda de la misma PC tras cambios de red y evita reenviar órdenes a ciegas. Consulta [la reconexión y sus límites](RECONEXION-BETA9.md).

## Beta 8 · 2.2.6

Beta 8 pule la interfaz con tonos claros, acento verde, navegación flotante y formularios más legibles. Los menús de edición tienen opciones propias, búsqueda en listas largas y soporte de teclado y Atrás. Las rutinas conservan sus valores y orden. Consulta [el diseño y sus pruebas](DISENO-BETA8.md). No cambia el protocolo ni los motores de control de aplicaciones.

## Beta 7 · 2.2.5

Beta 7 corrige la selección de música entre aplicaciones, la pausa inmediata tras cambiar pista en TIDAL y pérdidas de edición en rutinas. Media Player y otras sesiones que Windows expone aparecen como destinos explícitos. Consulta la [matriz de funciones y pruebas](MATRIZ-FUNCIONES-BETA7.md) y [los resultados y límites](VALIDACION.md).

## Beta 5 · 2.2.3

Beta 5 corrigió la reparación cuando falla el registro de cancelaciones y las respuestas atrasadas al cambiar de PC. Primero cancela y registra las tareas; después inicia la reparación. Ante un disco que no permite guardar, la cola se detiene y avisa. Consulta [los casos de fallo combinados](FIABILIDAD-BETA5.md).

## Beta 4 · 2.2.2

La beta 4 corrigió los tiempos de confirmación cuando cambia la hora, los refrescos que coinciden con un guardado y la apertura de dos receptores sobre los mismos datos. Explica los fallos de inicio y libera los recursos incluso si falla el registro al cerrar. También impide que un editor antiguo vuelva a crear una rutina eliminada. El volumen de Windows está en Inicio; Bloquear está en Mi PC → Energía. Consulta [los cambios de fiabilidad](FIABILIDAD-BETA4.md).

## Comportamiento conservado de versiones anteriores

Windows evita la suspensión automática mientras Eddy Deck está ejecutándose, incluso junto al reloj. Al salir libera esa solicitud; no modifica el plan de energía ni impide apagar el monitor. Android mantiene la pantalla encendida solamente mientras Eddy Deck está en primer plano. Bloquear manualmente, suspender desde Windows, cerrar la tapa, políticas del sistema o batería agotada pueden interrumpir la conexión; no hay despertar remoto.

Esta beta conserva los controles para ventanas existentes (minimizar, restaurar, proteger, cerrar y finalizar con confirmación), pausa de tareas siguientes, asociación prudente de apps actualizadas o importadas, comprobación firmada de archivos y reparación independiente de la aplicación Windows. Android reacciona a cambios de red, limita órdenes pendientes y conserva una copia del manual e informes.

También recupera explícitamente una copia de botones cuando el perfil está dañado, distingue versiones incompatibles y conserva los recibos correctos ante respuestas atrasadas. Consulta [la arquitectura y el mapa de código](ARQUITECTURA-BETA2.md) y [la matriz de compatibilidad](COMPATIBILIDAD-Y-SEGURIDAD.md).
