--!strict
--[[
	Rangos como datos, en orden. Subir de rango exige nivel mínimo y pagar un coste.
	Cada rango multiplica oro, gemas y suerte de drop. Subir es decisión del jugador.

	Reglas que comprueba Rewards.spec: cada rango mejora al anterior en oro, gemas, suerte, nivel y coste,
	y la probabilidad de gema (gemChance x gemMult) no pasa de 0.25 en ningún mob.
	Los cinco primeros rangos (novato, aprendiz, guerrero, maestro, leyenda) conservan sus valores de siempre;
	los demás se han insertado entre ellos o añadido al final. Los niveles llegan hasta Progression.MAX_LEVEL.
	Todos los valores son PROVISIONALES hasta la pasada de balance.
]]

export type Cost = { gold: number, gems: number }
export type RankDef = {
	id: string,
	name: string,
	minLevel: number,
	cost: Cost,
	goldMult: number,
	gemMult: number,
	luck: number, -- +suerte de drop (0.05 = +5 %), para el DropService
}

local RANKS: { RankDef } = {
	{ id = "novato", name = "Novato", minLevel = 1, cost = { gold = 0, gems = 0 }, goldMult = 1, gemMult = 1, luck = 0 },
	{ id = "aprendiz", name = "Aprendiz", minLevel = 10, cost = { gold = 500, gems = 0 }, goldMult = 1.15, gemMult = 1.1, luck = 0.05 },
	{ id = "guerrero", name = "Guerrero", minLevel = 20, cost = { gold = 2000, gems = 10 }, goldMult = 1.35, gemMult = 1.25, luck = 0.1 },
	{ id = "veterano", name = "Veterano", minLevel = 28, cost = { gold = 4500, gems = 22 }, goldMult = 1.48, gemMult = 1.37, luck = 0.14 },
	{ id = "maestro", name = "Maestro", minLevel = 35, cost = { gold = 8000, gems = 40 }, goldMult = 1.6, gemMult = 1.5, luck = 0.18 },
	{ id = "elite", name = "Élite", minLevel = 42, cost = { gold = 14000, gems = 70 }, goldMult = 1.8, gemMult = 1.75, luck = 0.24 },
	{ id = "leyenda", name = "Leyenda", minLevel = 50, cost = { gold = 25000, gems = 120 }, goldMult = 2, gemMult = 2, luck = 0.3 },
	{ id = "campeon", name = "Campeón", minLevel = 62, cost = { gold = 45000, gems = 200 }, goldMult = 2.3, gemMult = 2.15, luck = 0.36 },
	{ id = "mitico", name = "Mítico", minLevel = 78, cost = { gold = 80000, gems = 350 }, goldMult = 2.65, gemMult = 2.3, luck = 0.42 },
	{ id = "divino", name = "Divino", minLevel = 100, cost = { gold = 150000, gems = 600 }, goldMult = 3, gemMult = 2.4, luck = 0.5 },
}

return table.freeze(RANKS)
