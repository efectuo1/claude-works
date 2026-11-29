---
tags: [sistemas, ui, hud]
actualizado: 2026-11-29
---
# Pantallas del HUD

Dos barras de botones, con cinco accesos cada una:
- Izquierda: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- Derecha: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.

Cada botón abre su ventana. Las secciones que aún no tienen un sistema de juego completo siguen usando avisos informativos y no simulan funciones inexistentes.

## Distribución adaptable

Progreso, monedas, estadísticas y poción activa comparten una capa lógica de 1080 unidades de alto:
- En escritorio, progreso y estadísticas se colocan hacia el interior del raíl izquierdo; las monedas quedan hacia el interior del raíl derecho.
- En pantallas estrechas, progreso y monedas se apilan en el centro superior, entre los raíles.
- Estadísticas y poción activa se apilan en el centro inferior.
- La escala y la distribución se recalculan al cambiar el tamaño de pantalla, la orientación o la cámara activa.

## Iconografía

El kit dibuja iconos vectoriales nativos para mejoras, índice, mochila, frutas, modos, inicio y ajustes. Las imágenes configuradas en `UiAssets.luau` tienen prioridad; si faltan, se usan los dibujos vectoriales.

Código: [[Sistemas/Textos de secciones]] para los textos. [[Sistemas/Componentes FolkStudUI]] para las piezas.
