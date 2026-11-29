---
tags: [sistema, ui]
actualizado: 2026-11-29
---
# Interfaz HUD

Usa el kit Folk Stud UI. Archivos principales: `ReplicatedStorage/FolkStudUI.luau` y `StarterPlayerScripts/FolkHud.client.luau`.

## Estructura
- **Raíl izquierdo**: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- **Raíl derecho**: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.
- **Progreso**: nivel, rango y barra de XP.
- **Monedas**: oro y gemas.
- **Estadísticas**: suerte y multiplicadores de oro/gemas del rango.
- **Poción activa**: multiplicador, tiempo restante y barra de duración.
- **TIENDA**: cambio oro↔gemas, pases y códigos. Ver [[Sistemas/Tienda y pases]].
- **MODOS**: tarjetas de oleadas y jefes con información recibida del servidor.
- Las secciones sin sistema completo siguen mostrando información; no presentan botones de función que no exista.

## Distribución adaptable
La capa de estadísticas usa una altura lógica de 1080 unidades y adapta su anchura al viewport. En escritorio, las tarjetas se colocan hacia el interior para no cubrir los botones laterales. En pantallas estrechas, progreso y monedas se apilan en el corredor central superior; estadísticas y poción activa se apilan abajo. La distribución se recalcula al cambiar cámara, orientación o tamaño de pantalla.

## Ajustes y lectura\nAJUSTES dispone de dos controles funcionales durante la sesión: reducir animaciones de interfaz y activar/desactivar desenfoque. No se muestran controles de sonido o calidad gráfica ficticios. Los avisos y descripciones de inventario se ajustan a cajas con texto envuelto. Las cinco pestañas de tienda caben dentro de su ventana.\n\n## Iconos
Se usan iconos vectoriales nativos del kit cuando falta un ID de imagen. Los IDs configurados en `Shared/Definitions/UiAssets.luau` tienen prioridad. El pack FOLK externo no está presente en el repositorio.

## Estado de verificación
- La documentación anterior registraba comprobaciones parciales en Studio para los raíles, progreso y monedas.
- Las nuevas modificaciones de iconos y distribución adaptable están en la rama `ui/folk-icon-system-v1`; **aún no están verificadas en Roblox Studio**.
- La lógica de juego y los remotos del servidor no se han modificado en esta entrega.

Enlaces: [[Sistemas/Iconos y UiAssets]], [[Referencias/Skill Folk Stud UI]].
