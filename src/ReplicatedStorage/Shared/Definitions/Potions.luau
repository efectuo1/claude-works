--!strict
--[[
	Pociones: objetos del inventario que dan un efecto temporal. Se usan desde la mochila (USAR).
	Se compran en la tienda con gemas (gemPrice) o con oro (goldPrice): cada poción tiene UNO de los dos.
	order da la posición en la tienda y las listas.

	kind decide qué mejora (ver Perks.fromPotion):
	- "xp": multiplica el XP. - "gold": multiplica el oro de los mobs. - "gems": multiplica la probabilidad de gema.
	- "luck": suma suerte de drop. Aquí multiplier = 1 + la suerte (1.25 = +25 %).

	Solo hay una poción activa a la vez. Del mismo tipo y mismo valor se suma el tiempo;
	si cambia el tipo o el valor, la otra espera en cola (ver Shared/Util/PotionTimer).
	Todos los precios y valores son PROVISIONALES: se ajustan en la pasada de balance.
]]

export type Potion = {
	id: string,
	displayName: string,
	kind: string,
	multiplier: number,
	durationSeconds: number,
	gemPrice: number?,
	goldPrice: number?,
	order: number, -- posición en la tienda y en las listas (los diccionarios no tienen orden propio)
}

local Potions: { [string]: Potion } = {
	-- XP
	xp_potion_5 = { id = "xp_potion_5", order = 1, displayName = "Poción de XP (5 min)", kind = "xp", multiplier = 2, durationSeconds = 300, goldPrice = 2500 },
	xp_potion_10 = { id = "xp_potion_10", order = 2, displayName = "Poción de XP (10 min)", kind = "xp", multiplier = 2, durationSeconds = 600, gemPrice = 40 },
	xp_potion_15 = { id = "xp_potion_15", order = 3, displayName = "Poción de XP (15 min)", kind = "xp", multiplier = 2, durationSeconds = 900, gemPrice = 55 },
	xp_potion_mega = { id = "xp_potion_mega", order = 4, displayName = "Poción de XP Mega (10 min)", kind = "xp", multiplier = 3, durationSeconds = 600, gemPrice = 90 },
	-- Oro
	gold_potion_10 = { id = "gold_potion_10", order = 5, displayName = "Poción de Oro (10 min)", kind = "gold", multiplier = 2, durationSeconds = 600, gemPrice = 35 },
	gold_potion_30 = { id = "gold_potion_30", order = 6, displayName = "Poción de Oro (30 min)", kind = "gold", multiplier = 2, durationSeconds = 1800, gemPrice = 90 },
	-- Gemas
	gem_potion_10 = { id = "gem_potion_10", order = 7, displayName = "Poción de Gemas (10 min)", kind = "gems", multiplier = 1.5, durationSeconds = 600, gemPrice = 60 },
	-- Suerte
	luck_potion_5 = { id = "luck_potion_5", order = 8, displayName = "Poción de Suerte (5 min)", kind = "luck", multiplier = 1.1, durationSeconds = 300, goldPrice = 2000 },
	luck_potion_10 = { id = "luck_potion_10", order = 9, displayName = "Poción de Suerte (10 min)", kind = "luck", multiplier = 1.25, durationSeconds = 600, gemPrice = 50 },
	luck_potion_30 = { id = "luck_potion_30", order = 10, displayName = "Poción de Suerte (30 min)", kind = "luck", multiplier = 1.15, durationSeconds = 1800, gemPrice = 110 },
}

return table.freeze(Potions)
