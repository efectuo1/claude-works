---
tags: [sistemas, ui, hud]
actualizado: 2026-11-29
---
# Pantallas del HUD

Dos barras de botones, con cinco accesos cada una:
- Izquierda: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- Derecha: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.

Cada botón abre su ventana. Las secciones que aún no tienen un sistema de juego completo siguen usando avisos informativos y no simulan funciones inexistentes.

## Ventanas secundarias\n- Tienda: las cinco pestañas están repartidas dentro del ancho de su panel.\n- Avisos: el texto de cuerpo se ajusta a una caja fija y reduce tamaño si es necesario.\n- Inventario: conserva cuadrícula y detalle en un marco de menor anchura; los mensajes de categoría vacía se sustituyen, no se acumulan.\n\n## Distribución adaptable

Progreso, monedas, estadísticas y poción activa comparten una capa lógica de 1080 unidades de alto:
- En escritorio, progreso y estadísticas se colocan hacia el interior del raíl izquierdo; las monedas quedan hacia el interior del raíl derecho.
- En pantallas estrechas, progreso y monedas se apilan en el centro superior, entre los raíles.
- Estadísticas y poción activa se apilan en el centro inferior.
- La escala y la distribución se recalculan al cambiar el tamaño de pantalla, la orientación o la cámara activa.

## Ajustes\nLa pantalla AJUSTES contiene dos preferencias locales de sesión: reducir animaciones y activar/desactivar el desenfoque de fondo. Respeta también el ajuste de movimiento reducido del dispositivo. Todavía no muestra controles de volumen o calidad gráfica porque esos sistemas no están implementados en el proyecto.\n\n## Iconografía

El kit dibuja iconos vectoriales nativos para mejoras, índice, mochila, frutas, modos, inicio y ajustes. Las imágenes configuradas en `UiAssets.luau` tienen prioridad; si faltan, se usan los dibujos vectoriales.

Código: [[Sistemas/Textos de secciones]] para los textos. [[Sistemas/Componentes FolkStudUI]] para las piezas.
