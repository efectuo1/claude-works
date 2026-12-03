--!strict
-- Mejoras permanentes: reglas (coste, tope, efecto) y servicio de compra.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Upgrades = require(ReplicatedStorage.Shared.Definitions.Upgrades)
local UpgradeRules = require(ReplicatedStorage.Shared.Util.UpgradeRules)
local UpgradeService = require(ServerScriptService.Upgrades.UpgradeService)
local ProfileSchema = require(ServerScriptService.Persistence.ProfileSchema)
local TestHarness = require(ServerScriptService.Tests.TestHarness)
local expect = TestHarness.expect

local function near(a: number, b: number): boolean
	return math.abs(a - b) < 1e-9
end

local function definition(id: string): Upgrades.UpgradeDef
	local def = UpgradeRules.find(id)
	if def == nil then
		error(`mejora sin definir en la prueba: {id}`, 2)
	end
	return def
end

-- Perfil falso en memoria. Devuelve el servicio, el perfil y cuántas veces se avisó de un cambio.
local function newHarness(gold: number, gems: number)
	local profile = ProfileSchema.defaults()
	profile.gold = gold
	profile.gems = gems
	local counter = { changes = 0 }
	local service = UpgradeService.new({
		getProfile = function(userId: number): ProfileSchema.ProfileData?
			return if userId == 1 then profile else nil
		end,
		onChanged = function(_userId: number, _data: ProfileSchema.ProfileData)
			counter.changes += 1
		end,
	})
	return service, profile, counter
end

return {
	run = function(): boolean
		return TestHarness.run("Upgrades", {
			["el nivel 1 cuesta el coste base y cada nivel cuesta más"] = function()
				local def = definition("entrenamiento")
				expect(UpgradeRules.cost(def, 0) == def.baseCost, "el primer nivel cuesta el coste base")
				for level = 1, def.maxLevel - 1 do
					expect(UpgradeRules.cost(def, level) > UpgradeRules.cost(def, level - 1), `el nivel {level + 1} debe costar más que el anterior`)
				end
			end,

			["el nivel guardado se limita al máximo y a cero"] = function()
				expect(UpgradeRules.levelOf({ entrenamiento = 999 }, "entrenamiento") == 10, "no pasa del máximo")
				expect(UpgradeRules.levelOf({ entrenamiento = -3 }, "entrenamiento") == 0, "no baja de 0")
				expect(UpgradeRules.levelOf({}, "entrenamiento") == 0, "sin dato es 0")
				expect(UpgradeRules.levelOf({ inventada = 5 }, "inventada") == 0, "una mejora desconocida vale 0")
			end,

			["no se compra sin oro o sin gemas, según la moneda"] = function()
				local gold = UpgradeRules.canBuy(definition("entrenamiento"), 0, 0, 999999)
				expect(not gold.ok and gold.error == "oro_insuficiente", "entrenamiento cuesta oro")
				local gems = UpgradeRules.canBuy(definition("fortuna"), 0, 999999, 0)
				expect(not gems.ok and gems.error == "gemas_insuficientes", "fortuna cuesta gemas")
			end,

			["en el nivel máximo no se puede comprar más"] = function()
				local def = definition("fortuna")
				local result = UpgradeRules.canBuy(def, def.maxLevel, 1e9, 1e9)
				expect(not result.ok and result.error == "nivel_maximo", "debe rechazar el nivel máximo")
			end,

			["sin mejoras el efecto es neutro"] = function()
				local p = UpgradeRules.effects({})
				expect(p.xpMult == 1 and p.goldMult == 1 and p.luck == 0 and p.rankDiscount == 0 and p.potionDuration == 1, "todo neutro")
			end,

			["cada nivel suma su parte al efecto"] = function()
				local xp = UpgradeRules.effects({ entrenamiento = 4 })
				expect(near(xp.xpMult, 1.2), `4 niveles de +5 % dan x1.2 y dan {xp.xpMult}`)
				local luck = UpgradeRules.effects({ fortuna = 10 })
				expect(near(luck.luck, 0.15), `10 niveles de +1.5 % dan 0.15 y dan {luck.luck}`)
				local discount = UpgradeRules.effects({ negociante = 5 })
				expect(near(discount.rankDiscount, 0.1), "5 niveles de 2 % dan 10 %")
				local potion = UpgradeRules.effects({ alquimia = 6 })
				expect(near(potion.potionDuration, 1.3), "6 niveles de +5 % dan x1.3")
			end,

			["varias mejoras se combinan sin pisarse"] = function()
				local p = UpgradeRules.effects({ entrenamiento = 2, botin = 5, cazagemas = 1 })
				expect(near(p.xpMult, 1.1) and near(p.goldMult, 1.2) and near(p.gemMult, 1.04), "XP, oro y gemas a la vez")
			end,

			["el texto del efecto dice el signo y el porcentaje"] = function()
				expect(UpgradeRules.effectText(definition("entrenamiento"), 4) == "+20 % de XP", UpgradeRules.effectText(definition("entrenamiento"), 4))
				expect(UpgradeRules.effectText(definition("negociante"), 3) == "-6 % en el coste de rango", UpgradeRules.effectText(definition("negociante"), 3))
				expect(UpgradeRules.effectText(definition("botin"), 0) == "+0 % de oro", "nivel 0 sale 0 %")
			end,

			["comprar con oro descuenta oro y sube el nivel"] = function()
				local service, profile, counter = newHarness(5000, 7)
				local result = service.buy(1, "entrenamiento")
				expect(result.ok and result.value.level == 1 and result.value.cost == 1200 and result.value.currency == "gold", "primer nivel de entrenamiento")
				expect(profile.gold == 3800 and profile.gems == 7, "solo se descuenta el oro")
				expect(profile.upgrades.entrenamiento == 1, "el nivel queda en el perfil")
				expect(counter.changes == 1, "debe avisarse del cambio")
			end,

			["comprar con gemas descuenta gemas y no oro"] = function()
				local service, profile = newHarness(100, 20)
				local result = service.buy(1, "fortuna")
				expect(result.ok and result.value.cost == 8 and result.value.currency == "gems", "primer nivel de fortuna")
				expect(profile.gems == 12 and profile.gold == 100, "solo se descuentan gemas")
			end,

			["si no alcanza, no se toca nada"] = function()
				local service, profile, counter = newHarness(1000, 0)
				local result = service.buy(1, "entrenamiento")
				expect(not result.ok and result.error == "oro_insuficiente", "faltan 200 de oro")
				expect(profile.gold == 1000 and profile.upgrades.entrenamiento == nil, "el perfil queda igual")
				expect(counter.changes == 0, "no hay aviso si no hubo cambio")
			end,

			["cada compra sube un nivel y el coste crece"] = function()
				local service, profile = newHarness(1e6, 0)
				service.buy(1, "entrenamiento")
				local second = service.buy(1, "entrenamiento")
				expect(second.ok and second.value.level == 2 and second.value.cost == UpgradeRules.cost(definition("entrenamiento"), 1), "el segundo nivel cuesta lo que dice la regla")
				expect(profile.upgrades.entrenamiento == 2, "dos niveles")
			end,

			["no se pasa del nivel máximo comprando"] = function()
				local service, profile = newHarness(1e9, 0)
				local def = definition("entrenamiento")
				for _ = 1, def.maxLevel do
					expect(service.buy(1, "entrenamiento").ok, "hasta el máximo se compra")
				end
				local goldBefore = profile.gold
				local extra = service.buy(1, "entrenamiento")
				expect(not extra.ok and extra.error == "nivel_maximo", "el siguiente se rechaza")
				expect(profile.gold == goldBefore, "no se cobra el rechazado")
			end,

			["una mejora desconocida o sin perfil se rechaza"] = function()
				local service = newHarness(1e6, 1e6)
				local unknown = service.buy(1, "inventada")
				expect(not unknown.ok and unknown.error == "mejora_desconocida", "id inventado")
				local noProfile = service.buy(2, "entrenamiento")
				expect(not noProfile.ok and noProfile.error == "profile_not_loaded", "jugador sin perfil")
			end,

			["el efecto del servicio refleja lo comprado"] = function()
				local service = newHarness(1e6, 1e6)
				service.buy(1, "entrenamiento")
				service.buy(1, "entrenamiento")
				expect(near(service.effects(1).xpMult, 1.1), "dos niveles dan x1.1")
				expect(service.effects(2).xpMult == 1, "sin perfil no hay efecto")
			end,

			["los niveles que devuelve el servicio son una copia"] = function()
				local service, profile = newHarness(1e6, 0)
				service.buy(1, "entrenamiento")
				local copy = service.levels(1)
				copy.entrenamiento = 99
				expect(profile.upgrades.entrenamiento == 1, "cambiar la copia no cambia el perfil")
			end,
		})
	end,
}
