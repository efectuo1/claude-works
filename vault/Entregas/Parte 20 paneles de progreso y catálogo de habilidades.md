---
tags: [entrega, ui, mejoras, habilidades, indice]
fecha: 2026-11-29
---

# Parte 20: paneles de progreso y catálogo de habilidades

## MEJORAS
Se reemplazó el aviso informativo por un panel construido a partir de datos ya existentes:
- Rango actual y bonificaciones reales de suerte, oro y gemas.
- Siguiente rango con nivel, coste en oro y gemas; si el jugador está en el máximo, se indica.
- Estado del potenciador XP leyendo los atributos `XpBoostMult`, `XpBoostEnd` y `XpBoostQueue`.
- Accesos directos a las pantallas RANGO y TIENDA.
- Los datos se refrescan al cambiar nivel, rango o atributos del potenciador.

## FRUTAS Y HABILIDADES
Se reemplazó el aviso genérico por un compendio de las habilidades reales de `Shared/Definitions/Abilities.luau`:
- Lee nombre, daño, tipo, alcance/radio, cooldown, rareza y nivel requerido desde la definición compartida.
- Ordena por nivel requerido y después por ID, igual que `CombatClient.client.luau`, por lo que las tarjetas reflejan las teclas 1–4 reales.
- El estado bloqueada/desbloqueada se recalcula al cambiar el nivel.
- La pantalla declara que equipar frutas y tener habilidades propias de cada fruta aún no está implementado. No presenta funciones inexistentes como si estuvieran listas.

## ÍNDICE
Se reemplazó el aviso por un lanzador a las ventanas reales registradas: INICIO, TIENDA, RANGO, MEJORAS, MOCHILA, HABILIDADES, MODOS, PREMIOS y AJUSTES. Las entradas solo se construyen si su destino está disponible (por ejemplo, PREMIOS depende de los remotos).

## Calidad del código
- Se añadieron anotaciones estrictas para las definiciones de habilidad y los destinos del índice.
- Se mantuvieron separados los cambios de UI de los archivos Blender de la V39.
- No se añadieron controles falsos ni nuevos sistemas de juego.

## Validación y estado
- Revisión estática: constructores, referencias de datos, orden de habilidades, handlers y destinos comprobados en GitHub.
- La rama se basa en la `main` que contiene V39 y mantiene los cambios de UI aislados.
- No se ha ejecutado Roblox Studio en esta sesión. El resultado visual, las interacciones táctiles y las resoluciones reales deben validarse dentro de Studio antes de considerar terminada la UI.

## Ajuste adicional de viewport
La capa de estadísticas del HUD ya no impone un mínimo de escala que pueda superar la altura de pantallas bajas en horizontal. El tamaño de las tarjetas centrales se calcula a partir del corredor libre entre los raíles, con un límite para evitar desbordamiento.
