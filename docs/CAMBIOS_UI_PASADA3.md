# Pasada 3: más pases, pociones, mejoras y rangos

Sin probar en Studio (no hay Studio en el entorno). Valores y precios provisionales.

## Rangos
- 10 rangos (novato … divino, nivel 100). Los 5 originales no cambian. `Progression.MAX_LEVEL = 100`.
- Ventana nueva **RANGOS** (`FolkRangos`): estados LOGRADO / TU RANGO / SIGUIENTE / BLOQUEADO, requisitos con descuento aplicado, bonos y qué te falta para el siguiente. Accesible desde el botón "Ver rangos" de la ventana de rango, desde Mejoras y desde el Índice.

## Pases (todos con `gamePassId = 0` hasta crearlos en Creator Hub)
- XP x2, Rangos -25 %, Regalo Doble (también se ve en Premios), Botín de Jefes, Alquimista (pociones +50 % de duración).
- Se retiran oro_x3 y suerte_leyenda. El Pack del Capitán no cambia.

## Pociones (10)
- XP, oro, gemas y suerte; unas se compran con oro y otras con gemas. Una activa a la vez; mismo tipo y valor suman tiempo, el resto va a cola.
- Atributos de jugador nuevos: `PotionKind/Mult/End/Queue` (sustituyen `XpBoost*`). La tarjeta del HUD muestra el tipo.

## Mejoras permanentes (oro y gemas)
- 6 mejoras (`Upgrades.luau`, `UpgradeService`, remote `BuyUpgrade`); perfil v7 con `upgrades`.
- Ventana **MEJORAS** reescrita: saldo, poción activa, nivel, efecto actual y siguiente, botón de compra.

## Topes
- Suerte 0.9, descuento 0.5, probabilidad de gema 0.5.
