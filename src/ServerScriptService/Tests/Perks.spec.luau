--!strict
-- Efectos del jugador (pases, pociones, mejoras) y textos de pociones.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Perks = require(ReplicatedStorage.Shared.Util.Perks)
local PotionInfo = require(ReplicatedStorage.Shared.Util.PotionInfo)
local Shop = require(ReplicatedStorage.Shared.Definitions.Shop)
local TestHarness = require(ServerScriptService.Tests.TestHarness)
local expect = TestHarness.expect

local function near(a: number, b: number): boolean
	return math.abs(a - b) < 1e-9
end

local function ownsOnly(id: string): (string) -> boolean
	return function(passId: string): boolean
		return passId == id
	end
end

return {
	run = function(): boolean
		return TestHarness.run("Perks", {
			["sin efectos todo es neutro"] = function()
				local p = Perks.combine({})
				expect(p.goldMult == 1 and p.gemMult == 1 and p.xpMult == 1 and p.bossMult == 1 and p.dailyMult == 1 and p.potionDuration == 1, "los multiplicadores deben ser 1")
				expect(p.luck == 0 and p.rankDiscount == 0, "la suerte y el descuento deben ser 0")
			end,

			["los multiplicadores se multiplican y la suerte se suma"] = function()
				local p = Perks.combine({ { goldMult = 2, xpMult = 2 }, { goldMult = 1.5, luck = 0.1 }, { luck = 0.2 } })
				expect(near(p.goldMult, 3), `oro x2 por x1.5 debe dar 3 y da {p.goldMult}`)
				expect(near(p.xpMult, 2), "el XP debe quedar en 2")
				expect(near(p.luck, 0.3), `la suerte debe sumar 0.3 y da {p.luck}`)
			end,

			["la suerte y el descuento tienen tope"] = function()
				local p = Perks.combine({ { luck = 0.8, rankDiscount = 0.3 }, { luck = 0.8, rankDiscount = 0.3 } })
				expect(p.luck == Perks.LUCK_CAP, "la suerte no pasa del tope")
				expect(p.rankDiscount == Perks.DISCOUNT_CAP, "el descuento no pasa del tope")
			end,

			["sin pases los efectos son neutros"] = function()
				local p = Perks.fromPasses(Shop.GAMEPASSES, function(_id: string): boolean
					return false
				end)
				expect(p.xpMult == 1 and p.bossMult == 1 and p.dailyMult == 1 and p.potionDuration == 1 and p.rankDiscount == 0, "sin pases todo es neutro")
			end,

			["cada pase nuevo da su efecto y solo ese"] = function()
				local xp = Perks.fromPasses(Shop.GAMEPASSES, ownsOnly("xp_x2"))
				expect(xp.xpMult == 2 and xp.goldMult == 1 and xp.bossMult == 1, "xp_x2 duplica solo el XP")
				local rank = Perks.fromPasses(Shop.GAMEPASSES, ownsOnly("descuento_rango"))
				expect(rank.rankDiscount == 0.25 and rank.xpMult == 1, "descuento_rango da 25 % solo al rango")
				local daily = Perks.fromPasses(Shop.GAMEPASSES, ownsOnly("regalo_x2"))
				expect(daily.dailyMult == 2 and daily.goldMult == 1, "regalo_x2 duplica solo el regalo diario")
				local boss = Perks.fromPasses(Shop.GAMEPASSES, ownsOnly("botin_jefes"))
				expect(boss.bossMult == 2 and boss.goldMult == 1, "botin_jefes duplica solo el botín de jefes")
				local potion = Perks.fromPasses(Shop.GAMEPASSES, ownsOnly("alquimista"))
				expect(potion.potionDuration == 1.5 and potion.xpMult == 1, "alquimista alarga solo las pociones")
			end,

			["una poción de XP da XP y no toca el oro"] = function()
				local effect = Perks.fromPotion("xp", 2)
				expect(effect.xpMult == 2 and effect.goldMult == nil, "solo XP")
			end,

			["cada tipo de poción mejora lo suyo"] = function()
				expect(Perks.fromPotion("gold", 2).goldMult == 2, "oro")
				expect(Perks.fromPotion("gems", 1.5).gemMult == 1.5, "gemas")
			end,

			["la poción de suerte suma la diferencia sobre 1"] = function()
				local effect = Perks.fromPotion("luck", 1.25)
				expect(effect.luck ~= nil and near(effect.luck, 0.25), "x1.25 son +25 % de suerte")
			end,

			["un tipo de poción desconocido no hace nada"] = function()
				expect(next(Perks.fromPotion("fruta", 3)) == nil, "no debe dar ningún efecto")
				expect(next(Perks.fromPotion(nil, 3)) == nil, "sin tipo tampoco")
			end,

			["los textos de poción dicen el efecto"] = function()
				expect(PotionInfo.effectText("xp", 2) == "XP x2", "XP")
				expect(PotionInfo.effectText("gold", 2) == "Oro x2", "oro")
				expect(PotionInfo.effectText("gems", 1.5) == "Gemas x1.5", "gemas")
				expect(PotionInfo.effectText("luck", 1.25) == "Suerte +25 %", "suerte")
			end,

			["la descripción y el título incluyen el tiempo"] = function()
				local potion = { kind = "xp", multiplier = 2, durationSeconds = 600 }
				expect(PotionInfo.describe(potion) == "XP x2 durante 10 min", `descripción: {PotionInfo.describe(potion)}`)
				expect(PotionInfo.title(potion) == "XP X2 · 10 MIN", `título: {PotionInfo.title(potion)}`)
			end,
		})
	end,
}
