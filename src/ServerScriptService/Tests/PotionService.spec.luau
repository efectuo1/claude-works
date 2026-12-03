--!strict
-- Servicio de pociones: compra con gemas u oro, uso, duración y poción activa.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Result = require(ReplicatedStorage.Shared.Util.Result)
local Items = require(ReplicatedStorage.Shared.Definitions.Items)
local PotionService = require(ServerScriptService.Potions.PotionService)
local TestHarness = require(ServerScriptService.Tests.TestHarness)
local expect = TestHarness.expect

type World = {
	gold: number,
	gems: number,
	now: number,
	durationMult: number,
	inventory: { [string]: number },
	inventoryFull: boolean,
	changes: number,
}

local function newHarness(gold: number, gems: number)
	local world: World = { gold = gold, gems = gems, now = 0, durationMult = 1, inventory = {}, inventoryFull = false, changes = 0 }
	local service = PotionService.new({
		items = Items,
		inventory = {
			add = function(_userId: number, itemId: string, quantity: number): Result.Result<number>
				if world.inventoryFull then
					return Result.err("stack_full")
				end
				world.inventory[itemId] = (world.inventory[itemId] or 0) + quantity
				return Result.ok(world.inventory[itemId])
			end,
			remove = function(_userId: number, itemId: string, quantity: number): Result.Result<number>
				if (world.inventory[itemId] or 0) < quantity then
					return Result.err("item_insuficiente")
				end
				world.inventory[itemId] -= quantity
				return Result.ok(world.inventory[itemId])
			end,
			count = function(_userId: number, itemId: string): number
				return world.inventory[itemId] or 0
			end,
		},
		wallet = {
			spendGems = function(_userId: number, gems: number): Result.Result<boolean>
				if world.gems < gems then
					return Result.err("gemas_insuficientes")
				end
				world.gems -= gems
				return Result.ok(true)
			end,
			grantGems = function(_userId: number, gems: number, _source: string): Result.Result<any>
				world.gems += gems
				return Result.ok(true)
			end,
			spendGold = function(_userId: number, gold: number): Result.Result<boolean>
				if world.gold < gold then
					return Result.err("oro_insuficiente")
				end
				world.gold -= gold
				return Result.ok(true)
			end,
			grantGold = function(_userId: number, gold: number, _source: string): Result.Result<any>
				world.gold += gold
				return Result.ok(true)
			end,
		},
		durationMultiplier = function(_userId: number): number
			return world.durationMult
		end,
		now = function(): number
			return world.now
		end,
		onChanged = function(_userId: number)
			world.changes += 1
		end,
	})
	return service, world
end

return {
	run = function(): boolean
		return TestHarness.run("PotionService", {
			["una poción de gemas se paga con gemas"] = function()
				local service, world = newHarness(0, 100)
				local result = service.buy(1, "xp_potion_10")
				expect(result.ok, "debe comprarse")
				expect(world.gems == 60 and world.gold == 0, `xp_potion_10 cuesta 40 gemas y quedan {world.gems}`)
				expect(world.inventory.xp_potion_10 == 1, "debe quedar en la mochila")
			end,

			["una poción de oro se paga con oro y no toca las gemas"] = function()
				local service, world = newHarness(3000, 50)
				local result = service.buy(1, "xp_potion_5")
				expect(result.ok, "debe comprarse")
				expect(world.gold == 500 and world.gems == 50, `xp_potion_5 cuesta 2500 de oro y quedan {world.gold} y {world.gems} gemas`)
			end,

			["sin saldo no se compra ni se añade nada"] = function()
				local service, world = newHarness(100, 10)
				local gems = service.buy(1, "xp_potion_10")
				expect(not gems.ok and gems.error == "gemas_insuficientes", "faltan gemas")
				local gold = service.buy(1, "xp_potion_5")
				expect(not gold.ok and gold.error == "oro_insuficiente", "falta oro")
				expect(next(world.inventory) == nil, "la mochila queda vacía")
				expect(world.gold == 100 and world.gems == 10, "no se cobra nada")
			end,

			["si no cabe en la mochila se devuelve lo gastado"] = function()
				local service, world = newHarness(3000, 100)
				world.inventoryFull = true
				local gems = service.buy(1, "xp_potion_10")
				expect(not gems.ok and gems.error == "stack_full", "debe fallar por mochila llena")
				expect(world.gems == 100, "las gemas vuelven")
				local gold = service.buy(1, "xp_potion_5")
				expect(not gold.ok, "también falla")
				expect(world.gold == 3000, "el oro vuelve")
			end,

			["un objeto que no es poción no se compra ni se usa"] = function()
				local service = newHarness(1e6, 1e6)
				local buy = service.buy(1, "ember_shard")
				expect(not buy.ok and buy.error == "no_es_pocion", "no se compra")
				local use = service.use(1, "ember_shard")
				expect(not use.ok and use.error == "no_es_pocion", "no se usa")
			end,

			["sin poción en la mochila no se puede usar"] = function()
				local service = newHarness(0, 0)
				local result = service.use(1, "xp_potion_10")
				expect(not result.ok and result.error == "sin_pocion", "no hay ninguna")
			end,

			["usar una poción la gasta y la deja activa con su tipo y valor"] = function()
				local service, world = newHarness(0, 100)
				service.buy(1, "gold_potion_10")
				local used = service.use(1, "gold_potion_10")
				expect(used.ok and used.value == 600, "dura 600 s desde el segundo 0")
				expect((world.inventory.gold_potion_10 or 0) == 0, "se gasta de la mochila")
				local active = service.activeFor(1)
				expect(active ~= nil and active.kind == "gold" and active.multiplier == 2 and active.endsAt == 600, "oro x2 hasta el 600")
				expect(world.changes >= 1, "debe avisar para publicar el estado")
			end,

			["sin poción usada no hay poción activa"] = function()
				local service = newHarness(0, 0)
				expect(service.activeFor(1) == nil, "ninguna activa")
				expect(service.queuedFor(1) == 0, "ninguna en cola")
			end,

			["la poción caduca"] = function()
				local service, world = newHarness(0, 100)
				service.buy(1, "xp_potion_10")
				service.use(1, "xp_potion_10")
				world.now = 601
				expect(service.activeFor(1) == nil, "a los 601 s ya no hay poción")
			end,

			["el pase o la mejora de duración alargan la poción"] = function()
				local service, world = newHarness(0, 100)
				world.durationMult = 1.5
				service.buy(1, "xp_potion_10")
				local used = service.use(1, "xp_potion_10")
				expect(used.ok and used.value == 900, `600 s x1.5 deben ser 900 y son {used.ok and used.value}`)
			end,

			["dos pociones iguales suman tiempo"] = function()
				local service = newHarness(0, 200)
				service.buy(1, "xp_potion_10")
				service.buy(1, "xp_potion_10")
				service.use(1, "xp_potion_10")
				service.use(1, "xp_potion_10")
				local active = service.activeFor(1)
				expect(active ~= nil and active.endsAt == 1200, "10 + 10 minutos")
				expect(service.queuedFor(1) == 0, "no hay cola")
			end,

			["una poción de otro tipo espera en cola"] = function()
				local service = newHarness(0, 200)
				service.buy(1, "xp_potion_10")
				service.buy(1, "luck_potion_10")
				service.use(1, "xp_potion_10")
				service.use(1, "luck_potion_10")
				local active = service.activeFor(1)
				expect(active ~= nil and active.kind == "xp", "sigue la de XP")
				expect(service.queuedFor(1) == 1, "la de suerte espera")
			end,

			["guardar y restaurar conserva la poción activa"] = function()
				local service, world = newHarness(0, 100)
				service.buy(1, "gem_potion_10")
				service.use(1, "gem_potion_10")
				world.now = 100
				local saved = service.snapshot(1)
				service.releasePlayer(1)
				expect(service.activeFor(1) == nil, "al salir no queda estado")
				world.now = 5000
				service.restore(1, saved)
				local active = service.activeFor(1)
				expect(active ~= nil and active.kind == "gems" and active.multiplier == 1.5 and active.endsAt == 5500, "quedaban 500 s")
			end,
		})
	end,
}
