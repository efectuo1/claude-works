--!strict
-- Coherencia de los catálogos: pociones, pases, mejoras y rangos. Cazan errores de datos al arrancar Studio.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Shared = ReplicatedStorage.Shared
local Items = require(Shared.Definitions.Items)
local Potions = require(Shared.Definitions.Potions)
local Shop = require(Shared.Definitions.Shop)
local Upgrades = require(Shared.Definitions.Upgrades)
local Ranks = require(Shared.Definitions.Ranks)
local Perks = require(Shared.Util.Perks)
local TestHarness = require(ServerScriptService.Tests.TestHarness)
local expect = TestHarness.expect

local POTION_KINDS: { [string]: boolean } = { xp = true, gold = true, gems = true, luck = true }
local PERK_FIELDS: { [string]: boolean } = {
	goldMult = true,
	gemMult = true,
	luck = true,
	xpMult = true,
	bossMult = true,
	dailyMult = true,
	rankDiscount = true,
	potionDuration = true,
}
local UPGRADE_CURRENCIES: { [string]: boolean } = { gold = true, gems = true }

return {
	run = function(): boolean
		return TestHarness.run("Catalogs", {
			["cada poción tiene su ítem de mochila"] = function()
				for id, potion in Potions do
					expect(potion.id == id, `la clave y el id no coinciden: {id}`)
					local item = Items[id]
					expect(item ~= nil, `falta el ítem de {id}`)
					expect(item ~= nil and item.category == "pocion", `{id} debe ser de categoría pocion`)
				end
			end,

			["cada poción tiene un solo precio, en gemas o en oro"] = function()
				for id, potion in Potions do
					local hasGems, hasGold = potion.gemPrice ~= nil, potion.goldPrice ~= nil
					expect(hasGems ~= hasGold, `{id} debe tener gemPrice o goldPrice, uno solo`)
					local price = potion.gemPrice or potion.goldPrice or 0
					expect(price > 0 and price % 1 == 0, `{id} tiene un precio inválido`)
				end
			end,

			["cada poción tiene un tipo conocido, un valor que mejora y una duración útil"] = function()
				for id, potion in Potions do
					expect(POTION_KINDS[potion.kind] == true, `{id} tiene un tipo desconocido: {potion.kind}`)
					expect(potion.multiplier > 1, `{id} debe mejorar algo (valor mayor que 1)`)
					expect(potion.durationSeconds >= 60, `{id} dura menos de un minuto`)
				end
			end,

			["las pociones tienen un orden único"] = function()
				local seen: { [number]: boolean } = {}
				for id, potion in Potions do
					expect(not seen[potion.order], `orden repetido en {id}: {potion.order}`)
					seen[potion.order] = true
				end
			end,

			["los pases tienen ids únicos y precio"] = function()
				local seen: { [string]: boolean } = {}
				for _, pass in Shop.GAMEPASSES do
					expect(not seen[pass.id], `pase repetido: {pass.id}`)
					seen[pass.id] = true
					expect(pass.price > 0, `{pass.id} sin precio`)
				end
			end,

			["cada pase tiene un efecto válido o es un paquete"] = function()
				for _, pass in Shop.GAMEPASSES do
					if pass.includes ~= nil then
						for _, includedId in pass.includes do
							local found = false
							for _, other in Shop.GAMEPASSES do
								found = found or other.id == includedId
							end
							expect(found, `el paquete {pass.id} incluye un pase que no existe: {includedId}`)
						end
						continue
					end
					local count = 0
					for field, value in pass.perk do
						count += 1
						expect(PERK_FIELDS[field] == true, `{pass.id}: efecto desconocido {field}`)
						expect(type(value) == "number" and value > 0, `{pass.id}: valor inválido en {field}`)
					end
					expect(count > 0, `{pass.id} no tiene ningún efecto`)
				end
			end,

			["los multiplicadores de los pases mejoran y los límites se respetan"] = function()
				for _, pass in Shop.GAMEPASSES do
					local perk = pass.perk
					for _, field in { "goldMult", "gemMult", "xpMult", "bossMult", "dailyMult", "potionDuration" } do
						local value = (perk :: any)[field]
						expect(value == nil or value >= 1, `{pass.id}: {field} debe ser 1 o más`)
					end
					expect((perk.luck or 0) <= Perks.LUCK_CAP, `{pass.id}: la suerte pasa del tope`)
					expect((perk.rankDiscount or 0) <= Perks.DISCOUNT_CAP, `{pass.id}: el descuento pasa del tope`)
				end
			end,

			["cada pase se puede dibujar: tiene dibujo vectorial o imagen del kit"] = function()
				for _, pass in Shop.GAMEPASSES do
					expect(pass.glyph ~= nil or pass.icon ~= nil, `{pass.id} no tiene glyph ni icon`)
				end
			end,

			["las mejoras tienen ids únicos y datos válidos"] = function()
				local seen: { [string]: boolean } = {}
				for _, def in Upgrades do
					expect(not seen[def.id], `mejora repetida: {def.id}`)
					seen[def.id] = true
					expect(UPGRADE_CURRENCIES[def.currency] == true, `{def.id}: moneda desconocida {def.currency}`)
					expect(def.baseCost > 0 and def.growth > 1 and def.maxLevel >= 1, `{def.id}: coste, crecimiento o nivel máximo inválidos`)
					expect(PERK_FIELDS[def.effect.field] == true, `{def.id}: efecto desconocido {def.effect.field}`)
					expect(def.effect.perLevel > 0, `{def.id}: cada nivel debe dar algo`)
				end
			end,

			["las mejoras al máximo no pasan los topes de suerte y descuento"] = function()
				for _, def in Upgrades do
					local total = def.effect.perLevel * def.maxLevel
					if def.effect.field == "luck" then
						expect(total <= Perks.LUCK_CAP, `{def.id}: la suerte al máximo pasa del tope`)
					elseif def.effect.field == "rankDiscount" then
						expect(total <= Perks.DISCOUNT_CAP, `{def.id}: el descuento al máximo pasa del tope`)
					end
				end
			end,

			["el rango no se puede comprar con un descuento que lo deje gratis"] = function()
				for _, rank in Ranks do
					if rank.cost.gold > 0 then
						local floor = math.floor(rank.cost.gold * (1 - Perks.DISCOUNT_CAP) + 0.5)
						expect(floor > 0, `{rank.id} saldría gratis con el descuento máximo`)
					end
				end
			end,
		})
	end,
}
