--!strict
--[[
	Mejoras permanentes: se compran con oro o gemas, por niveles, y se quedan para siempre.
	Son el sumidero principal de monedas junto con los rangos y las pociones.

	- currency: "gold" o "gems". Cada mejora usa una sola.
	- El nivel N+1 cuesta round(baseCost * growth ^ N). Lógica en Shared/Util/UpgradeRules.
	- effect.field: qué efecto toca (ver Perks). effect.perLevel: cuánto da cada nivel.
	  Multiplicadores: nivel 4 con perLevel 0.05 = x1.20. Suerte y descuento: se suman (0.015 x 4 = +6 %).
	- effectLabel: cómo se lee el efecto en pantalla, tras el porcentaje ("+20 % de XP").
	Todos los costes y valores son PROVISIONALES hasta la pasada de balance.
]]

export type UpgradeDef = {
	id: string,
	name: string,
	desc: string,
	currency: string, -- "gold" | "gems"
	baseCost: number,
	growth: number,
	maxLevel: number,
	effect: { field: string, perLevel: number },
	effectLabel: string,
	glyph: string, -- icono vectorial del kit
	color: string, -- paleta del kit
}

local UPGRADES: { UpgradeDef } = {
	{ id = "entrenamiento", name = "Entrenamiento", desc = "Ganas más experiencia con cada mob.", currency = "gold", baseCost = 1200, growth = 1.45, maxLevel = 10, effect = { field = "xpMult", perLevel = 0.05 }, effectLabel = "de XP", glyph = "upgrade", color = "blue" },
	{ id = "botin", name = "Botín", desc = "Los mobs sueltan más oro.", currency = "gold", baseCost = 1500, growth = 1.5, maxLevel = 10, effect = { field = "goldMult", perLevel = 0.04 }, effectLabel = "de oro", glyph = "coin", color = "gold" },
	{ id = "alquimia", name = "Alquimia", desc = "Tus pociones duran más tiempo.", currency = "gold", baseCost = 3000, growth = 1.6, maxLevel = 6, effect = { field = "potionDuration", perLevel = 0.05 }, effectLabel = "de duración en pociones", glyph = "potion", color = "orange" },
	{ id = "cazagemas", name = "Cazagemas", desc = "Los mobs sueltan gemas con más frecuencia.", currency = "gems", baseCost = 6, growth = 1.55, maxLevel = 8, effect = { field = "gemMult", perLevel = 0.04 }, effectLabel = "de probabilidad de gema", glyph = "gem", color = "green" },
	{ id = "fortuna", name = "Fortuna", desc = "Mejores objetos al derrotar mobs.", currency = "gems", baseCost = 8, growth = 1.45, maxLevel = 10, effect = { field = "luck", perLevel = 0.015 }, effectLabel = "de suerte", glyph = "clover", color = "lime" },
	{ id = "negociante", name = "Negociante", desc = "Subir de rango cuesta menos.", currency = "gems", baseCost = 15, growth = 1.7, maxLevel = 5, effect = { field = "rankDiscount", perLevel = 0.02 }, effectLabel = "en el coste de rango", glyph = "crown", color = "purple" },
}

return table.freeze(UPGRADES)
