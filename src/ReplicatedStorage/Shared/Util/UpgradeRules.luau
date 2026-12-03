--!strict
--[[
	Reglas de las mejoras permanentes. Lógica pura, sin Roblox: la usan el servidor (comprar, aplicar efectos)
	y el cliente (mostrar nivel, coste y efecto). Las definiciones están en Definitions/Upgrades.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Upgrades = require(ReplicatedStorage.Shared.Definitions.Upgrades)
local Result = require(ReplicatedStorage.Shared.Util.Result)
local Perks = require(ReplicatedStorage.Shared.Util.Perks)

export type Levels = { [string]: number }
export type Purchase = { cost: number, currency: string }

local UpgradeRules = {}

local BY_ID: { [string]: Upgrades.UpgradeDef } = {}
for _, def in Upgrades do
	BY_ID[def.id] = def
end

function UpgradeRules.find(id: string): Upgrades.UpgradeDef?
	return BY_ID[id]
end

-- Nivel guardado, siempre entero y entre 0 y el máximo. Un id desconocido o un dato raro vale 0.
function UpgradeRules.levelOf(levels: Levels, id: string): number
	local def = BY_ID[id]
	local stored = levels[id]
	if def == nil or type(stored) ~= "number" then
		return 0
	end
	return math.clamp(math.floor(stored), 0, def.maxLevel)
end

-- Lo que cuesta comprar el nivel siguiente a `level`.
function UpgradeRules.cost(def: Upgrades.UpgradeDef, level: number): number
	return math.floor(def.baseCost * def.growth ^ level + 0.5)
end

-- Solo valida: no descuenta nada. Quien aplica el coste es UpgradeService.
function UpgradeRules.canBuy(def: Upgrades.UpgradeDef, level: number, gold: number, gems: number): Result.Result<Purchase>
	if level >= def.maxLevel then
		return Result.err("nivel_maximo")
	end
	local cost = UpgradeRules.cost(def, level)
	if def.currency == "gold" then
		if gold < cost then
			return Result.err("oro_insuficiente")
		end
	else
		if gems < cost then
			return Result.err("gemas_insuficientes")
		end
	end
	return Result.ok({ cost = cost, currency = def.currency })
end

-- Efecto de una mejora a un nivel. Multiplicadores: 1 + perLevel * nivel. Suma (suerte, descuento): perLevel * nivel.
local ADDITIVE: { [string]: boolean } = { luck = true, rankDiscount = true }

local function effectOf(def: Upgrades.UpgradeDef, level: number): Perks.Effect
	local amount = def.effect.perLevel * level
	local effect: any = {}
	effect[def.effect.field] = if ADDITIVE[def.effect.field] then amount else 1 + amount
	return effect :: Perks.Effect
end

-- Suma de todas las mejoras compradas, en forma de Perks para combinarla con pases y pociones.
function UpgradeRules.effects(levels: Levels): Perks.Perks
	local list: { Perks.Effect } = {}
	for _, def in Upgrades do
		local level = UpgradeRules.levelOf(levels, def.id)
		if level > 0 then
			table.insert(list, effectOf(def, level))
		end
	end
	return Perks.combine(list)
end

-- "+20 % de XP", "-6 % en el coste de rango". Con nivel 0 sale 0 %.
function UpgradeRules.effectText(def: Upgrades.UpgradeDef, level: number): string
	local percent = math.floor(def.effect.perLevel * level * 100 + 0.5)
	local sign = if def.effect.field == "rankDiscount" then "-" else "+"
	return `{sign}{percent} % {def.effectLabel}`
end

return table.freeze(UpgradeRules)
