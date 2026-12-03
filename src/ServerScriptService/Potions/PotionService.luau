--!strict
--[[
	Pociones: uso, compra y poción activa por jugador.
	- Usar una poción gasta una del inventario y la pone en el temporizador (ver Shared/Util/PotionTimer).
	- Comprar cuesta gemas (gemPrice) u oro (goldPrice), según la poción (Definitions/Potions), y la deja en el inventario.
	- Cada poción mejora una cosa (XP, oro, gemas o suerte). Este servicio solo dice cuál está activa y su valor:
	  Bootstrap lo convierte en efectos (Perks.fromPotion) y los suma a pases y mejoras.
	- durationMultiplier (opcional): alarga la duración al usarla (pase Alquimista y mejora Alquimia).
	- El estado del temporizador vive en memoria: no se guarda entre sesiones todavía.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Result = require(ReplicatedStorage.Shared.Util.Result)
local PotionTimer = require(ReplicatedStorage.Shared.Util.PotionTimer)
local Potions = require(ReplicatedStorage.Shared.Definitions.Potions)

export type Dependencies = {
	items: { [string]: any }, -- catálogo de ítems: cada poción debe existir aquí
	inventory: {
		add: (userId: number, itemId: string, quantity: number) -> Result.Result<number>,
		remove: (userId: number, itemId: string, quantity: number) -> Result.Result<number>,
		count: (userId: number, itemId: string) -> number,
	},
	wallet: {
		spendGems: (userId: number, gems: number) -> Result.Result<boolean>,
		grantGems: (userId: number, gems: number, source: string) -> Result.Result<any>,
		spendGold: (userId: number, gold: number) -> Result.Result<boolean>,
		grantGold: (userId: number, gold: number, source: string) -> Result.Result<any>,
	},
	durationMultiplier: ((userId: number) -> number)?,
	now: () -> number,
	onChanged: (userId: number) -> (), -- para que el servidor publique el estado como atributos
}

export type ActivePotion = { kind: string, multiplier: number, endsAt: number }

export type PotionService = {
	use: (userId: number, itemId: string) -> Result.Result<number>,
	buy: (userId: number, itemId: string) -> Result.Result<boolean>,
	activeFor: (userId: number) -> ActivePotion?,
	queuedFor: (userId: number) -> number,
	releasePlayer: (userId: number) -> (),
	snapshot: (userId: number) -> { PotionTimer.Saved },
	restore: (userId: number, saved: { PotionTimer.Saved }) -> (),
}

local PotionService = {}

function PotionService.new(deps: Dependencies): PotionService
	-- Sin ítem en el catálogo, la poción no se puede guardar: es un error de datos, no de partida.
	for potionId in Potions do
		assert(deps.items[potionId] ~= nil, `poción sin ítem en Definitions/Items: {potionId}`)
	end

	local states: { [number]: PotionTimer.State } = {}

	local function stateFor(userId: number): PotionTimer.State
		local state = states[userId]
		if state == nil then
			state = PotionTimer.new()
			states[userId] = state
		end
		return state
	end

	local service = {} :: PotionService

	-- Gasta una poción del inventario y la activa. Devuelve el momento en que termina.
	function service.use(userId: number, itemId: string): Result.Result<number>
		local potion = Potions[itemId]
		if potion == nil then
			return Result.err("no_es_pocion")
		end
		if deps.inventory.count(userId, itemId) < 1 then
			return Result.err("sin_pocion")
		end
		local removed = deps.inventory.remove(userId, itemId, 1)
		if not removed.ok then
			return Result.err(removed.error)
		end
		local now = deps.now()
		local state = stateFor(userId)
		-- Con un pase o una mejora de duración, la poción dura más. Nunca menos que 1 segundo.
		local durationMult = if deps.durationMultiplier ~= nil then deps.durationMultiplier(userId) else 1
		local seconds = math.max(1, math.floor(potion.durationSeconds * durationMult + 0.5))
		PotionTimer.use(state, now, { kind = potion.kind, multiplier = potion.multiplier, durationSeconds = seconds })
		deps.onChanged(userId)
		return Result.ok(PotionTimer.endsAt(state, now) or now)
	end

	-- Compra con gemas o con oro, según el precio que tenga la poción. Si el inventario no admite la poción,
	-- lo gastado se devuelve.
	function service.buy(userId: number, itemId: string): Result.Result<boolean>
		local potion = Potions[itemId]
		if potion == nil then
			return Result.err("no_es_pocion")
		end
		local goldPrice, gemPrice = potion.goldPrice, potion.gemPrice
		local spent: Result.Result<boolean>
		if goldPrice ~= nil then
			spent = deps.wallet.spendGold(userId, goldPrice)
		elseif gemPrice ~= nil then
			spent = deps.wallet.spendGems(userId, gemPrice)
		else
			return Result.err("pocion_sin_precio")
		end
		if not spent.ok then
			return Result.err(spent.error)
		end
		local added = deps.inventory.add(userId, itemId, 1)
		if not added.ok then
			if goldPrice ~= nil then
				deps.wallet.grantGold(userId, goldPrice, "reembolso")
			elseif gemPrice ~= nil then
				deps.wallet.grantGems(userId, gemPrice, "reembolso")
			end
			return Result.err(added.error)
		end
		return Result.ok(true)
	end

	-- Poción activa ahora mismo (tipo, valor y fin), o nil. El tipo decide qué mejora (ver Perks.fromPotion).
	function service.activeFor(userId: number): ActivePotion?
		local state = states[userId]
		if state == nil then
			return nil
		end
		local active = PotionTimer.active(state, deps.now())
		if active == nil then
			return nil
		end
		return { kind = active.kind, multiplier = active.multiplier, endsAt = active.endsAt }
	end

	function service.queuedFor(userId: number): number
		local state = states[userId]
		if state == nil then
			return 0
		end
		PotionTimer.advance(state, deps.now())
		return PotionTimer.queued(state)
	end

	-- Estado para guardar en el perfil (segundos restantes, no momentos absolutos).
	function service.snapshot(userId: number): { PotionTimer.Saved }
		local state = states[userId]
		if state == nil then
			return {}
		end
		return PotionTimer.snapshot(state, deps.now())
	end

	-- Restaura al entrar, con los datos guardados en el perfil.
	function service.restore(userId: number, saved: { PotionTimer.Saved })
		if #saved == 0 then
			states[userId] = nil
			return
		end
		local state = stateFor(userId)
		PotionTimer.restore(state, deps.now(), saved)
	end

	function service.releasePlayer(userId: number)
		states[userId] = nil
	end

	return service
end

return PotionService
