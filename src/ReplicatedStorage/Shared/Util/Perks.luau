--!strict
--[[
	Efectos numéricos del jugador: pases de Robux, pociones activas y mejoras permanentes.
	Lógica pura: quién tiene cada pase lo decide el servidor; aquí solo se convierten en multiplicadores.
	Sin efectos, todo vale lo normal (multiplicadores en 1, sumas en 0).

	- goldMult, gemMult, xpMult: multiplican el oro, la probabilidad de gema y el XP de cada mob.
	- luck: suma a la suerte de drop (se limita a LUCK_CAP).
	- bossMult: multiplica la recompensa de jefe (oro y gemas).
	- dailyMult: multiplica el oro y las gemas del regalo diario.
	- rankDiscount: descuento al coste de subir de rango (0.25 = 25 %, se limita a DISCOUNT_CAP).
	- potionDuration: multiplica la duración de las pociones al usarlas.
]]

local Perks = {}

export type Perks = {
	goldMult: number,
	gemMult: number,
	luck: number,
	xpMult: number,
	bossMult: number,
	dailyMult: number,
	rankDiscount: number,
	potionDuration: number,
}
export type Effect = {
	goldMult: number?,
	gemMult: number?,
	luck: number?,
	xpMult: number?,
	bossMult: number?,
	dailyMult: number?,
	rankDiscount: number?,
	potionDuration: number?,
}

-- Igual que el tope de suerte del DropService.
Perks.LUCK_CAP = 0.9
-- Ni con pases y mejoras juntos un rango sale a mitad de precio o menos.
Perks.DISCOUNT_CAP = 0.5

Perks.NONE = table.freeze({
	goldMult = 1,
	gemMult = 1,
	luck = 0,
	xpMult = 1,
	bossMult = 1,
	dailyMult = 1,
	rankDiscount = 0,
	potionDuration = 1,
})

-- Combina varios efectos: los multiplicadores se multiplican; la suerte y el descuento se suman y se limitan.
function Perks.combine(effects: { Effect }): Perks
	local result = {
		goldMult = 1,
		gemMult = 1,
		luck = 0,
		xpMult = 1,
		bossMult = 1,
		dailyMult = 1,
		rankDiscount = 0,
		potionDuration = 1,
	}
	for _, effect in effects do
		result.goldMult *= effect.goldMult or 1
		result.gemMult *= effect.gemMult or 1
		result.luck += effect.luck or 0
		result.xpMult *= effect.xpMult or 1
		result.bossMult *= effect.bossMult or 1
		result.dailyMult *= effect.dailyMult or 1
		result.rankDiscount += effect.rankDiscount or 0
		result.potionDuration *= effect.potionDuration or 1
	end
	result.luck = math.clamp(result.luck, 0, Perks.LUCK_CAP)
	result.rankDiscount = math.clamp(result.rankDiscount, 0, Perks.DISCOUNT_CAP)
	return result
end

-- Efectos de los pases que el jugador tiene. owns(id) dice si lo tiene.
function Perks.fromPasses(passes: { { id: string, perk: Effect } }, owns: (id: string) -> boolean): Perks
	local effects: { Effect } = {}
	for _, pass in passes do
		if owns(pass.id) then
			table.insert(effects, pass.perk)
		end
	end
	return Perks.combine(effects)
end

-- Efecto de una poción activa. El valor viaja en `multiplier`: x2 para XP, oro y gemas.
-- Para la suerte, 1.25 significa +25 % (se suma a la suerte del rango). Un tipo desconocido no hace nada.
function Perks.fromPotion(kind: string?, multiplier: number): Effect
	if kind == "xp" then
		return { xpMult = multiplier }
	elseif kind == "gold" then
		return { goldMult = multiplier }
	elseif kind == "gems" then
		return { gemMult = multiplier }
	elseif kind == "luck" then
		return { luck = multiplier - 1 }
	end
	return {}
end

return table.freeze(Perks)
