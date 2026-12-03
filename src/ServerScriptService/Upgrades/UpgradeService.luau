--!strict
--[[
	Mejoras permanentes del jugador: comprar un nivel con oro o gemas y consultar su efecto.
	Escribe en el perfil cargado (igual que WalletService) y el autoguardado lo persiste.
	Las reglas (coste, tope, efecto) están en Shared/Util/UpgradeRules; aquí solo se aplican.
	Valida primero y descuenta después, sin hilos entre medias: la compra es atómica.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Result = require(ReplicatedStorage.Shared.Util.Result)
local Perks = require(ReplicatedStorage.Shared.Util.Perks)
local UpgradeRules = require(ReplicatedStorage.Shared.Util.UpgradeRules)
local ProfileSchema = require(script.Parent.Parent.Persistence.ProfileSchema)

export type Dependencies = {
	getProfile: (userId: number) -> ProfileSchema.ProfileData?,
	-- Para que el servidor publique oro, gemas y niveles como atributos tras cada compra.
	onChanged: (userId: number, data: ProfileSchema.ProfileData) -> (),
}

export type Bought = { level: number, cost: number, currency: string }

export type UpgradeService = {
	buy: (userId: number, upgradeId: string) -> Result.Result<Bought>,
	levels: (userId: number) -> UpgradeRules.Levels,
	effects: (userId: number) -> Perks.Perks,
}

local UpgradeService = {}

function UpgradeService.new(deps: Dependencies): UpgradeService
	local service = {} :: UpgradeService

	function service.buy(userId: number, upgradeId: string): Result.Result<Bought>
		local data = deps.getProfile(userId)
		if data == nil then
			return Result.err("profile_not_loaded")
		end
		local def = UpgradeRules.find(upgradeId)
		if def == nil then
			return Result.err("mejora_desconocida")
		end
		local level = UpgradeRules.levelOf(data.upgrades, def.id)
		local check = UpgradeRules.canBuy(def, level, data.gold, data.gems)
		if not check.ok then
			return Result.err(check.error)
		end
		local cost = check.value.cost
		if def.currency == "gold" then
			data.gold -= cost
		else
			data.gems -= cost
		end
		data.upgrades[def.id] = level + 1
		deps.onChanged(userId, data)
		return Result.ok({ level = level + 1, cost = cost, currency = def.currency })
	end

	-- Copia de los niveles: quien la pida no puede tocar el perfil por error.
	function service.levels(userId: number): UpgradeRules.Levels
		local copy: UpgradeRules.Levels = {}
		local data = deps.getProfile(userId)
		if data ~= nil then
			for id, level in data.upgrades do
				copy[id] = level
			end
		end
		return copy
	end

	-- Efecto de todas las mejoras compradas. Sin perfil cargado no hay efecto.
	function service.effects(userId: number): Perks.Perks
		return UpgradeRules.effects(service.levels(userId))
	end

	return service
end

return UpgradeService
