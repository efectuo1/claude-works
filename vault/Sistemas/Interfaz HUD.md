---
tags: [sistema, ui]
actualizado: 2026-11-29
---
# Interfaz HUD

El HUD utiliza el kit Folk Stud UI y el script FolkHud.client.luau.

## Estructura
- Raíl izquierdo: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- Raíl derecho: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.
- Progreso: nivel, rango y barra de XP.
- Monedas: oro y gemas.
- Estadísticas: suerte y multiplicadores del rango.
- Poción activa: multiplicador, tiempo restante y barra de duración.

## Paneles añadidos
- MEJORAS resume rango, bonificaciones, siguiente requisito y potenciador XP real; enlaza con RANGO y TIENDA.
- FRUTAS presenta el catálogo de las cuatro habilidades existentes y su desbloqueo por nivel. El sistema para equipar frutas aún no está implementado.
- ÍNDICE abre directamente las ventanas del juego.
- AJUSTES permite reducir movimiento y cambiar el desenfoque durante la sesión.

## Responsive y accesibilidad
La capa del HUD adapta la anchura al viewport. En escritorio, progreso, monedas y estadísticas quedan hacia el interior de los raíles; en pantallas estrechas se apilan en el corredor central. El kit vuelve a calcular el ajuste al cambiar cámara o tamaño de pantalla.

El movimiento reducido evita animaciones decorativas del kit y del HUD. El desenfoque puede activarse/desactivarse. Las preferencias son locales de sesión.

## Límites y verificación
- No existen todavía controles de audio/calidad gráfica ni equipamiento de frutas; la UI no simula esas funciones.
- Los cambios de UI están en ui/folk-icon-system-v3, basada en la main que contiene V39.
- Hay comprobaciones estáticas del código, pero la interfaz todavía debe probarse en Roblox Studio en móvil y escritorio.

Enlaces: Sistemas/Iconos y UiAssets; Referencias/Skill Folk Stud UI.
