---
tags: [sistema, ui]
actualizado: 2026-11-29
---
# Interfaz HUD

El HUD utiliza el kit Folk Stud UI y el script `StarterPlayerScripts/FolkHud.client.luau`.

## Estructura
- **Raíl izquierdo**: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- **Raíl derecho**: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.
- **Progreso**: nivel, rango y barra de XP.
- **Monedas**: oro y gemas.
- **Estadísticas**: suerte y multiplicadores del rango.
- **Poción activa**: multiplicador, tiempo restante y barra de duración.

## Paneles
- **MEJORAS** muestra rango actual, bonificaciones, siguiente requisito y potenciador XP real; enlaza con RANGO y TIENDA.
- **FRUTAS Y HABILIDADES** presenta el catálogo real de habilidades y su desbloqueo por nivel. El sistema para equipar frutas aún no está implementado.
- **ÍNDICE** abre directamente las ventanas del juego.
- **MODOS** separa Oleadas y Jefes con iconos vectoriales. La lista de jefes se lee del servidor, ordena por nivel requerido y refleja bloqueos; las consultas se realizan solo mientras el panel está abierto y se agrupan si hay una petición en curso.
- **AJUSTES** permite reducir movimiento y cambiar el desenfoque durante la sesión.
- **PREMIOS** muestra recompensas diarias y de tiempo cuando los remotos están disponibles.

## Responsive y accesibilidad
La capa del HUD adapta la anchura al viewport. En escritorio, progreso, monedas y estadísticas quedan hacia el interior de los raíles; en pantallas estrechas se apilan en el corredor central. El kit vuelve a calcular el ajuste al cambiar cámara o tamaño de pantalla.

El movimiento reducido evita animaciones decorativas del kit y del HUD. El desenfoque puede activarse/desactivarse. Las preferencias son locales de sesión.

## Límites y verificación
- No existen todavía controles de audio/calidad gráfica ni equipamiento de frutas; la UI no simula esas funciones.
- Las mejoras de interfaz están en ui/folk-icon-system-v5, basada en la main que contiene V42.
- Hay comprobaciones estáticas del código y del contrato BossList, pero la interfaz todavía debe probarse en Roblox Studio en móvil y escritorio.

Enlaces: [[Sistemas/Iconos y UiAssets]], [[Referencias/Skill Folk Stud UI]].
