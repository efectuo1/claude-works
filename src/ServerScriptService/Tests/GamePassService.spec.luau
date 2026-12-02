--!strict
local ServerScriptService = game:GetService("ServerScriptService")
local GamePassService = require(ServerScriptService.Monetization.GamePassService)
local TestHarness = require(ServerScriptService.Tests.TestHarness)
local expect = TestHarness.expect

local CATALOG = {
	{ id = "oro_x2", title = "Oro x2", desc = "", price = 1, gamePassId = 5, perk = { goldMult = 2 } },
	{ id = "sin_id", title = "Sin ID", desc = "", price = 1, gamePassId = 0, perk = { luck = 0.1 } },
}

return {
	run = function(): boolean
		return TestHarness.run("GamePassService", {
			["un pase comprado en Roblox da su efecto"] = function()
				local service = GamePassService.new(function(_userId: number, gamePassId: number): boolean
					return gamePassId == 5
				end, CATALOG)
				service.refresh(1)
				expect(service.owns(1, "oro_x2"), "debe figurar como comprado")
				expect(service.perksFor(1).goldMult == 2, "debe dar oro x2")
			end,

			["sin pase comprado los efectos son neutros"] = function()
				local service = GamePassService.new(function(): boolean
					return false
				end, CATALOG)
				service.refresh(1)
				expect(not service.owns(1, "oro_x2"), "no debe figurar como comprado")
				expect(service.perksFor(1).goldMult == 1, "sin pase el oro es x1")
			end,

			["un pase sin ID no se pregunta ni cuenta como comprado"] = function()
				local asked = false
				local service = GamePassService.new(function(_userId: number, gamePassId: number): boolean
					if gamePassId == 0 then
						asked = true
					end
					return true
				end, CATALOG)
				service.refresh(1)
				expect(not asked, "no debe preguntar por el ID 0")
				expect(not service.owns(1, "sin_id"), "un pase sin ID no es comprable")
			end,

			["un paquete cuenta como tener los pases que incluye, sin duplicar efectos"] = function()
				local bundleCatalog = {
					{ id = "oro_x2", title = "Oro x2", desc = "", price = 1, gamePassId = 5, perk = { goldMult = 2 } },
					{ id = "suerte", title = "Suerte", desc = "", price = 1, gamePassId = 6, perk = { luck = 0.1 } },
					{ id = "paquete", title = "Paquete", desc = "", price = 1, gamePassId = 7, perk = {}, includes = { "oro_x2", "suerte" } },
				}
				local service = GamePassService.new(function(_userId: number, gamePassId: number): boolean
					return gamePassId == 7
				end, bundleCatalog)
				service.refresh(1)
				expect(service.owns(1, "oro_x2"), "el paquete incluye el pase de oro")
				expect(service.owns(1, "suerte"), "el paquete incluye el pase de suerte")
				expect(service.perksFor(1).goldMult == 2, "el oro sale x2, no x4")
				expect(math.abs(service.perksFor(1).luck - 0.1) < 1e-9, "la suerte no se cuenta dos veces")
			end,

			["un paquete no se regala a quien solo tiene un pase suelto"] = function()
				local bundleCatalog = {
					{ id = "oro_x2", title = "Oro x2", desc = "", price = 1, gamePassId = 5, perk = { goldMult = 2 } },
					{ id = "suerte", title = "Suerte", desc = "", price = 1, gamePassId = 6, perk = { luck = 0.1 } },
					{ id = "paquete", title = "Paquete", desc = "", price = 1, gamePassId = 7, perk = {}, includes = { "oro_x2", "suerte" } },
				}
				local service = GamePassService.new(function(_userId: number, gamePassId: number): boolean
					return gamePassId == 5
				end, bundleCatalog)
				service.refresh(1)
				expect(service.owns(1, "oro_x2"), "tiene el pase suelto")
				expect(not service.owns(1, "suerte"), "no tiene el otro pase")
				expect(not service.owns(1, "paquete"), "no tiene el paquete")
			end,

			["el catálogo real: el ahorro del paquete es verdadero"] = function()
				local Shop = require(game:GetService("ReplicatedStorage").Shared.Definitions.Shop)
				for _, pass in Shop.GAMEPASSES do
					if pass.includes ~= nil then
						expect(pass.oldPrice == Shop.includedTotal(pass), "oldPrice debe ser la suma de los pases incluidos")
						expect(pass.price < (pass.oldPrice or 0), "el paquete debe costar menos que la suma")
					end
				end
			end,

			["al olvidar a un jugador se borran sus pases"] = function()
				local service = GamePassService.new(function(): boolean
					return true
				end, CATALOG)
				service.refresh(1)
				service.forget(1)
				expect(not service.owns(1, "oro_x2"), "tras olvidar no debe quedar nada")
			end,

			["si la consulta a Roblox falla, cuenta como no comprado"] = function()
				local fake = { UserOwnsGamePassAsync = function(): boolean
					error("sin servicios de API")
				end }
				local check = GamePassService.robuxCheck(fake :: any)
				expect(check(1, 5) == false, "un error debe contar como no comprado")
			end,

			["la consulta a Roblox devuelve la propiedad real"] = function()
				local fake = { UserOwnsGamePassAsync = function(_self: any, userId: number, gamePassId: number): boolean
					return userId == 1 and gamePassId == 5
				end }
				local check = GamePassService.robuxCheck(fake :: any)
				expect(check(1, 5) == true, "debe devolver true si Roblox lo confirma")
			end,
		})
	end,
}
