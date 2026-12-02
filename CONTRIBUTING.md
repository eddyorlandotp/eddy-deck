# Cómo contribuir a Eddy Deck

Gracias por tu interés. Eddy Deck es un proyecto pequeño y toda ayuda cuenta, aunque no programes.

## Formas de ayudar

- **Reportar un fallo.** Abre [un reporte](https://github.com/eddyorlandotp/eddy-deck/issues/new/choose) con los pasos para repetirlo.
- **Probar en tu equipo.** Las pruebas se han hecho en pocas computadoras y celulares. Saber si funciona en tu modelo de celular, en otra versión de Windows 11, con otros monitores o con otros reproductores de música es muy útil. [VALIDACION.md](docs/VALIDACION.md) distingue lo probado de lo pendiente.
- **Traducir.** La interfaz y la documentación están en español. Una traducción al inglés ampliaría mucho a quién le sirve.
- **Mejorar el código o la documentación.** Mira los reportes abiertos, o propón tu idea en un reporte antes de escribir mucho código.

## Reportar un fallo

Incluye, si puedes:

1. Versión de Eddy Deck (aparece al final de cada pantalla), versión de Windows y modelo y versión de Android.
2. Tipo de conexión: USB, Wi-Fi o Tailscale.
3. Qué hiciste, qué esperabas y qué ocurrió.
4. El informe de **Ajustes → Guardar informe**. Incluye versiones, estado de la cola, errores y acciones recientes; no incluye tokens, PIN, URLs, títulos de ventanas ni claves. Aun así, revísalo antes de adjuntarlo.

No publiques nunca `server.key`, `devices.json`, códigos de vinculación ni capturas donde se vean.

Si encuentras un problema de seguridad, no lo describas con detalle en un reporte público. Abre un reporte que diga solamente que quieres informar de un problema de seguridad y espera a que se te indique un canal privado.

## Preparar el entorno

Necesitas Windows 11 de 64 bits y Python. `scripts\setup_toolchain.py` descarga las herramientas de Android y verifica sus sumas.

```text
python -m venv .build\venv
.build\venv\Scripts\python.exe -m pip install -r requirements.txt
.build\venv\Scripts\python.exe scripts\setup_toolchain.py
.build\venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para compilar, primero Windows y después Android, porque el APK lleva el instalador de Windows:

```text
.build\venv\Scripts\python.exe scripts\build_windows.py
.build\venv\Scripts\python.exe scripts\build_android.py
```

[ENTORNO-COMPILACION.md](docs/ENTORNO-COMPILACION.md) registra las herramientas y versiones usadas. El mapa de código está en el [README](README.md#mantenerlo-sin-codex) y en [ARQUITECTURA-BETA2.md](docs/ARQUITECTURA-BETA2.md).

### Sobre las firmas

Las claves de firma no se distribuyen. Una compilación con claves propias tiene otra identidad en Android y no actualiza la app oficial sobre sus datos. Para probar tus cambios usa un equipo de pruebas; no desinstales una instalación con datos para saltarte la incompatibilidad de firma. Detalles en [PUBLICACION.md](docs/PUBLICACION.md).

## Enviar cambios

1. Haz un fork y crea una rama a partir de `main`.
2. Mantén cada cambio pequeño y con un solo propósito.
3. Ejecuta las pruebas unitarias antes de enviar.
4. Abre un pull request que explique qué cambia, por qué y cómo lo probaste.

## Criterios del proyecto

- **Fiabilidad antes que funciones nuevas.**
- **Di qué probaste de verdad.** Distingue pruebas unitarias, simulación y pruebas en un equipo real. Que un proceso exista o que una app aparezca en el catálogo no prueba que todo funcione.
- **Las pruebas reales no rompen la sesión de nadie.** Cierran solo las ventanas que ellas mismas crearon y se detienen ante permisos, documentos sin guardar o estados ambiguos.
- **Sin comandos arbitrarios.** Las rutinas no ejecutan comandos libres ni acciones de energía. Si quieres cambiar eso, coméntalo primero en un reporte.
- **Nada privado en el repositorio.** No incluyas `private/`, claves, tokens, datos de vinculación ni informes personales.

## Licencia

Al contribuir aceptas que tu aportación se publique bajo la [licencia MIT](LICENSE) del proyecto.
