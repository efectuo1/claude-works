--!strict
--[[
	Textos de las pociones, compartidos entre servidor (mochila) y cliente (tienda, HUD).
	Lógica pura. El valor de cada poción viaja en `multiplier`: x2 para XP, oro y gemas;
	para la suerte, 1.25 significa +25 %.
]]

local PotionInfo = {}

export type Described = { kind: string, multiplier: number, durationSeconds: number }

local KIND_NAMES: { [string]: string } = {
	xp = "XP",
	gold = "Oro",
	gems = "Gemas",
	luck = "Suerte",
}

function PotionInfo.kindName(kind: string): string
	return KIND_NAMES[kind] or kind
end

-- "XP x2", "Oro x2", "Gemas x1.5" o "Suerte +25 %".
function PotionInfo.effectText(kind: string, multiplier: number): string
	if kind == "luck" then
		return string.format("Suerte +%d %%", math.floor((multiplier - 1) * 100 + 0.5))
	end
	return `{PotionInfo.kindName(kind)} x{multiplier}`
end

function PotionInfo.minutes(durationSeconds: number): number
	return math.floor(durationSeconds / 60)
end

-- "XP x2 durante 10 min".
function PotionInfo.describe(potion: Described): string
	return `{PotionInfo.effectText(potion.kind, potion.multiplier)} durante {PotionInfo.minutes(potion.durationSeconds)} min`
end

-- Título corto de tarjeta: "XP X2 · 10 MIN".
function PotionInfo.title(potion: Described): string
	return string.upper(PotionInfo.effectText(potion.kind, potion.multiplier)) .. ` · {PotionInfo.minutes(potion.durationSeconds)} MIN`
end

return table.freeze(PotionInfo)
