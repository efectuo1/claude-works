--!strict
-- UI completa de Folk Stud (pasada 3) en un solo LocalScript. Sin mapa.
-- Generado con build_bundle.py. Los datos del servidor no existen aquí: el HUD arranca con valores a cero.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- Carpeta Remotes falsa: el HUD la busca antes de crear nada.
do
	local folder = ReplicatedStorage:FindFirstChild("Remotes")
	if folder == nil then
		folder = Instance.new("Folder")
		folder.Name = "Remotes"
		folder.Parent = ReplicatedStorage
	end
	-- Sin RemoteFunction falsas: InvokeServer en un objeto local se queda esperando para siempre.
	local functions = {}
	local events = { "BuyPotion", "BuyUpgrade", "ExchangeCurrency", "GoToMode", "OpenWindow", "RankUp", "UsePotion", "WalletFx", "WaveFx" }
	for _, name in functions do
		if folder:FindFirstChild(name) == nil then
			local f = Instance.new("RemoteFunction")
			f.Name = name
			f.Parent = folder
		end
	end
	for _, name in events do
		if folder:FindFirstChild(name) == nil then
			local e = Instance.new("RemoteEvent")
			e.Name = name
			e.Parent = folder
		end
	end
end
local __defs: { [string]: () -> any } = {}
local __cache: { [string]: any } = {}
local function __req(name: string): any
	local cached = __cache[name]
	if cached ~= nil then
		return cached
	end
	local value = __defs[name]()
	__cache[name] = value
	return value
end
__defs["Shared.Util.Progression"] = function()
--!strict
--[[
	Curva de nivel. Pura: la usan el servidor (para subir de nivel) y el cliente (para mostrar).
	Cambiar la curva aquí cambia el ritmo de todo el juego. Ajustar con las pruebas de Progression.
]]

local Progression = {}

-- 100: los rangos piden hasta el nivel 100 (con 30, Maestro y Leyenda eran imposibles de alcanzar).
Progression.MAX_LEVEL = 100

-- XP total necesario para llegar a un nivel: 10 * (nivel - 1)^2.
-- Nivel 10 = 810 XP; nivel 25 = 5760 XP; nivel 100 = 98010 XP.
function Progression.xpForLevel(level: number): number
	local n = math.max(1, level) - 1
	return 10 * n * n
end

function Progression.levelForXp(xp: number): number
	local level = 1
	while level < Progression.MAX_LEVEL and xp >= Progression.xpForLevel(level + 1) do
		level += 1
	end
	return level
end

return Progression

end
__defs["Shared.Util.Rewards"] = function()
--!strict
--[[
	Reglas de recompensa: cuánto oro y gemas da cada fuente según el rango del jugador,
	y cuándo puede subir de rango. Lógica pura: el azar entra por parámetro (Random),
	así que se prueba sin Studio.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Economy = __req("Shared.Definitions.Economy")
local Ranks = __req("Shared.Definitions.Ranks")
local Result = __req("Shared.Util.Result")
local Perks = __req("Shared.Util.Perks")

type Grant = { gold: number, gems: number }
type RankDef = Ranks.RankDef

local Rewards = {}

local function round(n: number): number
	return math.floor(n + 0.5)
end

-- Posición del rango en la lista. Un id desconocido se trata como el primero (novato).
function Rewards.rankIndex(rankId: string): number
	for index, rank in Ranks do
		if rank.id == rankId then
			return index
		end
	end
	return 1
end

function Rewards.rankOrDefault(rankId: string): RankDef
	return Ranks[Rewards.rankIndex(rankId)]
end

function Rewards.nextRank(rankId: string): RankDef?
	return Ranks[Rewards.rankIndex(rankId) + 1]
end

-- Oro que suelta un mob antes de repartirlo: una sola tirada por muerte. Un mob sin datos no da nada.
function Rewards.rollMobPool(mobId: string, rng: Random): number
	local entry: Economy.MobReward? = Economy.MOBS[mobId]
	if entry == nil then
		return 0
	end
	return rng:NextNumber(entry.goldMin, entry.goldMax)
end

-- Parte de un jugador en una muerte. Con pool (el oro ya tirado), su oro es su participación
-- del pool escalada por su rango. Sin pool, tira su propio oro, como antes.
-- share: participación del jugador (1 si lo mató solo). Escala también la probabilidad de gema.
-- perks: efectos de pases, pociones y mejoras (oro, gemas). Opcional. La probabilidad de gema tiene tope (Economy.GEM_CHANCE_CAP).
function Rewards.rollMob(mobId: string, rank: RankDef, rng: Random, share: number?, pool: number?, perks: Perks.Perks?): Grant
	local entry: Economy.MobReward? = Economy.MOBS[mobId]
	if entry == nil then
		return { gold = 0, gems = 0 }
	end
	local part = share or 1
	local boost = perks or Perks.NONE
	local gold
	if pool ~= nil then
		gold = round(pool * rank.goldMult * part * boost.goldMult)
	else
		gold = round(rng:NextNumber(entry.goldMin, entry.goldMax) * rank.goldMult * boost.goldMult)
	end
	local gemChance = math.min(entry.gemChance * rank.gemMult * part * boost.gemMult, Economy.GEM_CHANCE_CAP)
	local gems = if rng:NextNumber() < gemChance then 1 else 0
	return { gold = gold, gems = gems }
end

-- Jefe: oro en rango y al menos una gema garantizada. perks.bossMult (pase Botín de Jefes) multiplica ambos.
function Rewards.rollBoss(rank: RankDef, rng: Random, perks: Perks.Perks?): Grant
	local boss = Economy.BOSS
	local mult = if perks ~= nil then perks.bossMult else 1
	local gold = round(rng:NextNumber(boss.goldMin, boss.goldMax) * rank.goldMult * mult)
	local gems = math.max(boss.gems, math.floor(boss.gems * rank.gemMult)) * mult
	return { gold = gold, gems = round(gems) }
end

-- Misión: recompensa fija multiplicada por el rango. Una misión sin datos no da nada.
function Rewards.questGrant(questId: string, rank: RankDef): Grant
	local reward: Economy.QuestReward? = Economy.QUESTS[questId]
	if reward == nil then
		return { gold = 0, gems = 0 }
	end
	return { gold = round(reward.gold * rank.goldMult), gems = math.floor(reward.gems * rank.gemMult) }
end

type Direction = "goldToGems" | "gemsToGold"
type Balance = { gold: number, gems: number }
local MAX_EXCHANGE = 1000000

-- Cambio oro <-> gemas a la tasa de Economy.EXCHANGE. Devuelve el saldo nuevo; no toca el perfil.
function Rewards.exchange(direction: string, amount: number, balance: Balance): Result.Result<Balance>
	if amount ~= math.floor(amount) or amount < 1 or amount > MAX_EXCHANGE then
		return Result.err("cantidad_invalida")
	end
	local rate = Economy.EXCHANGE.goldPerGem
	if direction == "goldToGems" then
		local cost = amount * rate
		if balance.gold < cost then
			return Result.err("oro_insuficiente")
		end
		return Result.ok({ gold = balance.gold - cost, gems = balance.gems + amount })
	elseif direction == "gemsToGold" then
		if balance.gems < amount then
			return Result.err("gemas_insuficientes")
		end
		return Result.ok({ gold = balance.gold + amount * rate, gems = balance.gems - amount })
	end
	return Result.err("direccion_invalida")
end

-- Coste real de llegar a un rango: el de la tabla menos el descuento (0.25 = 25 %), redondeado.
-- El servidor cobra con esta función y el cliente la usa para mostrar el mismo precio.
function Rewards.rankCost(target: RankDef, discount: number?): Ranks.Cost
	local keep = 1 - math.clamp(discount or 0, 0, Perks.DISCOUNT_CAP)
	return { gold = round(target.cost.gold * keep), gems = round(target.cost.gems * keep) }
end

-- Solo valida: no descuenta nada. Quien aplica el coste es el monedero.
function Rewards.canRankUp(level: number, gold: number, gems: number, rankId: string, discount: number?): Result.Result<RankDef>
	local target = Rewards.nextRank(rankId)
	if target == nil then
		return Result.err("rango_maximo")
	end
	if level < target.minLevel then
		return Result.err("nivel_insuficiente")
	end
	local cost = Rewards.rankCost(target, discount)
	if gold < cost.gold then
		return Result.err("oro_insuficiente")
	end
	if gems < cost.gems then
		return Result.err("gemas_insuficientes")
	end
	return Result.ok(target)
end

return Rewards

end
__defs["Shared.Definitions.Economy"] = function()
--!strict
--[[
	Economía como datos. Oro: común, sube con la dificultad de la fuente.
	Gemas: escasas. Los mobs las sueltan con una probabilidad, los élite un poco más, y los
	jefes siempre dan al menos una. Valores provisionales hasta la pasada de balance.
]]

local Economy = {}

type MobReward = { goldMin: number, goldMax: number, gemChance: number }
type QuestReward = { gold: number, gems: number }
type BossReward = { goldMin: number, goldMax: number, gems: number }

-- Mobs: rango de oro y probabilidad base de gema por persona que contribuye.
Economy.MOBS = {
	ember_wolf = { goldMin = 8, goldMax = 14, gemChance = 0.02 },
	ember_sprite = { goldMin = 5, goldMax = 9, gemChance = 0.01 },
	ash_brute = { goldMin = 25, goldMax = 40, gemChance = 0.10 },
	-- Jefes de oleadas: su gema segura es aparte (WaveService).
	ash_captain = { goldMin = 60, goldMax = 90, gemChance = 0.10 },
	ember_tyrant = { goldMin = 150, goldMax = 220, gemChance = 0.10 },
}

-- Tope de la probabilidad de gema por muerte, después de rango, pases, pociones y mejoras.
-- Sin él, varios multiplicadores juntos harían las gemas comunes (0.10 x 2.4 x 2 x 1.5 pasaría de 0.7).
Economy.GEM_CHANCE_CAP = 0.5

-- Misiones: recompensa fija (antes de multiplicar por el rango).
Economy.QUESTS = {
	first_hunt = { gold = 150, gems = 1 },
}

-- Jefes: oro en rango y gemas garantizadas (mínimo).
Economy.BOSS = { goldMin = 200, goldMax = 400, gems = 1 }

-- Cambio oro <-> gemas en la tienda: cuánto oro vale 1 gema, en las dos direcciones.
-- 200 coincide con los rangos: 2000 oro = 10 gemas, 8000 oro = 40 gemas.
Economy.EXCHANGE = { goldPerGem = 200 }

return table.freeze(Economy)

end
__defs["Shared.Definitions.Ranks"] = function()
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

type Cost = { gold: number, gems: number }
type RankDef = {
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

end
__defs["Shared.Util.Result"] = function()
--!strict
--[[
	Tipo Result para errores esperados (validación, reglas de negocio).
	Los errores inesperados siguen usando error(); esto evita pcall en cada capa.
]]

type Ok<T> = { ok: true, value: T }
type Err = { ok: false, error: string }
type Result<T> = Ok<T> | Err

local Result = {}

function Result.ok<T>(value: T): Ok<T>
	return { ok = true, value = value }
end

function Result.err(message: string): Err
	return { ok = false, error = message }
end

return table.freeze(Result)

end
__defs["Shared.Util.Perks"] = function()
--!strict
--[[
	Efectos numéricos del jugador: pases de Robux, pociones activas y mejoras permanentes.
	Lógica pura: quién tiene cada pase lo decide el servidor; aquí solo se convierten en multiplicadores.
	Sin efectos, todo vale lo normal (multiplicadores en 1, sumas en 0).

	- goldMult, gemMult, xpMult: multiplican el oro, la probabilidad de gema y el XP de cada mob.
	- luck: suma a la suerte de drop (se limita a LUCK_CAP).
	- bossMult: multiplica la recompensa de jefe (oro y gemas).
	- dailyMult: multiplica el oro y las gemas del regalo diario.
	- rankDiscount: descuento al coste de subir de rango (0.25 = 25 %, se limita a DISCOUNT_CAP).
	- potionDuration: multiplica la duración de las pociones al usarlas.
]]

local Perks = {}

type Perks = {
	goldMult: number,
	gemMult: number,
	luck: number,
	xpMult: number,
	bossMult: number,
	dailyMult: number,
	rankDiscount: number,
	potionDuration: number,
}
type Effect = {
	goldMult: number?,
	gemMult: number?,
	luck: number?,
	xpMult: number?,
	bossMult: number?,
	dailyMult: number?,
	rankDiscount: number?,
	potionDuration: number?,
}

-- Igual que el tope de suerte del DropService.
Perks.LUCK_CAP = 0.9
-- Ni con pases y mejoras juntos un rango sale a mitad de precio o menos.
Perks.DISCOUNT_CAP = 0.5

Perks.NONE = table.freeze({
	goldMult = 1,
	gemMult = 1,
	luck = 0,
	xpMult = 1,
	bossMult = 1,
	dailyMult = 1,
	rankDiscount = 0,
	potionDuration = 1,
})

-- Combina varios efectos: los multiplicadores se multiplican; la suerte y el descuento se suman y se limitan.
function Perks.combine(effects: { Effect }): Perks
	local result = {
		goldMult = 1,
		gemMult = 1,
		luck = 0,
		xpMult = 1,
		bossMult = 1,
		dailyMult = 1,
		rankDiscount = 0,
		potionDuration = 1,
	}
	for _, effect in effects do
		result.goldMult *= effect.goldMult or 1
		result.gemMult *= effect.gemMult or 1
		result.luck += effect.luck or 0
		result.xpMult *= effect.xpMult or 1
		result.bossMult *= effect.bossMult or 1
		result.dailyMult *= effect.dailyMult or 1
		result.rankDiscount += effect.rankDiscount or 0
		result.potionDuration *= effect.potionDuration or 1
	end
	result.luck = math.clamp(result.luck, 0, Perks.LUCK_CAP)
	result.rankDiscount = math.clamp(result.rankDiscount, 0, Perks.DISCOUNT_CAP)
	return result
end

-- Efectos de los pases que el jugador tiene. owns(id) dice si lo tiene.
function Perks.fromPasses(passes: { { id: string, perk: Effect } }, owns: (id: string) -> boolean): Perks
	local effects: { Effect } = {}
	for _, pass in passes do
		if owns(pass.id) then
			table.insert(effects, pass.perk)
		end
	end
	return Perks.combine(effects)
end

-- Efecto de una poción activa. El valor viaja en `multiplier`: x2 para XP, oro y gemas.
-- Para la suerte, 1.25 significa +25 % (se suma a la suerte del rango). Un tipo desconocido no hace nada.
function Perks.fromPotion(kind: string?, multiplier: number): Effect
	if kind == "xp" then
		return { xpMult = multiplier }
	elseif kind == "gold" then
		return { goldMult = multiplier }
	elseif kind == "gems" then
		return { gemMult = multiplier }
	elseif kind == "luck" then
		return { luck = multiplier - 1 }
	end
	return {}
end

return table.freeze(Perks)

end
__defs["Shared.Definitions.Shop"] = function()
--!strict
--[[
	Catálogo de la tienda como datos. Los pases son de Robux (gamepasses).
	gamePassId = 0 significa "todavía no creado en el Creator Hub": la tienda lo muestra sin venderlo.
	Precios y efectos son PROVISIONALES: cámbialos aquí, sin tocar la interfaz ni el servidor.
	perk: efecto del pase. Se suma al resto de efectos en Bootstrap (effectivePerks) y lo aplican Rewards, DropService, WalletService y PotionService.

	Un pase con `includes` es un paquete: comprarlo cuenta como tener cada pase que incluye.
	Por eso su propio perk va vacío: los efectos salen de los pases incluidos, sin contarlos dos veces.
	Campos de presentación (glyph, color, tag, oldPrice): solo los lee la interfaz.
]]

local Shop = {}

type GamePass = {
	id: string,
	title: string,
	desc: string,
	price: number,
	gamePassId: number,
	perk: { goldMult: number?, gemMult: number?, luck: number?, xpMult: number?, bossMult: number?, dailyMult: number?, rankDiscount: number?, potionDuration: number? },
	glyph: string?, -- dibujo vectorial de respaldo (coin, gem, clover, crown, potion, upgrade, boss)
	icon: string?, -- imagen del kit (M.ART): "star" o "gift". Se usa si no hay imagen subida (UiAssets)
	color: string?, -- paleta del kit (gold, green, lime, blue, purple, amber, pink, orange)
	tag: string?, -- cinta roja de la tarjeta, por ejemplo "MÁS VENDIDO"
	oldPrice: number?, -- precio sin descuento, solo para paquetes
	includes: { string }?, -- pases que contiene un paquete
}

Shop.GAMEPASSES = {
	{ id = "doble_oro", title = "Oro x2", desc = "Doble oro de todos los mobs", price = 399, gamePassId = 0, perk = { goldMult = 2 }, glyph = "coin", color = "gold", tag = "MÁS VENDIDO" },
	{ id = "gemas_x2", title = "Gemas x2", desc = "Doble probabilidad de gemas", price = 499, gamePassId = 0, perk = { gemMult = 2 }, glyph = "gem", color = "green" },
	{ id = "suerte_vip", title = "Suerte VIP", desc = "+10 % de suerte en objetos", price = 299, gamePassId = 0, perk = { luck = 0.10 }, glyph = "clover", color = "lime" },
	{ id = "suerte_dragon", title = "Suerte Dragón", desc = "+25 % de suerte en objetos", price = 799, gamePassId = 0, perk = { luck = 0.25 }, glyph = "clover", color = "purple", tag = "ÉPICO" },
	-- Pases de tipos distintos a los anteriores (no son versiones más fuertes de oro, gemas o suerte).
	{ id = "xp_x2", title = "Experiencia x2", desc = "Doble XP de todos los mobs", price = 599, gamePassId = 0, perk = { xpMult = 2 }, glyph = "upgrade", color = "blue", tag = "NUEVO" },
	{ id = "descuento_rango", title = "Rangos -25 %", desc = "25 % menos de oro y gemas al subir de rango", price = 449, gamePassId = 0, perk = { rankDiscount = 0.25 }, icon = "star", color = "pink" },
	{ id = "regalo_x2", title = "Regalo Doble", desc = "Oro y gemas dobles en el regalo diario", price = 249, gamePassId = 0, perk = { dailyMult = 2 }, icon = "gift", color = "amber" },
	{ id = "botin_jefes", title = "Botín de Jefes", desc = "Doble oro y gemas al vencer un jefe", price = 549, gamePassId = 0, perk = { bossMult = 2 }, glyph = "boss", color = "red" },
	{ id = "alquimista", title = "Alquimista", desc = "Tus pociones duran un 50 % más", price = 349, gamePassId = 0, perk = { potionDuration = 1.5 }, glyph = "potion", color = "orange" },
	{
		id = "pack_capitan",
		title = "Pack del Capitán",
		desc = "Los cuatro pases, para siempre",
		price = 1099,
		oldPrice = 1996,
		gamePassId = 0,
		perk = {},
		glyph = "crown",
		color = "pink",
		includes = { "doble_oro", "gemas_x2", "suerte_vip", "suerte_dragon" },
	},
} :: { GamePass }

-- Porcentaje de ahorro de un paquete frente a comprar sus pases por separado.
function Shop.savingsPercent(pass: GamePass): number
	local old = pass.oldPrice
	if old == nil or old <= 0 then
		return 0
	end
	return math.floor((1 - pass.price / old) * 100 + 0.5)
end

-- Suma de los precios de los pases incluidos: sirve para comprobar que oldPrice no miente.
function Shop.includedTotal(pass: GamePass): number
	local total = 0
	for _, includedId in pass.includes or {} do
		for _, other in Shop.GAMEPASSES do
			if other.id == includedId then
				total += other.price
			end
		end
	end
	return total
end

return table.freeze(Shop)

end
__defs["Shared.Definitions.Potions"] = function()
--!strict
--[[
	Pociones: objetos del inventario que dan un efecto temporal. Se usan desde la mochila (USAR).
	Se compran en la tienda con gemas (gemPrice) o con oro (goldPrice): cada poción tiene UNO de los dos.
	order da la posición en la tienda y las listas.

	kind decide qué mejora (ver Perks.fromPotion):
	- "xp": multiplica el XP. - "gold": multiplica el oro de los mobs. - "gems": multiplica la probabilidad de gema.
	- "luck": suma suerte de drop. Aquí multiplier = 1 + la suerte (1.25 = +25 %).

	Solo hay una poción activa a la vez. Del mismo tipo y mismo valor se suma el tiempo;
	si cambia el tipo o el valor, la otra espera en cola (ver Shared/Util/PotionTimer).
	Todos los precios y valores son PROVISIONALES: se ajustan en la pasada de balance.
]]

type Potion = {
	id: string,
	displayName: string,
	kind: string,
	multiplier: number,
	durationSeconds: number,
	gemPrice: number?,
	goldPrice: number?,
	order: number, -- posición en la tienda y en las listas (los diccionarios no tienen orden propio)
}

local Potions: { [string]: Potion } = {
	-- XP
	xp_potion_5 = { id = "xp_potion_5", order = 1, displayName = "Poción de XP (5 min)", kind = "xp", multiplier = 2, durationSeconds = 300, goldPrice = 2500 },
	xp_potion_10 = { id = "xp_potion_10", order = 2, displayName = "Poción de XP (10 min)", kind = "xp", multiplier = 2, durationSeconds = 600, gemPrice = 40 },
	xp_potion_15 = { id = "xp_potion_15", order = 3, displayName = "Poción de XP (15 min)", kind = "xp", multiplier = 2, durationSeconds = 900, gemPrice = 55 },
	xp_potion_mega = { id = "xp_potion_mega", order = 4, displayName = "Poción de XP Mega (10 min)", kind = "xp", multiplier = 3, durationSeconds = 600, gemPrice = 90 },
	-- Oro
	gold_potion_10 = { id = "gold_potion_10", order = 5, displayName = "Poción de Oro (10 min)", kind = "gold", multiplier = 2, durationSeconds = 600, gemPrice = 35 },
	gold_potion_30 = { id = "gold_potion_30", order = 6, displayName = "Poción de Oro (30 min)", kind = "gold", multiplier = 2, durationSeconds = 1800, gemPrice = 90 },
	-- Gemas
	gem_potion_10 = { id = "gem_potion_10", order = 7, displayName = "Poción de Gemas (10 min)", kind = "gems", multiplier = 1.5, durationSeconds = 600, gemPrice = 60 },
	-- Suerte
	luck_potion_5 = { id = "luck_potion_5", order = 8, displayName = "Poción de Suerte (5 min)", kind = "luck", multiplier = 1.1, durationSeconds = 300, goldPrice = 2000 },
	luck_potion_10 = { id = "luck_potion_10", order = 9, displayName = "Poción de Suerte (10 min)", kind = "luck", multiplier = 1.25, durationSeconds = 600, gemPrice = 50 },
	luck_potion_30 = { id = "luck_potion_30", order = 10, displayName = "Poción de Suerte (30 min)", kind = "luck", multiplier = 1.15, durationSeconds = 1800, gemPrice = 110 },
}

return table.freeze(Potions)

end
__defs["Shared.Definitions.Upgrades"] = function()
--!strict
--[[
	Mejoras permanentes: se compran con oro o gemas, por niveles, y se quedan para siempre.
	Son el sumidero principal de monedas junto con los rangos y las pociones.

	- currency: "gold" o "gems". Cada mejora usa una sola.
	- El nivel N+1 cuesta round(baseCost * growth ^ N). Lógica en Shared/Util/UpgradeRules.
	- effect.field: qué efecto toca (ver Perks). effect.perLevel: cuánto da cada nivel.
	  Multiplicadores: nivel 4 con perLevel 0.05 = x1.20. Suerte y descuento: se suman (0.015 x 4 = +6 %).
	- effectLabel: cómo se lee el efecto en pantalla, tras el porcentaje ("+20 % de XP").
	Todos los costes y valores son PROVISIONALES hasta la pasada de balance.
]]

type UpgradeDef = {
	id: string,
	name: string,
	desc: string,
	currency: string, -- "gold" | "gems"
	baseCost: number,
	growth: number,
	maxLevel: number,
	effect: { field: string, perLevel: number },
	effectLabel: string,
	glyph: string, -- icono vectorial del kit
	color: string, -- paleta del kit
}

local UPGRADES: { UpgradeDef } = {
	{ id = "entrenamiento", name = "Entrenamiento", desc = "Ganas más experiencia con cada mob.", currency = "gold", baseCost = 1200, growth = 1.45, maxLevel = 10, effect = { field = "xpMult", perLevel = 0.05 }, effectLabel = "de XP", glyph = "upgrade", color = "blue" },
	{ id = "botin", name = "Botín", desc = "Los mobs sueltan más oro.", currency = "gold", baseCost = 1500, growth = 1.5, maxLevel = 10, effect = { field = "goldMult", perLevel = 0.04 }, effectLabel = "de oro", glyph = "coin", color = "gold" },
	{ id = "alquimia", name = "Alquimia", desc = "Tus pociones duran más tiempo.", currency = "gold", baseCost = 3000, growth = 1.6, maxLevel = 6, effect = { field = "potionDuration", perLevel = 0.05 }, effectLabel = "de duración en pociones", glyph = "potion", color = "orange" },
	{ id = "cazagemas", name = "Cazagemas", desc = "Los mobs sueltan gemas con más frecuencia.", currency = "gems", baseCost = 6, growth = 1.55, maxLevel = 8, effect = { field = "gemMult", perLevel = 0.04 }, effectLabel = "de probabilidad de gema", glyph = "gem", color = "green" },
	{ id = "fortuna", name = "Fortuna", desc = "Mejores objetos al derrotar mobs.", currency = "gems", baseCost = 8, growth = 1.45, maxLevel = 10, effect = { field = "luck", perLevel = 0.015 }, effectLabel = "de suerte", glyph = "clover", color = "lime" },
	{ id = "negociante", name = "Negociante", desc = "Subir de rango cuesta menos.", currency = "gems", baseCost = 15, growth = 1.7, maxLevel = 5, effect = { field = "rankDiscount", perLevel = 0.02 }, effectLabel = "en el coste de rango", glyph = "crown", color = "purple" },
}

return table.freeze(UPGRADES)

end
__defs["Shared.Util.PotionInfo"] = function()
--!strict
--[[
	Textos de las pociones, compartidos entre servidor (mochila) y cliente (tienda, HUD).
	Lógica pura. El valor de cada poción viaja en `multiplier`: x2 para XP, oro y gemas;
	para la suerte, 1.25 significa +25 %.
]]

local PotionInfo = {}

type Described = { kind: string, multiplier: number, durationSeconds: number }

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

end
__defs["Shared.Util.UpgradeRules"] = function()
--!strict
--[[
	Reglas de las mejoras permanentes. Lógica pura, sin Roblox: la usan el servidor (comprar, aplicar efectos)
	y el cliente (mostrar nivel, coste y efecto). Las definiciones están en Definitions/Upgrades.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Upgrades = __req("Shared.Definitions.Upgrades")
local Result = __req("Shared.Util.Result")
local Perks = __req("Shared.Util.Perks")

type Levels = { [string]: number }
type Purchase = { cost: number, currency: string }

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

end
__defs["Shared.Definitions.Abilities"] = function()
--!strict
-- Datos puros de habilidades. Añadir una habilidad = añadir una entrada aquí.
-- Inspiración: frutas del diablo (One Piece) y jutsus (Naruto). Nombres y efectos son propios.
-- kind:
--   single  -> un objetivo dentro de range.
--   multi   -> un objetivo; "hits" golpes, separados por una pausa corta.
--   area    -> todos los enemigos dentro de radius del lanzador (no necesita objetivo).
local Types = __req("Shared.Types")

local Abilities: { [string]: Types.AbilityDef } = {
	punch_magma = {
		id = "punch_magma",
		displayName = "Puño de Magma",
		cooldown = 2,
		range = 8,
		damage = 40,
		requiredLevel = 1,
		rarity = "Common",
		kind = "single",
		radius = 0,
		hits = 1,
	},
	ember_lance = {
		id = "ember_lance",
		displayName = "Lanza de Brasa",
		cooldown = 3,
		range = 18,
		damage = 45,
		requiredLevel = 10,
		rarity = "Rare",
		kind = "single",
		radius = 0,
		hits = 1,
	},
	ash_storm = {
		id = "ash_storm",
		displayName = "Tormenta de Ceniza",
		cooldown = 6,
		range = 12, -- en área, range y radius coinciden: el alcance desde el lanzador
		damage = 30,
		requiredLevel = 10,
		rarity = "Rare",
		kind = "area",
		radius = 12,
		hits = 1,
	},
	smoke_clone = {
		id = "smoke_clone",
		displayName = "Clon de Humo",
		cooldown = 5,
		range = 14,
		damage = 18,
		requiredLevel = 25,
		rarity = "Epic",
		kind = "multi",
		radius = 0,
		hits = 3,
	},
}

return table.freeze(Abilities)

end
__defs["Shared.Types"] = function()
--!strict
-- Contratos de datos compartidos entre cliente y servidor. Sin lógica.

type Rarity = "Common" | "Rare" | "Epic" | "Legendary"

type AbilityDef = {
	id: string,
	displayName: string,
	cooldown: number, -- segundos
	range: number, -- studs
	damage: number,
	requiredLevel: number,
	rarity: Rarity,
	kind: "single" | "multi" | "area",
	radius: number, -- studs; solo para "area"
	hits: number, -- golpes; solo para "multi" (mínimo 2), 1 en el resto
}

type DropEntry = {
	itemId: string,
	weight: number, -- entero positivo, relativo al total de la tabla
	minQuantity: number,
	maxQuantity: number,
}

type DropTable = {
	entries: { DropEntry },
}

-- Categoría = pestaña del inventario y forma del emblema. Oro y gemas no son ítems: viven en la cartera.
type ItemCategory = "pocion" | "llave" | "fruta" | "accesorio" | "material"

type ItemDef = {
	id: string,
	displayName: string,
	rarity: Rarity,
	category: ItemCategory,
	maxStack: number, -- cantidad máxima por casilla de inventario
}

type MobDef = {
	id: string,
	displayName: string,
	maxHealth: number,
	aggroRange: number,
	attackRange: number,
	leashRange: number,
	attackDamage: number,
	attackCooldown: number, -- segundos entre golpes
	dropTableId: string,
	xp: number, -- XP que da a cada jugador que contribuye
	templateId: string?, -- plantilla a clonar si no es la de su propio id (los jefes reutilizan un modelo)
	abilities: { string }?, -- habilidades especiales en orden, cíclico: "charge" (embestida) y "shockwave" (onda de choque)
	abilityCooldown: number?, -- segundos entre habilidades especiales
}

type SpawnEntry = {
	mobDefId: string,
	spawnPointName: string, -- nombre de un BasePart dentro de workspace.Zones/<zona>/Spawns
	respawnSeconds: number,
}

type ZoneDef = {
	id: string,
	displayName: string,
	spawns: { SpawnEntry },
}

type QuestObjective =
	| { kind: "killMob", mobDefId: string, count: number }
	| { kind: "collectItem", itemId: string, count: number }

type QuestDef = {
	id: string,
	title: string,
	objective: QuestObjective,
	reward: { itemId: string, quantity: number },
}

-- Cualquier cosa que el servidor pueda atacar. Implementada por los mobs.
type CombatTarget = {
	getPosition: () -> Vector3,
	takeDamage: (amount: number, sourceUserId: number) -> (),
}

return {}

end
__defs["Shared.Definitions.UiAssets"] = function()
--!strict
--[[
	Imágenes de interfaz. Cada valor es un ID de imagen de Roblox (rbxassetid://...).
	Mientras un valor esté vacío, la interfaz usa su versión de respaldo.

	Cómo rellenarlo:
	1. En Studio: Asset Manager (o Import) → sube el PNG de assets/iconos/ como Decal.
	2. En la barra de comandos de Studio, con el ID del decal:
	   game:GetObjects("rbxassetid://<ID_DEL_DECAL>")[1].Texture
	3. Pega el ID que devuelve (rbxassetid://...) en el campo correspondiente de aquí.
]]

local UiAssets = {}

local IDS: { [string]: string } = {
	coin = "",
	gem = "",
	mochila = "",
	mejoras = "",
	indice = "",
	frutas = "",
	modos = "",
	inicio = "",
	ajustes = "",
	-- Tienda (los genera assets/blender/ui_iconos_tienda_v1.py)
	pase_oro = "",
	pase_gemas = "",
	pase_suerte = "",
	pase_pack = "",
	pocion_xp = "",
	cofre = "",
}

function UiAssets.get(key: string): string?
	local id = IDS[key]
	if id == nil or id == "" then
		return nil
	end
	return id
end

return table.freeze(UiAssets)

end
__defs["FolkStudUI"] = function()
--[[ FolkStudUI (ModuleScript): white stud menus for Roblox.
	M.shop, M.quests, M.backpack, M.index, M.settings, M.rebirth and M.hud, each (parent, cfg), build a ScreenGui. Call them from Studio in Edit mode so the GUI is editable in StarterGui,
	or at runtime. Nothing at runtime depends on rebuilding: M.live(gui, handlers) finds everything by attribute.

	M.live(gui, { close = fn, buy = fn(offerId), gift = fn(offerId), rebirth = fn, skip = fn })
	M.hudLive(hud, { FolkShop = shopGui, FolkRebirth = rebirthGui }) makes the left rail open and close those screens
	M.show(gui, on), M.pop(gui), M.setBar(gui, frac, secs)

	Art values are an image id string, or { id = "rbxassetid://...", rot = 40, scale = 1.2 } for art that needs turning, such as long swords. ]]
local M = {}
M.PREFERENCES = { reducedMotion = false, blurEnabled = true }
local TS = game:GetService("TweenService")
local Lighting = game:GetService("Lighting")
local RunService, GuiService = game:GetService("RunService"), game:GetService("GuiService")
local hex, WHITE, BLACK = Color3.fromHex, Color3.new(1, 1, 1), Color3.new(0, 0, 0)

local STUD = "rbxassetid://3014551673"   -- public decal 3014551680, 2 x 2 studs per image
local FONT = Font.new("rbxasset://fonts/families/Montserrat.json", Enum.FontWeight.Heavy)
local TEXT_STROKE, TEXT_JOIN = 3.7, Enum.LineJoinMode.Bevel   -- Round closes the holes in letters like O, Miter throws spikes off corners
local ROBUX = utf8.char(0xE002)

-- the shop, rebirth and rays icons are the style's own; the rest are placeholders to replace with the game's art
M.ART = { star = "rbxassetid://140461427372196", gift = "rbxassetid://103475352761553", sword = { id = "rbxassetid://124012017159848" }, arrow = "rbxassetid://133041450497410",
	shop = "rbxassetid://79989192301898", rebirth = "rbxassetid://15254183826", rays = "rbxassetid://101267161684975", quest = "rbxassetid://135835336296696" }
-- burning colours only: never pale, pastel or greyed. Dark shades are for lips and outlines.
M.COLOR = {
	lime = { hex("8CFF00"), hex("12E600"), hex("00A81A") }, purple = { hex("CC00FF"), hex("8A00F0"), hex("5E00B0") }, red = { hex("FF1F2A"), hex("D8000F"), hex("9E0008") },
	blue = { hex("00BFFF"), hex("0062FF"), hex("003BB3") }, crimson = { hex("FF2A1A"), hex("E00012"), hex("8F0010") }, gold = { hex("FFE600"), hex("FF8A00"), hex("B85A00") },
	hudShop = { hex("FFC800"), hex("FF8A00"), hex("A3530C") }, hudPurple = { hex("C830FF"), hex("9312E4"), hex("5E00B0") }, hudBlue = { hex("2FD0FF"), hex("0A9CF0"), hex("0564AF") },
	amber = { hex("FFD500"), hex("FF9A00"), hex("B86A00") }, green = { hex("A8FF00"), hex("2BE000"), hex("129E00") }, pink = { hex("FF2BD6"), hex("A800FF"), hex("6A00B8") }, orange = { hex("FFA200"), hex("D96A00"), hex("8F4600") },
}
M.RARITY = { Rare = hex("0A6CFF"), Epic = hex("CC00FF"), Legendary = hex("FFC400"), Mythic = hex("FF0A3C"), Divine = hex("00F0FF") }
local WARN = hex("FF1F2A")

local function new(c, p, parent)
	local o = Instance.new(c)
	if o:IsA("GuiObject") then o.BorderSizePixel = 0 end
	for k, v in pairs(p) do o[k] = v end
	o.Parent = parent
	return o
end
local function round(o, r) new("UICorner", { CornerRadius = UDim.new(0, r) }, o); return o end
local function ink(o, t, col) return new("UIStroke", { Name = "Outline", Thickness = t or 4, Color = col or BLACK, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, o) end
local function grad(o, a, b, rot) o.BackgroundColor3 = WHITE; return new("UIGradient", { Rotation = rot or 90, Color = typeof(a) == "ColorSequence" and a or ColorSequence.new(a, b) }, o) end
local function rect(parent, name, x, y, w, h, r, z, col)
	local f = new("Frame", { Name = name, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), ZIndex = z or 2, BackgroundColor3 = col or WHITE }, parent)
	return r and round(f, r) or f
end
local function studs(parent, tile, tr, r, z)
	local s = new("ImageLabel", { Name = "Studs", BackgroundTransparency = 1, Image = STUD, ScaleType = Enum.ScaleType.Tile, TileSize = UDim2.fromOffset(tile.X, tile.Y),
		ImageTransparency = tr, Size = UDim2.fromScale(1, 1), ZIndex = z or parent.ZIndex }, parent)
	return r and round(s, r) or s
end
-- every text label gets the same UIStroke. Labels hug their text, so they stay centred and easy to select in Studio
local function text(parent, name, str, cx, cy, size, z, col, align, rot)
	local a = align == "left" and 0 or (align == "right" and 1 or 0.5)
	local l = new("TextLabel", { Name = name, BackgroundTransparency = 1, FontFace = FONT, Text = str, TextSize = size, TextColor3 = col or WHITE, ZIndex = z or 5, Rotation = rot or 0,
		AnchorPoint = Vector2.new(a, 0.5), Position = UDim2.fromOffset(cx, cy), Size = UDim2.fromOffset(0, size * 1.3), AutomaticSize = Enum.AutomaticSize.X }, parent)
	new("UIStroke", { Name = "UIStroke", Thickness = TEXT_STROKE, Color = BLACK, LineJoinMode = TEXT_JOIN }, l)
	-- large text gets a hard drop shadow underneath; M.live keeps it in step if the text changes
	if size >= 30 then
		local d = l:Clone(); d.Name = name .. "Drop"; d.Position = UDim2.fromOffset(cx, cy + 4); d.TextColor3 = BLACK; d.Parent = parent
		l.Parent = nil; l.Parent = parent
	end
	return l
end
local function art(parent, name, a, cx, cy, size, z, tr)
	if a == nil then return nil end
	local id, rot, k = a, 0, 1
	if type(a) == "table" then id, rot, k = a.id, a.rot or 0, a.scale or 1 end
	return new("ImageLabel", { Name = name, BackgroundTransparency = 1, Image = id, ScaleType = Enum.ScaleType.Fit, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(cx, cy),
		Size = UDim2.fromOffset(size * k, size * k), ZIndex = z or 5, ImageTransparency = tr or 0, Rotation = rot }, parent)
end
local function shadow(parent, name, x, y, w, h, r, z)
	local f = rect(parent, name .. "Shadow", x, y + 6, w, h, r, z, BLACK); f.BackgroundTransparency = 0.55
	return f
end
-- art with a black outline and a drop shadow: black copies underneath, in a holder that can float
local function sticker(parent, name, a, cx, cy, size, z, float)
	if a == nil then return nil end
	local h = new("Frame", { Name = name, BackgroundTransparency = 1, Position = UDim2.fromOffset(cx, cy), Size = UDim2.fromOffset(0, 0), ZIndex = z }, parent)
	for _, d in ipairs({ { 0, 7, 0.5 }, { -3, 0 }, { 3, 0 }, { 0, -3 }, { 0, 3 } }) do
		art(h, "Ink", a, d[1], d[2], size, z, d[3]).ImageColor3 = BLACK
	end
	art(h, "Art", a, 0, 0, size, z)
	if float then h:SetAttribute("Float", cy) end
	return h
end

-- Native vector glyphs keep the HUD recognizable while external icon packs are unavailable.
-- The 64x64 drawing grid scales with the requested size and uses the same bold, outlined style.
local function vectorGlyph(parent, name, kind, cx, cy, size, palette, z)
	local scale = size / 64
	local main = palette and palette[1] or WHITE
	local accent = palette and palette[2] or WHITE
	local root = new("Frame", {
		Name = name,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromOffset(cx, cy),
		Size = UDim2.fromOffset(size, size),
		ZIndex = z or 5,
	}, parent)
	local baseZ = z or 5
	local function part(partName, x, y, w, h, color, rotation, radius, outline)
		local f = new("Frame", {
			Name = partName,
			BackgroundColor3 = color,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromOffset(x * scale, y * scale),
			Size = UDim2.fromOffset(w * scale, h * scale),
			Rotation = rotation or 0,
			ZIndex = baseZ + 1,
		}, root)
		round(f, math.max(1, (radius or math.min(w, h) / 2) * scale))
		if outline ~= false then
			ink(f, math.max(1.4, 2.6 * scale), outline or BLACK)
		end
		return f
	end
	local function strokeLine(lineName, x1, y1, x2, y2, thickness, color)
		local dx, dy = x2 - x1, y2 - y1
		local length = math.sqrt(dx * dx + dy * dy)
		local angle = math.deg(math.atan2(dy, dx))
		local mx, my = (x1 + x2) / 2, (y1 + y2) / 2
		part(lineName .. "Outline", mx, my, length, thickness + 5, BLACK, angle, (thickness + 5) / 2, false)
		return part(lineName, mx, my, length, thickness, color, angle, thickness / 2, false)
	end
	if kind == "upgrade" then
		strokeLine("Base", 10, 55, 55, 55, 4, WHITE)
		part("BarOne", 18, 45, 9, 17, accent, 0, 3)
		part("BarTwo", 32, 38, 9, 31, main, 0, 3)
		part("BarThree", 46, 29, 9, 49, accent, 0, 3)
		strokeLine("Trend", 13, 35, 44, 13, 5, WHITE)
		strokeLine("ArrowHeadA", 44, 13, 43, 26, 4, WHITE)
		strokeLine("ArrowHeadB", 44, 13, 31, 14, 4, WHITE)
	elseif kind == "index" then
		part("LeftPage", 23, 33, 23, 38, WHITE, -4, 5)
		part("RightPage", 42, 33, 23, 38, accent, 4, 5)
		strokeLine("Spine", 32, 17, 32, 59, 4, BLACK)
		strokeLine("LeftLineA", 17, 31, 27, 31, 2.5, main)
		strokeLine("LeftLineB", 17, 40, 27, 40, 2.5, main)
		strokeLine("RightLineA", 37, 31, 47, 31, 2.5, main)
		strokeLine("RightLineB", 37, 40, 47, 40, 2.5, main)
	elseif kind == "backpack" then
		part("Bag", 32, 39, 39, 38, main, 0, 9)
		part("Pocket", 32, 48, 25, 16, accent, 0, 5)
		part("Handle", 32, 14, 21, 12, accent, 0, 5)
		part("HandleCutout", 32, 15, 10, 5, BLACK, 0, 3, false)
		strokeLine("LeftStrap", 10, 29, 16, 54, 5, WHITE)
		strokeLine("RightStrap", 54, 29, 48, 54, 5, WHITE)
		strokeLine("PocketSeam", 22, 46, 42, 46, 2.5, WHITE)
	elseif kind == "fruit" then
		part("FruitLeft", 25, 40, 28, 34, main, -8, 15)
		part("FruitRight", 40, 40, 28, 34, accent, 8, 15)
		strokeLine("Stem", 32, 20, 35, 10, 4, Color3.fromRGB(105, 65, 30))
		part("Leaf", 43, 15, 19, 9, M.COLOR.green[1], -28, 6)
		part("Shine", 18, 34, 6, 11, WHITE, -25, 3, false)
	elseif kind == "modes" then
		strokeLine("BladeA", 13, 51, 49, 15, 5, WHITE)
		strokeLine("BladeB", 15, 15, 51, 51, 5, accent)
		strokeLine("GuardA", 10, 37, 25, 52, 5, main)
		strokeLine("GuardB", 39, 12, 54, 27, 5, main)
		part("HiltA", 10, 55, 10, 10, accent, 45, 3)
		part("HiltB", 54, 9, 10, 10, WHITE, 45, 3)
	elseif kind == "waves" then
		-- Tres oleajes compactos: se distinguen incluso cuando el icono se reduce en el HUD.
		for row = 0, 2 do
			local y = 20 + row * 13
			strokeLine("Wave" .. row .. "A", 9, y + 4, 21, y - 3, 5, WHITE)
			strokeLine("Wave" .. row .. "B", 21, y - 3, 34, y + 4, 5, accent)
			strokeLine("Wave" .. row .. "C", 34, y + 4, 48, y - 3, 5, WHITE)
		end
		part("WaveSpark", 53, 12, 6, 6, M.COLOR.gold[1], 45, 3, false)
	elseif kind == "boss" then
		-- Máscara de criatura con cuernos y ojos brillantes para identificar el reto de jefes.
		strokeLine("HornLeftOuter", 17, 27, 8, 11, 6, WHITE)
		strokeLine("HornLeftInner", 8, 11, 22, 20, 5, accent)
		strokeLine("HornRightOuter", 47, 27, 56, 11, 6, WHITE)
		strokeLine("HornRightInner", 56, 11, 42, 20, 5, accent)
		part("BossFace", 32, 37, 39, 39, main, 0, 10)
		part("BossBrowLeft", 23, 28, 12, 5, accent, -18, 3)
		part("BossBrowRight", 41, 28, 12, 5, accent, 18, 3)
		part("BossEyeLeft", 23, 37, 7, 9, WHITE, 0, 3)
		part("BossEyeRight", 41, 37, 7, 9, WHITE, 0, 3)
		part("BossMouth", 32, 52, 18, 5, BLACK, 0, 2, false)
		strokeLine("BossFangLeft", 27, 48, 30, 54, 2.5, WHITE)
		strokeLine("BossFangRight", 37, 54, 40, 48, 2.5, WHITE)
	elseif kind == "home" then
		strokeLine("RoofLeft", 8, 31, 32, 10, 6, WHITE)
		strokeLine("RoofRight", 32, 10, 56, 31, 6, WHITE)
		part("House", 32, 42, 38, 30, main, 0, 5)
		part("Door", 32, 50, 12, 22, accent, 0, 3)
		part("WindowLeft", 20, 39, 7, 7, WHITE, 0, 2)
		part("WindowRight", 44, 39, 7, 7, WHITE, 0, 2)
	elseif kind == "settings" then
		for i = 0, 7 do
			local angle = i * 45
			local rad = math.rad(angle)
			local x = 32 + math.cos(rad) * 23
			local y = 32 + math.sin(rad) * 23
			part("Tooth" .. i, x, y, 13, 11, main, angle, 3)
		end
		part("Gear", 32, 32, 37, 37, accent, 0, 18)
		part("GearHole", 32, 32, 15, 15, BLACK, 0, 7, false)
		part("GearCore", 32, 32, 7, 7, WHITE, 0, 3, false)
	elseif kind == "coin" then
		part("Coin", 32, 32, 43, 43, main, 0, 22)
		part("CoinInner", 32, 32, 29, 29, accent, 0, 15)
		part("CoinMark", 32, 32, 7, 21, WHITE, 0, 3, false)
	elseif kind == "gem" then
		part("GemShadow", 32, 34, 38, 38, BLACK, 45, 5, false)
		part("Gem", 32, 30, 35, 35, main, 45, 5)
		strokeLine("GemFacet", 18, 28, 46, 28, 2.5, WHITE)
		strokeLine("GemCut", 32, 17, 32, 45, 2.5, accent)
	elseif kind == "clover" then
		strokeLine("Stem", 33, 38, 43, 57, 4, accent)
		part("LeafA", 23, 23, 21, 21, main, 0, 10)
		part("LeafB", 41, 23, 21, 21, main, 0, 10)
		part("LeafC", 23, 40, 21, 21, main, 0, 10)
		part("LeafD", 41, 40, 21, 21, main, 0, 10)
		part("Heart", 32, 32, 12, 12, accent, 45, 4)
	elseif kind == "crown" then
		part("Band", 32, 48, 44, 12, accent, 0, 4)
		part("SpikeL", 17, 33, 10, 26, main, -14, 4)
		part("SpikeM", 32, 28, 11, 34, main, 0, 4)
		part("SpikeR", 47, 33, 10, 26, main, 14, 4)
		part("JewelL", 15, 18, 8, 8, WHITE, 0, 4)
		part("JewelM", 32, 11, 9, 9, WHITE, 0, 4)
		part("JewelR", 49, 18, 8, 8, WHITE, 0, 4)
		part("Stud", 32, 48, 8, 5, WHITE, 0, 2, false)
	elseif kind == "potion" then
		part("Flask", 32, 40, 36, 32, main, 0, 16)
		part("Neck", 32, 20, 13, 22, WHITE, 0, 4)
		part("Cork", 32, 9, 17, 9, accent, 0, 4)
		part("Shine", 23, 38, 5, 14, WHITE, 0, 3, false)
	end
	return root
end

local function rays(parent, cx, cy, size, z, col)
	local r = art(parent, "Rays", M.ART.rays, cx, cy, size, z, 0.1)
	r.ImageColor3 = col or WHITE; r:SetAttribute("Spin", true)
	return r
end
-- centre anchored with its own scale, for the cascade on open and hover; its children's coordinates do not change
local function lift(f)
	f.AnchorPoint = Vector2.new(0.5, 0.5); f.Position = f.Position + UDim2.fromOffset(f.Size.X.Offset / 2, f.Size.Y.Offset / 2)
	new("UIScale", { Name = "Lift" }, f); f:SetAttribute("Reveal", true)
	return f
end
-- pressable: outline, lip, gradient face, studs. Centre anchored, so hover and press scale from its middle. x, y, w, h are the button without its outline
local function button(parent, name, x, y, w, h, r, pal, z, o)
	o = o or {}
	local b = new("TextButton", { Name = name, Text = "", AutoButtonColor = false, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x + w / 2, y + h / 2), Size = UDim2.fromOffset(w, h), BackgroundColor3 = pal[3], ZIndex = z or 4 }, parent)
	round(b, r); ink(b, 4)
	local face = new("Frame", { Name = "Face", Size = UDim2.new(1, 0, 1, -(o.lip or 4)), ZIndex = b.ZIndex }, b)
	round(face, r - 1); grad(face, pal[1], pal[2])
	if not o.plain then studs(face, Vector2.new(48, 48), o.studs or 0.55, r - 1) end
	new("UIScale", { Name = "Pop" }, b)
	b:SetAttribute("Pressable", true)
	if o.action then b:SetAttribute("Action", o.action) end
	if o.offer then b:SetAttribute("Offer", o.offer) end
	return b
end
-- offer.priceText replaces the Robux price (gems, gold...); offer.action names the handler (default "buy"); cfg.noGift drops the gift button, since game passes cannot be gifted
local function price(parent, x, y, w, h, offer, cfg, z)
	local bx, bw = x, w
	if not cfg.noGift then
		local gift = button(parent, "Gift", x, y, h, h, 12, M.COLOR.purple, z, { action = "gift", offer = offer.id })
		art(gift, "Icon", cfg.giftIcon or M.ART.gift, h / 2, (h - 4) / 2, h - 12, gift.ZIndex + 1)
		bx, bw = x + h + 10, w - h - 10
	end
	local b = button(parent, "Buy", bx, y, bw, h, 12, offer.buyColor or M.COLOR.lime, z, { action = offer.action or "buy", offer = offer.id })
	local label = offer.priceText or (ROBUX .. " " .. offer.price)
	text(b, "Price", label, bw / 2, offer.sub and (h / 2 - 8) or (h / 2 - 2), math.floor(h * (offer.sub and 0.42 or 0.52)), b.ZIndex + 1)
	if offer.sub then text(b, "Sub", offer.sub, bw / 2, h - 11, 14, b.ZIndex + 2) end
end
local function closeButton(parent, x, y)
	-- no studs on the X
	local c = button(parent, "Close", x, y, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	text(c, "X", "X", 33, 32, 56, 10)
	return c
end
local function screen(parent, name, w, h, pivot, kind)
	local gui = new("ScreenGui", { Name = name, ResetOnSpawn = false, IgnoreGuiInset = true, DisplayOrder = 40, ZIndexBehavior = Enum.ZIndexBehavior.Sibling }, parent)
	gui:SetAttribute("FolkStud", kind); gui:SetAttribute("NeedW", pivot and 860 or w + 64); gui:SetAttribute("NeedH", h + (pivot and 21 or 90))
	local root = new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = pivot or Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(w, h) }, gui)
	new("UIScale", { Name = "Fit" }, root)   -- separate scales: a screen size change during the pop cannot leave a wrong size
	local s = new("Frame", { Name = "Stage", BackgroundTransparency = 1, AnchorPoint = pivot or Vector2.new(0.5, 0.5), Position = UDim2.fromScale(pivot and pivot.X or 0.5, pivot and pivot.Y or 0.5), Size = UDim2.fromScale(1, 1) }, root)
	new("UIScale", { Name = "Pop" }, s)
	return gui, s
end

------------------------------------------------------------------ shop
local W, H, TABW = 880, 620, 164
local function featured(c, y, w, d, cfg)
	local h = 372
	shadow(c, "Featured", 0, y, w, h, 14, 1)
	local b = rect(c, "SecFeatured", 0, y, w, h, 14, 2)
	grad(b, hex("3A0080"), hex("C4006A"))
	local st = ink(b, 4, WHITE)
	new("UIGradient", { Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, hex("FF9F00")), ColorSequenceKeypoint.new(0.5, hex("FF2BD6")), ColorSequenceKeypoint.new(1, hex("00BFFF")) }) }, st):SetAttribute("Turn", true)
	-- a picture background has no studs; the gradient alone does
	if d.background then round(new("ImageLabel", { Name = "Background", BackgroundTransparency = 1, Image = d.background, ScaleType = Enum.ScaleType.Crop, Size = UDim2.fromScale(1, 1), ZIndex = 2 }, b), 14)
	else studs(b, Vector2.new(48, 48), 0.78, 14, 2) end
	if d.tag then text(b, "Tag", d.tag, 62, 40, 25, 5, hex("FFE600"), nil, -10):SetAttribute("Wiggle", -10) end
	local title = text(b, "Title", d.title, w / 2, 38, 44, 5)
	new("UIGradient", { Rotation = 90, Color = ColorSequence.new(hex("FFE600"), hex("FF8A00")) }, title)
	if d.timer then
		local t = rect(b, "Timer", w - 142, 14, 128, 52, 12, 4); grad(t, hex("FF1F2A"), hex("C8000F")); ink(t, 3); studs(t, Vector2.new(48, 48), 0.7, 12, 4)
		text(t, "Line1", d.timer[1], 64, 16, 16, 5); text(t, "Line2", d.timer[2], 64, 36, 18, 5)
		lift(t):SetAttribute("Beat", true)
	end
	rays(b, 103, 167, 230, 3, hex("FFE600"))
	sticker(b, "Hero", d.hero, 103, 167, 160, 4, true)
	for i, o in ipairs(d.odds or {}) do
		local cw, x, col = 118, 200 + (i - 1) * 123, o.color or M.RARITY[o.rarity] or M.RARITY.Rare
		local top = 110 - i * 4
		lift(shadow(b, "Odds" .. i, x, top, cw, 244 - top, 12, 3))
		local card = rect(b, "Odds" .. i, x, top, cw, 244 - top, 12, 3); ink(card, 3)   -- black: a rarity coloured outline vanishes against the face
		grad(card, col:Lerp(BLACK, 0.2), col); studs(card, Vector2.new(48, 48), 0.72, 12, 3); lift(card)
		if i >= #d.odds - 1 then rays(card, cw / 2, 58, 130, 3) end
		sticker(card, "Item", o.art or M.ART.sword, cw / 2, 58, 118 + i * 6, 4)
		text(card, "Rarity", string.upper(o.rarity), cw / 2, 244 - top - 16, #o.rarity > 7 and 15 or 18, 5, col)
		text(card, "Chance", o.chance, cw - 4, 2, 24, 6, WHITE, "right", 8)
	end
	if d.goal then
		local goal = rect(b, "Goal", 16, 254, w - 32, 36, 18, 3, hex("140A24")); ink(goal, 2.5); goal.BackgroundTransparency = 0.2
		text(goal, "Text", d.goal[1], 20, 18, 19, 4, WHITE, "left")
		text(goal, "Count", d.goal[2], w - 54, 18, 19, 4, hex("00E5FF"), "right")
	end
	for i, o in ipairs(d.deals or {}) do
		local x = 16 + (i - 1) * 201
		if o.best then local best = rect(b, "BestValue", x - 6, 298, 198, 66, 14, 3); best.BackgroundTransparency = 1; ink(best, 4, hex("FFE600")); best:SetAttribute("Glint", true) end
		price(b, x, 302, 186, 58, o, cfg, 4)
		if o.off then text(b, "Off" .. i, o.off, x + 170, 299, 15, 7, WARN, nil, 6):SetAttribute("Wiggle", 6) end
	end
	return y + h + 14
end
local function heading(c, name, str, y, w)
	text(c, name, str, w / 2, y + 20, 34, 3)
	rect(c, name .. "Line", 0, y + 44, w, 3, 2, 2, hex("D6D6D6"))
	return y + 60
end
local function crates(c, y, list, cfg)
	local cw, gap, h = 268, 12, 392
	for i, d in ipairs(list) do
		local pal = d.color or M.COLOR.blue
		local x = (i - 1) * (cw + gap)
		lift(shadow(c, "Crate" .. i, x, y, cw, h, 16, 1))
		local f = rect(c, "Crate" .. i, x, y, cw, h, 16, 2, pal[3]); ink(f, 4); lift(f)
		local face = rect(f, "Face", 0, 0, cw, h - 6, 15, 2); grad(face, pal[1], pal[2]); studs(face, Vector2.new(48, 48), 0.72, 15)
		text(f, "Rank", d.rank, cw / 2, 28, 28, 5, pal[1])
		text(f, "Name", d.name, cw / 2, 62, 27, 5)
		rays(f, cw / 2, 150, 250, 3, pal[1]:Lerp(WHITE, 0.4))
		sticker(f, "Item", d.art, cw / 2, 158, 180, 4, true)   -- overlaps the strip below on purpose
		local band = rect(f, "Contents", 0, 238, cw, 72, nil, 3, BLACK); band.BackgroundTransparency = 0.6; band.ClipsDescendants = true
		for k, p in ipairs(d.contents or {}) do
			local px = -16 + (k - 1) * 73
			sticker(band, "Item" .. k, p.art or M.ART.sword, px, 24, 72, 4)
			text(band, "Odds" .. k, p.chance, px, 58, 15, 5)
		end
		price(f, 14, 320, cw - 28, 54, d, cfg, 4)
	end
	return y + h + 14
end
local function bundle(c, y, w, d, cfg)
	local h = 250
	shadow(c, "Bundle", 0, y, w, h, 16, 1)
	local f = rect(c, "Bundle", 0, y, w, h, 16, 2, hex("6A00B8")); ink(f, 4)
	local RAINBOW = ColorSequence.new({ ColorSequenceKeypoint.new(0, hex("7CFF00")), ColorSequenceKeypoint.new(0.3, hex("FF9F00")), ColorSequenceKeypoint.new(0.55, hex("FF0A3C")), ColorSequenceKeypoint.new(0.8, hex("D400FF")), ColorSequenceKeypoint.new(1, hex("2B5CFF")) })
	local face = rect(f, "Face", 0, 0, w, h - 8, 15, 2); grad(face, RAINBOW, nil, 0):SetAttribute("Slide", true); studs(face, Vector2.new(48, 48), 0.78, 15)
	local title = text(f, "Title", d.title, 18, 32, 34, 5, WHITE, "left")
	new("UIGradient", { Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, hex("A8FF00")), ColorSequenceKeypoint.new(0.5, hex("FF2BD6")), ColorSequenceKeypoint.new(1, hex("00A2FF")) }) }, title)
	if d.limited then text(f, "Limited", d.limited, w - 16, 2, 25, 7, hex("FFC800"), "right"):SetAttribute("Wiggle", 0) end
	for i, l in ipairs(d.lines or {}) do text(f, "Line" .. i, l[1], 18, 42 + i * 33, 21, 5, l[2] or WHITE, "left") end
	-- show: image ids, or { glyph = "coin", color = M.COLOR.gold } for the vector drawings
	local shown = d.show or {}
	local step = 112
	for i, a in ipairs(shown) do
		local cx = w - 16 - #shown * step + step / 2 + (i - 1) * step
		if type(a) == "table" and a.glyph then vectorGlyph(f, "Show" .. i, a.glyph, cx, 150, 104, a.color, 4)
		else sticker(f, "Show" .. i, a, cx, 150, 130, 4, true) end
	end
	if d.off then
		local burst = rect(f, "Off", w - 96, 14, 74, 74, 37, 7, WARN); ink(burst, 3); burst.Rotation = 8
		text(burst, "Label", d.off, 37, 37, 24, 8)
	end
	if d.old then
		text(f, "OldPrice", ROBUX .. " " .. d.old, 120, 176, 20, 7, WARN)
		rect(f, "Strike", 86, 175, 68, 3, 1, 8, WARN)
	end
	price(f, 18, 184, 250, 48, d, cfg, 4)
	return y + h + 14
end
-- art as an image when there is one, otherwise the vector drawing named by glyph
local function icon(parent, name, d, cx, cy, size, z, float)
	if d.art then return sticker(parent, name, d.art, cx, cy, size, z, float) end
	if d.glyph then return vectorGlyph(parent, name, d.glyph, cx, cy, size, d.color or M.COLOR.amber, z) end
	return nil
end
-- text that wraps and shrinks to its box instead of spilling past the card
local function fitText(parent, name, str, x, y, w, h, size, z, col, align)
	local l = new("TextLabel", { Name = name, BackgroundTransparency = 1, FontFace = FONT, Text = str, TextColor3 = col or WHITE, TextScaled = true, TextWrapped = true,
		TextXAlignment = align or Enum.TextXAlignment.Center, TextYAlignment = Enum.TextYAlignment.Center, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), ZIndex = z }, parent)
	new("UITextSizeConstraint", { MaxTextSize = size, MinTextSize = 10 }, l)
	new("UIStroke", { Name = "UIStroke", Thickness = 3, Color = BLACK, LineJoinMode = TEXT_JOIN }, l)
	return l
end
-- two cards per row. Each is named "Pass" .. id so the screen can find it and mark it as owned
local function passes(c, y, list, cfg)
	local cw, gap, h = 408, 12, 226
	for i, d in ipairs(list) do
		local pal = d.color or M.COLOR.amber
		local x = ((i - 1) % 2) * (cw + gap)
		local top = y + math.floor((i - 1) / 2) * (h + gap)
		local key = "Pass" .. (d.id or i)
		lift(shadow(c, key, x, top, cw, h, 16, 1))
		local f = rect(c, key, x, top, cw, h, 16, 2, pal[3]); ink(f, 4); lift(f)
		local face = rect(f, "Face", 0, 0, cw, h - 6, 15, 2); grad(face, pal[1], pal[2]); studs(face, Vector2.new(48, 48), 0.72, 15)
		rays(f, 84, 92, 190, 3, pal[1]:Lerp(WHITE, 0.4))
		icon(f, "Icon", d, 84, 92, d.art and 140 or 112, 4, true)
		fitText(f, "Title", d.title, 156, 20, 240, 46, 34, 5)
		fitText(f, "Desc", d.desc, 156, 72, 240, 62, 21, 5)
		if d.tag then
			local pill = rect(f, "Tag", 14, 176, 140, 30, 15, 6, WARN); grad(pill, M.COLOR.red[1], M.COLOR.red[3]); ink(pill, 3)
			text(pill, "Label", d.tag, 70, 15, 17, 7)
			pill:SetAttribute("Wiggle", 0)
		end
		price(f, 166, 146, 228, 56, d, cfg, 4)
	end
	return y + math.ceil(#list / 2) * (h + gap) + 2
end
-- one wide card per exchange: title and rate on the left, x1 / x10 / MAX buttons on the right
local function trades(c, y, list, cfg, w)
	local h, gap = 130, 12
	for i, d in ipairs(list) do
		local pal = d.color or M.COLOR.gold
		local top = y + (i - 1) * (h + gap)
		local key = "Trade" .. (d.id or i)
		lift(shadow(c, key, 0, top, w, h, 16, 1))
		local f = rect(c, key, 0, top, w, h, 16, 2, pal[3]); ink(f, 4); lift(f)
		local face = rect(f, "Face", 0, 0, w, h - 6, 15, 2); grad(face, pal[1], pal[2]); studs(face, Vector2.new(48, 48), 0.72, 15)
		rays(f, 70, 62, 150, 3, pal[1]:Lerp(WHITE, 0.4))
		icon(f, "Icon", d, 70, 62, 84, 4, true)
		fitText(f, "Title", d.title, 124, 22, 210, 44, 32, 5, WHITE, Enum.TextXAlignment.Left)
		fitText(f, "Rate", d.rate, 124, 70, 210, 34, 21, 5, WHITE, Enum.TextXAlignment.Left)
		for k, step in ipairs({ { "x1", "1" }, { "x10", "10" }, { "MÁX", "max" } }) do
			local b = button(f, "Trade" .. step[2], 350 + (k - 1) * 156, 26, 144, 64, 12, M.COLOR.lime, 4, { action = "exchange", offer = d.direction .. ":" .. step[2] })
			text(b, "Label", step[1], 72, 28, 30, b.ZIndex + 1)
		end
	end
	return y + #list * (h + gap) + 2
end
-- gold and gems the player holds, always visible at the top of the shop
local function wallet(c, y, w)
	local half = (w - 12) / 2
	for i, spec in ipairs({ { "Gold", "ORO", "coin", M.COLOR.gold }, { "Gems", "GEMAS", "gem", M.COLOR.green } }) do
		local chip = rect(c, "Wallet" .. spec[1], (i - 1) * (half + 12), y, half, 52, 14, 2, BLACK); chip.BackgroundTransparency = 0.3; ink(chip, 3)
		vectorGlyph(chip, "Icon", spec[3], 34, 26, 40, spec[4], 4)
		text(chip, "Name", spec[2], 66, 26, 20, 4, spec[4][1], "left")
		text(chip, "Value", "0", half - 16, 26, 28, 4, WHITE, "right")
	end
	return y + 64
end

-- the window every scrolling screen shares
local function shell(parent, cfg, defaultName, kind, defaultTitle, defaultIcon)
	local gui, s = screen(parent, cfg.name or defaultName, W + TABW, H, nil, kind)
	shadow(s, "Window", -2, 4, W + 4, H + 4, 16, 1)
	-- Exterior: panel oscuro con degradado violeta, borde interior luminoso y textura de puntos muy suave.
	local win = rect(s, "Window", 0, 0, W, H, 18, 1); ink(win, 4)
	grad(win, hex("2A1657"), hex("0C0624"))
	studs(win, Vector2.new(40, 40), 0.9, 14, 1)
	local rim = rect(win, "Rim", 8, 8, W - 16, H - 16, 14, 2); rim.BackgroundTransparency = 1
	new("UIStroke", { Name = "UIStroke", Thickness = 2, Color = hex("8F5BFF"), Transparency = 0.35 }, rim)
	sticker(s, "Icon", cfg.icon or defaultIcon, 18, -3, 84, 8)
	text(s, "Title", cfg.title or defaultTitle, 66, -2, 50, 8, WHITE, "left")   -- letters centred on the border line, which is 2 above the frame's top
	closeButton(s, W - 42, -26)
	local scroll = new("ScrollingFrame", { Name = "Scroll", BackgroundTransparency = 1, Position = UDim2.fromOffset(12, 34), Size = UDim2.fromOffset(W - 24, H - 46), ScrollBarThickness = 6, ScrollBarImageColor3 = hex("9A9A9A"),
		BottomImage = "", TopImage = "", ZIndex = 2, ScrollingDirection = Enum.ScrollingDirection.Y, CanvasSize = UDim2.new() }, win)
	local cw = W - 24 - 18
	local c = new("Frame", { Name = "Content", BackgroundTransparency = 1, Position = UDim2.fromOffset(4, 6), Size = UDim2.fromOffset(cw, 10), ZIndex = 2 }, scroll)
	return gui, s, c, cw, scroll
end
local function sideTabs(s, tabs, cfg)
	for i, t in ipairs(tabs) do
		shadow(s, "Tab" .. t[1], W + 16, 40 + (i - 1) * 82, 142, 68, 14, 2)
		local b = button(s, "Tab" .. t[1], W + 16, 40 + (i - 1) * 82, 142, 68, 14, t[4], 3)
		b:SetAttribute("Jump", t[2])
		local tabArt = cfg.tabIcons and cfg.tabIcons[t[1]] or t[3]
		if tabArt then sticker(b, "Icon", tabArt, 71, 28, 66, b.ZIndex + 1)
		elseif t[5] then vectorGlyph(b, "Icon", t[5], 71, 26, 46, t[4], b.ZIndex + 1) end
		text(b, "Label", t[1], 71, 32, 24, b.ZIndex + 2)
	end
end

-- cfg: featured, crates, bundle, passes (as before) plus wallet = true, potions = { offers }, trades = { exchanges },
-- noGift = true (no gift button) and labels = { bundles, passes, potions, trades } to rename the sections and their tabs
function M.shop(parent, cfg)
	local gui, s, c, cw, scroll = shell(parent, cfg, "FolkShop", "shop", "Shop", M.ART.star)
	local L = cfg.labels or {}
	local y, tabs = 0, {}
	if cfg.wallet then y = wallet(c, y, cw) end
	if cfg.featured then y = featured(c, y, cw, cfg.featured, cfg); table.insert(tabs, { "Featured", "SecFeatured", cfg.featured.hero, M.COLOR.green }) end
	if cfg.crates then y = heading(c, "SecCrates", "CRATES", y, cw); y = crates(c, y, cfg.crates, cfg); table.insert(tabs, { "Crates", "SecCrates", cfg.crates[1] and cfg.crates[1].art, M.COLOR.blue }) end
	if cfg.bundle then
		local name = L.bundles or "BUNDLES"
		y = heading(c, "SecBundles", name, y, cw); y = bundle(c, y, cw, cfg.bundle, cfg)
		table.insert(tabs, { L.bundles or "Bundles", "SecBundles", cfg.bundle.show and cfg.bundle.show[1] and type(cfg.bundle.show[1]) ~= "table" and cfg.bundle.show[1] or nil, M.COLOR.pink, cfg.bundle.glyph })
	end
	if cfg.passes then
		y = heading(c, "SecPasses", L.passes or "PASSES", y, cw); y = passes(c, y, cfg.passes, cfg)
		table.insert(tabs, { L.passes or "Passes", "SecPasses", cfg.passes[1] and cfg.passes[1].art, M.COLOR.orange, cfg.passes[1] and cfg.passes[1].glyph })
	end
	if cfg.potions then
		y = heading(c, "SecPotions", L.potions or "POTIONS", y, cw); y = passes(c, y, cfg.potions, cfg)
		table.insert(tabs, { L.potions or "Potions", "SecPotions", nil, M.COLOR.purple, "potion" })
	end
	if cfg.trades then
		y = heading(c, "SecTrades", L.trades or "EXCHANGE", y, cw); y = trades(c, y, cfg.trades, cfg, cw)
		table.insert(tabs, { L.trades or "Exchange", "SecTrades", nil, M.COLOR.gold, "coin" })
	end
	c.Size = UDim2.fromOffset(cw, y); scroll.CanvasSize = UDim2.fromOffset(0, y + 12)
	sideTabs(s, tabs, cfg)
	return gui
end

------------------------------------------------------------------ quests. Sections scroll like the shop; a row shows Go, Claim or Done from its progress
local function setRow(f, have, need, state, secs)
	state = state or (have >= need and "ready" or "go")
	local frac = math.clamp(have / math.max(need, 1), 0, 1)
	local track = f.Track
	track.Fill.Visible = frac > 0
	local size = UDim2.fromOffset(math.max(28, frac * track.Size.X.Offset), 28)
	if secs and not M.PREFERENCES.reducedMotion and not GuiService.ReducedMotionEnabled then
		TS:Create(track.Fill, TweenInfo.new(secs, Enum.EasingStyle.Quad), { Size = size }):Play()
	else
		track.Fill.Size = size
	end
	f.Count.Text = have .. "/" .. need
	f.Claim.Visible = state == "ready"; f.Go.Visible = state == "go"; f.Done.Visible = state == "done"
	f.Rays.Visible = state == "ready" or f:GetAttribute("Hero") == true
	f:SetAttribute("Glint", state == "ready")
end
local function questRow(c, y, w, q)
	local h, pal = 118, q.color or M.COLOR.blue
	lift(shadow(c, "Quest" .. q.id, 0, y, w, h, 16, 1))
	local f = rect(c, "Quest" .. q.id, 0, y, w, h, 16, 2, pal[3]); ink(f, 4); lift(f)
	f:SetAttribute("NoHover", true); f:SetAttribute("Hero", q.hero == true)
	local face = rect(f, "Face", 0, 0, w, h - 6, 15, 2); grad(face, pal[1], pal[2]); studs(face, Vector2.new(48, 48), 0.72, 15)
	rays(f, 62, 54, 130, 3)
	sticker(f, "Icon", q.icon or M.ART.star, 62, 54, 88, 4, true)
	text(f, "Title", q.title, 122, 26, 28, 5, WHITE, "left")
	text(f, "Desc", q.desc, 122, 52, 18, 5, WHITE, "left")
	local track = rect(f, "Track", 122, 72, 420, 28, 14, 3, WHITE); ink(track, 3)
	grad(rect(track, "Fill", 0, 0, 28, 28, 14, 3), M.COLOR.lime[1], M.COLOR.lime[2])
	text(f, "Count", "", 332, 86, 18, 5)
	sticker(f, "RewardIcon", q.rewardIcon or M.ART.star, 596, 38, 52, 4)
	text(f, "Reward", q.reward, 596, 82, 22, 5, hex("FFE600"))
	text(button(f, "Claim", 668, 24, 150, 64, 14, M.COLOR.lime, 4, { action = "claim", offer = q.id }), "Label", "CLAIM", 75, 28, 28, 5)
	text(button(f, "Go", 668, 24, 150, 64, 14, M.COLOR.blue, 4, { action = "go", offer = q.id }), "Label", "GO", 75, 28, 28, 5)
	local done = rect(f, "Done", 668, 24, 150, 60, 14, 3); grad(done, M.COLOR.lime[1], M.COLOR.lime[2]); ink(done, 4)
	text(done, "Label", "DONE!", 75, 30, 28, 4)
	setRow(f, q.have or 0, q.need or 1, q.state)
	return y + h + 12
end
function M.quests(parent, cfg)
	local gui, s, c, cw = shell(parent, cfg, "FolkQuests", "quests", "Quests", M.ART.quest)
	local y, tabs = 0, {}
	for _, sec in ipairs(cfg.sections) do
		local id = "Sec" .. sec.name
		local top = y
		y = heading(c, id, string.upper(sec.name), y, cw)
		if sec.timer then
			local t = rect(c, id .. "Timer", cw - 250, top + 2, 214, 36, 12, 4); grad(t, hex("FF1F2A"), hex("C8000F")); ink(t, 3); studs(t, Vector2.new(48, 48), 0.7, 12, 4)
			text(t, "Text", sec.timer, 107, 18, 18, 5)
			lift(t):SetAttribute("Beat", true)
		end
		for _, q in ipairs(sec.quests) do y = questRow(c, y, cw, q) end
		y += 6
		table.insert(tabs, { sec.name, id, sec.icon, sec.color or M.COLOR.green })
	end
	c.Size = UDim2.fromOffset(cw, y); s.Window.Scroll.CanvasSize = UDim2.fromOffset(0, y + 12)
	sideTabs(s, tabs, cfg)
	return gui
end
-- show new progress or a claim. Progress and rewards belong on the server: call this with what it sends back. Leave have and need nil to keep the counts
function M.setQuest(gui, id, have, need, state)
	local f = gui.Root.Stage.Window.Scroll.Content:FindFirstChild("Quest" .. id)
	if not f then return end
	have, need = have or tonumber(f.Count.Text:match("^%d+")), need or tonumber(f.Count.Text:match("%d+$"))
	setRow(f, have, need, state, 0.3)
	if state == "done" and not M.PREFERENCES.reducedMotion and not GuiService.ReducedMotionEnabled then
		f.Lift.Scale = 1.04
		TS:Create(f.Lift, TweenInfo.new(0.4, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	elseif state == "done" then
		f.Lift.Scale = 1
	end
end

------------------------------------------------------------------ item screens: tiles scroll on the left, and the selected item's card stays on the right
local PANELW = 258
local function rarityPal(r)
	local c = M.COLOR
	return ({ Common = c.green, Rare = c.blue, Epic = c.hudPurple, Legendary = c.gold, Mythic = c.crimson, Divine = c.pink })[r] or c.blue
end
-- a locked item is a black silhouette called ???
local function setLocked(b, locked)
	b.Icon.Art.ImageColor3 = locked and BLACK or WHITE
	b.Label.Text = locked and "???" or b:GetAttribute("Title")
	b:SetAttribute("Locked", locked)
end
local function itemTile(c, x, y, size, it, section)
	local pal = rarityPal(it.rarity)
	lift(shadow(c, "Item" .. it.id, x, y, size, size, 14, 1))
	local h = lift(rect(c, "Item" .. it.id, x, y, size, size, 14, 2)); h.BackgroundTransparency = 1; h:SetAttribute("NoHover", true)
	local b = button(h, "Tile", 0, 0, size, size, 14, pal, 3, { action = "pick", offer = it.id, lip = 5, studs = 0.72 })
	sticker(b, "Icon", it.art, size / 2, math.floor(size * 0.45), math.floor(size * 0.69), b.ZIndex + 1)
	text(b, "Rarity", string.upper(it.rarity), 8, 14, size >= 120 and 14 or 12, b.ZIndex + 2, pal[1], "left")
	text(b, "Label", it.name, size / 2, size - 20, size >= 120 and 16 or 13, b.ZIndex + 2)
	local e = rect(b, "Equipped", size - 34, -8, 40, 26, 8, b.ZIndex + 3); grad(e, M.COLOR.lime[1], M.COLOR.lime[2]); ink(e, 3)
	text(e, "Text", "E", 20, 12, 18, b.ZIndex + 4)
	e.Visible = it.equipped == true
	local a = type(it.art) == "table" and it.art or { id = it.art }
	local stats = it.stats or {}
	for k, v in pairs({ ArtId = a.id, ArtRot = a.rot or 0, ArtScale = a.scale or 1, Title = it.name, Rarity = it.rarity, Desc = it.desc or "", Stat1 = stats[1] and stats[1][1] or "", Val1 = stats[1] and stats[1][2] or "",
		Stat2 = stats[2] and stats[2][1] or "", Val2 = stats[2] and stats[2][2] or "", UseLabel = it.use or "EQUIP", Section = section }) do b:SetAttribute(k, v) end
	return b
end
-- the selected item's card. It is read only apart from its button, so it does not grow on hover
local function itemCard(s, rewards)
	local px, py, pw, ph = W - PANELW - 12, 52, PANELW, 556
	shadow(s, "Panel", px, py, pw, ph, 16, 2)
	local f = rect(s, "Panel", px, py, pw, ph, 16, 3); ink(f, 4); lift(f); f:SetAttribute("NoHover", true)
	local face = rect(f, "Face", 0, 0, pw, ph - 6, 15, 3); grad(face, WHITE, WHITE); studs(face, Vector2.new(48, 48), 0.72, 15, 3)
	text(f, "Rarity", "", pw / 2, 28, 20, 5)
	text(f, "ItemName", "", pw / 2, 58, 28, 5)   -- not "Name": f.Name would find the property, not this label
	rays(f, pw / 2, 180, 270, 4)
	sticker(f, "Item", M.ART.star, pw / 2, 180, 170, 4, true)
	local d = text(f, "Desc", "", pw / 2, 312, 18, 5); d.AutomaticSize = Enum.AutomaticSize.None; d.Size = UDim2.fromOffset(pw - 28, 50); d.TextWrapped = true
	for i = 1, 2 do
		text(f, "Stat" .. i, "", 18, 352 + i * 34, 20, 5, WHITE, "left")
		text(f, "Val" .. i, "", pw - 18, 352 + i * 34, 22, 5, hex("FFE600"), "right")
	end
	if rewards then
		local r = rect(f, "Rewards", 14, 446, pw - 28, 88, 12, 4); grad(r, M.COLOR.lime[1], M.COLOR.lime[2]); ink(r, 4)
		text(r, "Title", "REWARD", (pw - 28) / 2, 18, 18, 5)
		sticker(r, "Item", M.ART.star, 66, 54, 52, 5)
		text(r, "Value", "", 150, 54, 26, 5, hex("FFE600"))
	else
		local use = button(f, "Use", 14, 462, pw - 28, 72, 14, M.COLOR.lime, 5, { action = "use" })
		text(use, "Label", "EQUIP", (pw - 28) / 2, 34, 34, 6)
		local done = rect(f, "Done", 14, 462, pw - 28, 68, 14, 4); grad(done, M.COLOR.lime[1], M.COLOR.lime[2]); ink(done, 4)
		text(done, "Label", "EQUIPPED", (pw - 28) / 2, 34, 32, 5)
	end
end
local function setArt(holder, id, rot, k, size)
	for _, o in ipairs(holder:GetChildren()) do
		o.Image = id; o.Rotation = rot; o.Size = UDim2.fromOffset(size * k, size * k)
	end
end
-- show an item in the card. Everything comes from attributes on its tile, so tiles edited in Studio keep working
function M.selectItem(gui, id, quiet)
	local stage = gui.Root.Stage
	local content, f = stage.Window.Scroll.Content, stage.Panel
	for _, h in ipairs(content:GetChildren()) do
		local t = h:FindFirstChild("Tile")
		if t then
			local yes = h.Name == "Item" .. id
			t.Outline.Color = yes and hex("FFE600") or BLACK; t.Outline.Thickness = yes and 6 or 4   -- gold: white would vanish against the sheet
		end
	end
	local holder = content:FindFirstChild("Item" .. id)
	if not holder then return end
	gui:SetAttribute("Selected", id)
	local t = holder.Tile
	local A = function(k) return t:GetAttribute(k) end
	local pal, locked = rarityPal(A("Rarity")), A("Locked") == true
	f.BackgroundColor3 = pal[3]; f.Face.UIGradient.Color = ColorSequence.new(pal[1], pal[2])
	f.Rarity.Text = string.upper(A("Rarity")); f.Rarity.TextColor3 = pal[1]
	f.ItemName.Text = locked and "???" or A("Title"); f.Desc.Text = A("Desc")
	for i = 1, 2 do f["Stat" .. i].Text = A("Stat" .. i); f["Val" .. i].Text = A("Val" .. i) end
	setArt(f.Item, A("ArtId"), A("ArtRot"), A("ArtScale"), 170)
	f.Item.Art.ImageColor3 = locked and BLACK or WHITE
	if f:FindFirstChild("Use") then
		f.Use:SetAttribute("Offer", id)
		f.Use.Label.Text = A("UseLabel"); f.Use.LabelDrop.Text = A("UseLabel")
		local on = t.Equipped.Visible
		f.Use.Visible = not on; f.Done.Visible = on
	end
	if f:FindFirstChild("Rewards") then
		setArt(f.Rewards.Item, A("RewardId") or "", 0, 1, 52)
		f.Rewards.Value.Text = A("RewardText") or ""
	end
	if not quiet and not M.PREFERENCES.reducedMotion and not GuiService.ReducedMotionEnabled then
		f.Lift.Scale = 1.04
		TS:Create(f.Lift, TweenInfo.new(0.25, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	else
		f.Lift.Scale = 1
	end
end

function M.backpack(parent, cfg)
	local gui, s, c, _, scroll = shell(parent, cfg, "FolkBackpack", "backpack", "Backpack", M.ART.star)
	local listW, gap = 572, 12
	local size = (listW - gap * 3) / 4
	scroll.Size = UDim2.fromOffset(590, H - 46)
	if cfg.slots then
		local p = rect(s, "Slots", 356, -20, 150, 38, 12, 8); grad(p, M.COLOR.blue[1], M.COLOR.blue[2]); ink(p, 3); studs(p, Vector2.new(48, 48), 0.7, 12, 8)
		text(p, "Text", cfg.slots, 75, 18, 20, 9)
	end
	local y, tabs, first = 0, {}, nil
	for _, sec in ipairs(cfg.sections) do
		local id = "Sec" .. sec.name
		y = heading(c, id, string.upper(sec.name), y, listW)
		for i, it in ipairs(sec.items) do
			itemTile(c, ((i - 1) % 4) * (size + gap), y + math.floor((i - 1) / 4) * (size + gap), size, it, sec.name)
			first = first or it.id
		end
		y += math.ceil(#sec.items / 4) * (size + gap) + 6
		table.insert(tabs, { sec.name, id, sec.icon, sec.color or M.COLOR.green })
	end
	c.Size = UDim2.fromOffset(listW, y); scroll.CanvasSize = UDim2.fromOffset(0, y + 12)
	sideTabs(s, tabs, cfg)
	itemCard(s)
	M.selectItem(gui, first, true)
	return gui
end
-- mark an item as the one worn in its section. Only for items whose button says EQUIP. Tell the server first, and call this with its answer
function M.equipItem(gui, id)
	local content = gui.Root.Stage.Window.Scroll.Content
	local holder = content:FindFirstChild("Item" .. id)
	if not holder or holder.Tile:GetAttribute("UseLabel") ~= "EQUIP" then return end
	for _, h in ipairs(content:GetChildren()) do
		local t = h:FindFirstChild("Tile")
		if t and t:GetAttribute("Section") == holder.Tile:GetAttribute("Section") then t.Equipped.Visible = h == holder end
	end
	M.selectItem(gui, id)
end

------------------------------------------------------------------ index. One block per world: a card, its tiles, and a bar to its reward
local function worldBar(content, section)
	local have, need = 0, 0
	for _, h in ipairs(content:GetChildren()) do
		local t = h:FindFirstChild("Tile")
		if t and t:GetAttribute("Section") == section then
			need += 1
			if not t:GetAttribute("Locked") then have += 1 end
		end
	end
	local bar = content["Sec" .. section .. "Bar"]
	bar.Fill.Visible = have > 0
	bar.Fill.Size = UDim2.fromOffset(math.max(36, have / math.max(need, 1) * bar.Size.X.Offset), 36)
	bar.Count.Text = have .. "/" .. need
end
function M.index(parent, cfg)
	local gui, s, c, _, scroll = shell(parent, cfg, "FolkIndex", "index", "Index", M.ART.star)
	local listW, size, gap, cardW = 572, 106, 8, 112
	scroll.Size = UDim2.fromOffset(590, H - 46 - 76)
	local y, tabs, first = 0, {}, nil
	for _, sec in ipairs(cfg.sections) do
		local id, pal = "Sec" .. sec.name, sec.color or M.COLOR.green
		rect(c, id, 0, y, listW, 1, nil, 1).BackgroundTransparency = 1
		local rows = math.ceil(#sec.items / 4)
		local gridH = rows * (size + gap) - gap
		shadow(c, id .. "Card", 0, y, cardW, gridH, 12, 1)
		local card = rect(c, id .. "Card", 0, y, cardW, gridH, 12, 2); ink(card, 4)
		if sec.background then round(new("ImageLabel", { Name = "Background", BackgroundTransparency = 1, Image = sec.background, ScaleType = Enum.ScaleType.Crop, Size = UDim2.fromScale(1, 1), ZIndex = 2 }, card), 12)
		else grad(card, pal[1], pal[2]); studs(card, Vector2.new(48, 48), 0.72, 12, 2); sticker(card, "Icon", sec.icon, cardW / 2, gridH / 2 + 10, 84, 3, true) end
		text(card, "Title", sec.name, cardW / 2, 22, 20, 5)
		for i, it in ipairs(sec.items) do
			local b = itemTile(c, cardW + 12 + ((i - 1) % 4) * (size + gap), y + math.floor((i - 1) / 4) * (size + gap), size, {
				id = it.id, name = it.name, rarity = it.rarity, art = it.art, desc = it.desc or ("Found in " .. sec.name), stats = it.stats }, sec.name)
			b:SetAttribute("RewardId", type(sec.rewardArt) == "table" and sec.rewardArt.id or sec.rewardArt or M.ART.star)
			b:SetAttribute("RewardText", sec.reward or "")
			setLocked(b, not it.found)
			first = first or it.id
		end
		y += gridH + 10
		local bar = rect(c, id .. "Bar", 0, y, listW - 30, 36, 18, 3); ink(bar, 3)
		grad(rect(bar, "Fill", 0, 0, 36, 36, 18, 3), M.COLOR.lime[1], M.COLOR.lime[2])
		text(bar, "Count", "", (listW - 30) / 2, 18, 20, 5)
		sticker(c, id .. "Reward", sec.rewardArt or M.ART.star, listW - 30, y + 14, 64, 4)
		y += 58
	end
	c.Size = UDim2.fromOffset(listW, y); scroll.CanvasSize = UDim2.fromOffset(0, y + 12)
	for _, sec in ipairs(cfg.sections) do
		worldBar(c, sec.name)
		table.insert(tabs, { sec.name, "Sec" .. sec.name, sec.icon, sec.color or M.COLOR.green })
	end
	sideTabs(s, tabs, cfg)
	local claim = button(s, "ClaimAll", 18, H - 72, 574, 58, 14, M.COLOR.lime, 5, { action = "claim" })
	sticker(claim, "Icon", cfg.claimIcon or cfg.icon or M.ART.star, 36, 24, 64, claim.ZIndex + 1)
	text(claim, "Label", cfg.claim or "CLAIM ALL!", 287, 27, 34, claim.ZIndex + 2)
	itemCard(s, true)
	M.selectItem(gui, first, true)
	return gui
end
-- reveal an item, or hide it again. What a player has found belongs in their saved data: call this with it
function M.setFound(gui, id, found)
	local content = gui.Root.Stage.Window.Scroll.Content
	local holder = content:FindFirstChild("Item" .. id)
	if not holder then return end
	setLocked(holder.Tile, not found)
	worldBar(content, holder.Tile:GetAttribute("Section"))
	if gui:GetAttribute("Selected") == id then M.selectItem(gui, id, true) end
end

------------------------------------------------------------------ settings. Rows are a toggle, a slider or a one press button
local function setToggle(f, on)
	f:SetAttribute("On", on == true)
	f.On.Visible = on == true; f.Off.Visible = on ~= true
end
local function setSlider(f, v)
	local mn, mx = f:GetAttribute("Min"), f:GetAttribute("Max")
	v = math.clamp(v, mn, mx)
	f:SetAttribute("Now", v)
	local track, frac = f.Track, (v - mn) / math.max(mx - mn, 1)
	track.Fill.Size = UDim2.fromOffset(math.max(30, frac * track.Size.X.Offset), 30)
	track.Knob.Position = UDim2.fromOffset(frac * track.Size.X.Offset, 15)
	f.Value.Text = tostring(v)
end
local function settingRow(c, y, w, r)
	local h, pal = 92, r.color or M.COLOR.blue
	lift(shadow(c, "Set" .. r.id, 0, y, w, h, 16, 1))
	local f = rect(c, "Set" .. r.id, 0, y, w, h, 16, 2, pal[3]); ink(f, 4); lift(f); f:SetAttribute("NoHover", true)
	local face = rect(f, "Face", 0, 0, w, h - 6, 15, 2); grad(face, pal[1], pal[2]); studs(face, Vector2.new(48, 48), 0.72, 15)
	sticker(f, "Icon", r.icon or M.ART.star, 50, 42, 68, 4)
	text(f, "Title", r.title, 100, 28, 26, 5, WHITE, "left")
	text(f, "Desc", r.desc or "", 100, 58, 18, 5, WHITE, "left")
	if r.kind == "slider" then
		f:SetAttribute("Slider", true); f:SetAttribute("Min", r.min or 0); f:SetAttribute("Max", r.max or 100)
		local track = new("TextButton", { Name = "Track", Text = "", AutoButtonColor = false, Position = UDim2.fromOffset(w - 420, 28), Size = UDim2.fromOffset(300, 30), BackgroundColor3 = WHITE, ZIndex = 4 }, f)
		round(track, 15); ink(track, 3)
		grad(rect(track, "Fill", 0, 0, 30, 30, 15, 4), M.COLOR.lime[1], M.COLOR.lime[2])
		local knob = rect(track, "Knob", 0, 0, 42, 42, 21, 5); knob.AnchorPoint = Vector2.new(0.5, 0.5); grad(knob, M.COLOR.gold[1], M.COLOR.gold[2]); ink(knob, 4)
		text(f, "Value", "", w - 50, 42, 26, 5, hex("FFE600"))
		setSlider(f, r.value or r.max or 100)
	elseif r.kind == "button" then
		text(button(f, "Press", w - 180, 14, 160, 60, 14, r.buttonColor or M.COLOR.purple, 4, { action = "press", offer = r.id }), "Label", r.label or "GO", 80, 28, 26, 5)
	else
		text(button(f, "On", w - 180, 14, 160, 60, 14, M.COLOR.lime, 4, { action = "toggle", offer = r.id }), "Label", "ON", 80, 28, 28, 5)
		text(button(f, "Off", w - 180, 14, 160, 60, 14, M.COLOR.red, 4, { action = "toggle", offer = r.id }), "Label", "OFF", 80, 28, 28, 5)
		setToggle(f, r.value)
	end
	return y + h + 12
end
function M.settings(parent, cfg)
	local gui, s, c, cw = shell(parent, cfg, "FolkSettings", "settings", "Settings", M.ART.star)
	local y, tabs = 0, {}
	for _, sec in ipairs(cfg.sections) do
		local id = "Sec" .. sec.name
		y = heading(c, id, string.upper(sec.name), y, cw)
		for _, r in ipairs(sec.rows) do y = settingRow(c, y, cw, r) end
		y += 6
		table.insert(tabs, { sec.name, id, sec.icon, sec.color or M.COLOR.green })
	end
	c.Size = UDim2.fromOffset(cw, y); s.Window.Scroll.CanvasSize = UDim2.fromOffset(0, y + 12)
	sideTabs(s, tabs, cfg)
	return gui
end
-- load a saved value into a row
function M.setSetting(gui, id, v)
	local f = gui.Root.Stage.Window.Scroll.Content:FindFirstChild("Set" .. id)
	if not f then return end
	if f:GetAttribute("Slider") then setSlider(f, v) else setToggle(f, v) end
end
-- runs the window, and calls on.change(id, value) and on.press(id). Saving the values is up to the game
function M.settingsLive(gui, on)
	on = on or {}
	local UIS = game:GetService("UserInputService")
	local scroll = gui.Root.Stage.Window.Scroll
	local changed = function(id, v) if on.change then on.change(id, v) end end
	M.live(gui, { press = on.press, toggle = function(id)
		local f = scroll.Content["Set" .. id]
		setToggle(f, not f:GetAttribute("On"))
		changed(id, f:GetAttribute("On"))
	end })
	for _, f in ipairs(scroll.Content:GetChildren()) do
		if f:GetAttribute("Slider") then
			local track, dragging = f.Track, false
			local press = function(i) return i.UserInputType == Enum.UserInputType.MouseButton1 or i.UserInputType == Enum.UserInputType.Touch end
			local function at(x)
				local mn, mx = f:GetAttribute("Min"), f:GetAttribute("Max")
				local v = math.round(mn + math.clamp((x - track.AbsolutePosition.X) / track.AbsoluteSize.X, 0, 1) * (mx - mn))
				if v ~= f:GetAttribute("Now") then setSlider(f, v); changed(f.Name:sub(4), v) end
			end
			track.InputBegan:Connect(function(i)
				if press(i) then dragging = true; scroll.ScrollingEnabled = false; at(i.Position.X) end
			end)
			UIS.InputChanged:Connect(function(i)
				if dragging and (i.UserInputType == Enum.UserInputType.MouseMovement or i.UserInputType == Enum.UserInputType.Touch) then at(i.Position.X) end
			end)
			UIS.InputEnded:Connect(function(i)
				if dragging and press(i) then dragging = false; scroll.ScrollingEnabled = true end
			end)
		end
	end
end

------------------------------------------------------------------ rebirth: coordinates are on a 907 x 619 canvas, and the pivot is the window's centre on it
function M.rebirth(parent, d)
	local P = Vector2.new(412 / 907, 304.5 / 619)
	local gui, s = screen(parent, d.name or "FolkRebirth", 907, 619, P, "rebirth")
	shadow(s, "Window", 18, 42, 788, 537, 16, 1)
	local win = rect(s, "Window", 20, 38, 784, 533, 14, 1); ink(win, 4)
	studs(win, Vector2.new(50, 46), 0.8, 12, 1)
	sticker(s, "Icon", d.icon or M.ART.star, 37, 36, 72, 6)
	text(s, "Title", d.title or "Rebirth", 78, 36, 50, 6, WHITE, "left")
	closeButton(s, 760, 17)
	text(s, "From", d.from, 212, 131, 36); text(s, "To", d.to, 611.5, 131, 36)
	for _, p in ipairs({ { "PlateFrom", 78, d.gainFrom }, { "PlateTo", 477, d.gainTo } }) do
		local f = rect(s, p[1], p[2], 170, 268, 87, 12, 2); ink(f, 5); grad(f, M.COLOR.lime[1], M.COLOR.lime[2]); f.ClipsDescendants = true
		if d.gainIcon then art(f, "Watermark", d.gainIcon, 134, 43, 160, 2, 0.4).ImageColor3 = hex("4FAE3C") end
		text(f, "Value", p[3], 134, 43, 51.5, 3)
	end
	art(s, "Arrow", M.ART.arrow, 412, 214, 88, 3)
	text(s, "Warn", d.warn, 412, 308, 40, 5, WARN)
	local bar = rect(s, "Bar", 100, 355, 625, 63, 8, 2, hex("B5B5B5")); ink(bar, 4)
	bar:SetAttribute("BarWidth", 625)
	local edge = rect(bar, "FillEdge", 0, 0, 9, 63, 5, 2, BLACK)
	local fill = rect(bar, "Fill", 0, 0, 5, 63, 4, 3); grad(fill, hex("00C8FF"), hex("0088FF"))
	text(s, "BarText", d.barText, 412, 386, 41, 5)
	sticker(s, "BarIcon", d.barIcon or M.ART.star, 706, 385, 92, 6)
	local r = button(s, "Rebirth", 177, 449, 238, 81, 16, M.COLOR.lime, 3, { action = "rebirth" })
	text(r, "Label", "Rebirth", 119, 38.5, 53, 5)
	if d.skip then
		local k = button(s, "Skip", 437, 453, 215, 73, 16, M.COLOR.purple, 3, { action = "skip" })
		text(k, "Label", d.skip, 107, 37, 35, 5)
		if d.skipSub then text(k, "Sub", d.skipSub, 107, 71, 23, 6) end
		local g = button(s, "Gift", 674, 453, 71, 73, 16, M.COLOR.purple, 3, { action = "gift" })
		art(g, "Icon", d.giftIcon or M.ART.gift, 35, 34, 62, 5)
	end
	M.setBar(gui, d.barFrac or 0)
	return gui
end

------------------------------------------------------------------ left rail. A square holds its icon, with its word underneath and inside the square
function M.hud(parent, cfg)
	local list, TILE, STEP = cfg.buttons, 112, 124
	local gui = new("ScreenGui", { Name = cfg.name or "FolkHud", ResetOnSpawn = false, DisplayOrder = 10, ZIndexBehavior = Enum.ZIndexBehavior.Sibling }, parent)
	gui:SetAttribute("FolkStud", "hud"); gui:SetAttribute("FitHeight", 1080)
	local root = new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 22, 0.5, 0), Size = UDim2.fromOffset(TILE, #list * STEP) }, gui)
	new("UIScale", { Name = "Fit" }, root)
	local s = new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	new("UIScale", { Name = "Pop" }, s)
	for i, d in ipairs(list) do
		shadow(s, "Tile" .. d.label, 0, (i - 1) * STEP, TILE, 110, 16, 2)
		local b = button(s, "Tile" .. d.label, 0, (i - 1) * STEP, TILE, 110, 16, d.color or M.COLOR.hudBlue, 3, { action = "open", offer = d.opens, lip = 6, studs = 0.72 })
		if d.icon then
			art(b, "Icon", d.icon, TILE / 2, 40, 86, b.ZIndex + 1)
		elseif d.glyph then
			vectorGlyph(b, "Icon", d.glyph, TILE / 2, 40, 66, d.color or M.COLOR.hudBlue, b.ZIndex + 1)
		end
		text(b, "Label", d.label, TILE / 2, 85, 21, b.ZIndex + 2)   -- one size and height on every square, so the rail reads as a set
		if d.tag then
			local t = rect(b, "Tag", TILE - 46, -12, 58, 26, 8, b.ZIndex + 3, hex("FF1F2A")); ink(t, 3); t:SetAttribute("Wiggle", 0)
			text(t, "Text", d.tag, 29, 12, 15, b.ZIndex + 4)
		end
	end
	return gui
end

function M.setBar(gui, frac, secs)
	local bar = gui.Root.Stage:FindFirstChild("Bar")
	if not bar then return end
	local w = math.max(5, math.floor(math.clamp(frac, 0, 1) * bar:GetAttribute("BarWidth") + 0.5))
	local a, b = UDim2.new(0, w, 1, 0), UDim2.new(0, w + 4, 1, 0)
	if secs and not M.PREFERENCES.reducedMotion and not GuiService.ReducedMotionEnabled then
		TS:Create(bar.Fill, TweenInfo.new(secs, Enum.EasingStyle.Quad), { Size = a }):Play()
		TS:Create(bar.FillEdge, TweenInfo.new(secs, Enum.EasingStyle.Quad), { Size = b }):Play()
	else
		bar.Fill.Size = a
		bar.FillEdge.Size = b
	end
end

------------------------------------------------------------------ runtime
local BACK = TweenInfo.new(0.2, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
local QUICK = TweenInfo.new(0.07, Enum.EasingStyle.Quad)
function M.pop(gui)
	local p = gui.Root.Stage.Pop
	if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
		p.Scale = 1
		return
	end
	p.Scale = 0.8
	TS:Create(p, TweenInfo.new(0.32, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	-- the cards then pop in one after another
	local n = 0
	for _, o in ipairs(gui:GetDescendants()) do
		local l = o:GetAttribute("Reveal") and o:FindFirstChild("Lift")
		if l then
			n += 1; l.Scale = 0.6
			TS:Create(l, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out, 0, false, 0.05 + n * 0.012), { Scale = 1 }):Play()
		end
	end
end
local function blurEffect()
	local b = Lighting:FindFirstChild("FolkStudBlur")
	if not b then b = Instance.new("BlurEffect"); b.Name = "FolkStudBlur"; b.Size = 0; b.Parent = Lighting end
	return b
end
-- Ninguna etiqueta se sale de su contenedor: si el texto es más ancho que su caja, baja el tamaño
-- (la sombra de los títulos grandes baja igual). Se mide cuando la ventana ya tiene tamaño real.
-- Marca una etiqueta con el atributo NoFit para dejarla tal cual.
function M.fitLabels(gui)
	task.spawn(function()
		RunService.Heartbeat:Wait()
		RunService.Heartbeat:Wait()
		for _, label in ipairs(gui:GetDescendants()) do
			if not (label:IsA("TextLabel") and label.AutomaticSize == Enum.AutomaticSize.X) or label:GetAttribute("NoFit") then
				continue
			end
			local box = label.Parent
			if box == nil or not box:IsA("GuiObject") or box.AbsoluteSize.X <= 0 or label.TextBounds.X <= 0 then
				continue
			end
			local inset = if label.AnchorPoint.X == 0 then label.AbsolutePosition.X - box.AbsolutePosition.X else 0
			local room = box.AbsoluteSize.X - 2 * inset - 10
			if label.TextBounds.X <= room then
				continue
			end
			local size = math.max(10, math.floor(label.TextSize * room / label.TextBounds.X))
			label.TextSize = size
			label.Size = UDim2.fromOffset(0, size * 1.3)
			local drop = box:FindFirstChild(label.Name .. "Drop")
			if drop ~= nil and drop:IsA("TextLabel") then
				drop.TextSize = size
				drop.Size = label.Size
			end
		end
	end)
end

function M.show(gui, on)
	local turn = (gui:GetAttribute("ShowTurn") or 0) + 1
	gui:SetAttribute("ShowTurn", turn)
	local blur = blurEffect()
	local blurTarget = if on and M.PREFERENCES.blurEnabled then 18 else 0
	if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
		blur.Size = blurTarget
	else
		TS:Create(blur, TweenInfo.new(0.25), { Size = blurTarget }):Play()
	end
	if on then
		gui.Enabled = true
		M.pop(gui)
		M.fitLabels(gui)
	elseif M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
		gui.Root.Stage.Pop.Scale = 1
		gui.Enabled = false
	else
		local tw = TS:Create(gui.Root.Stage.Pop, TweenInfo.new(0.13, Enum.EasingStyle.Back, Enum.EasingDirection.In), { Scale = 0.8 })
		-- reopening during the close wins
		tw.Completed:Once(function() if gui:GetAttribute("ShowTurn") == turn then gui.Enabled = false end end)
		tw:Play()
	end
end
function M.setReducedMotion(enabled)
	M.PREFERENCES.reducedMotion = enabled == true
	if M.PREFERENCES.reducedMotion then
		local blur = Lighting:FindFirstChild("FolkStudBlur")
		if blur and blur:IsA("BlurEffect") then
			-- Preserve the selected blur preference, but snap to its value without a tween.
			blur.Size = if M.PREFERENCES.blurEnabled then 18 else 0
		end
	end
end
function M.setBlurEnabled(enabled)
	M.PREFERENCES.blurEnabled = enabled == true
	local blur = blurEffect()
	local target = if M.PREFERENCES.blurEnabled then 18 else 0
	if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
		blur.Size = target
	else
		TS:Create(blur, TweenInfo.new(0.2), { Size = target }):Play()
	end
end
function M.hudLive(hud, screens)
	M.live(hud, { open = function(name)
		local target = screens[name]
		local opening = target and not target.Enabled
		for k, g in pairs(screens) do if k ~= name and g.Enabled then M.show(g, false) end end
		if target then M.show(target, opening) end
	end })
end
function M.live(gui, on)
	on = on or {}
	local root, s = gui.Root, gui.Root.Stage
	local scroll = s:FindFirstChild("Scroll", true)
	local tabs, jumping = {}, false
	local function select(sec)
		for _, t in ipairs(tabs) do
			local o = t:FindFirstChildOfClass("UIStroke"); local yes = t:GetAttribute("Jump") == sec
			o.Color = yes and WHITE or BLACK; o.Thickness = yes and 5 or 4
		end
	end
	for _, b in ipairs(gui:GetDescendants()) do
		if b:IsA("TextButton") and b:GetAttribute("Pressable") then
			local pop = b:FindFirstChild("Pop")
			local function to(v, info) TS:Create(pop, info or BACK, { Scale = v }):Play() end
			local icon = b:FindFirstChild("Icon")
			local base = icon and icon.Rotation or 0
			local function tilt(v) if icon then TS:Create(icon, BACK, { Rotation = base + v }):Play() end end
			b.MouseEnter:Connect(function()
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then return end
				to(1.06); tilt(8)
			end)
			b.MouseLeave:Connect(function()
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
					pop.Scale = 1
					if icon then icon.Rotation = base end
				else
					to(1); tilt(0)
				end
			end)
			b.MouseButton1Down:Connect(function()
				if not M.PREFERENCES.reducedMotion and not GuiService.ReducedMotionEnabled then to(0.94, QUICK) end
			end)
			b.MouseButton1Up:Connect(function()
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
					pop.Scale = 1
					if icon then icon.Rotation = base end
				else
					to(1.06)
				end
			end)
			local action, sec = b:GetAttribute("Action"), b:GetAttribute("Jump")
			if action then
				b.Activated:Connect(function()
					if action == "close" and not on.close then M.show(gui, false)
					elseif on[action] then on[action](b:GetAttribute("Offer")) end
				end)
			elseif sec then
				table.insert(tabs, b)
				b.Activated:Connect(function()
					local k = scroll.AbsoluteSize.Y / math.max(scroll.Size.Y.Offset, 1)
					local goal = scroll.CanvasPosition.Y + (scroll.Content[sec].AbsolutePosition.Y - scroll.AbsolutePosition.Y) / k - 8
					jumping = true; select(sec)
					local target = Vector2.new(0, math.max(goal, 0))
					if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
						scroll.CanvasPosition = target
						jumping = false
					else
						local tw = TS:Create(scroll, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CanvasPosition = target })
						tw.Completed:Once(function() jumping = false end); tw:Play()
					end
				end)
			end
		end
	end
	if scroll and #tabs > 0 then
		table.sort(tabs, function(a, b) return a.AbsolutePosition.Y < b.AbsolutePosition.Y end)
		-- scrolling by hand moves the selected tab: the last heading past the top, or the last tab at the very end, since that heading may never reach the top
		scroll:GetPropertyChangedSignal("CanvasPosition"):Connect(function()
			if jumping then return end
			local best, bestY
			for _, t in ipairs(tabs) do
				local sec = t:GetAttribute("Jump")
				local yy = scroll.Content[sec].AbsolutePosition.Y - scroll.AbsolutePosition.Y
				if yy <= 60 and (not bestY or yy > bestY) then best, bestY = sec, yy end
			end
			if scroll.CanvasPosition.Y >= scroll.AbsoluteCanvasSize.Y - scroll.AbsoluteWindowSize.Y - 4 then best = tabs[#tabs]:GetAttribute("Jump") end
			if best then select(best) end
		end)
		select(tabs[1]:GetAttribute("Jump"))
	end
	-- the camera's size is near zero for a moment at Play start, so this reruns on every change and only ever touches Fit
	local cameraConnection
	local function fit()
		local camera = workspace.CurrentCamera
		if camera == nil then return end
		local v = camera.ViewportSize
		local ref = gui:GetAttribute("FitHeight")
		root.Fit.Scale = ref and math.clamp(v.Y / ref, 0.6, 1) or math.min(1, v.Y / gui:GetAttribute("NeedH"), math.max(0.4, (v.X - 16) / gui:GetAttribute("NeedW")))
	end
	local function bindCamera()
		if cameraConnection then
			cameraConnection:Disconnect()
			cameraConnection = nil
		end
		local camera = workspace.CurrentCamera
		if camera ~= nil then
			fit()
			cameraConnection = camera:GetPropertyChangedSignal("ViewportSize"):Connect(fit)
		end
	end
	bindCamera()
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(bindCamera)
	-- idle life: everything is found by attribute, and it only runs while this screen is open
	local spin, float, wiggle, beat, glint, turn, slide = {}, {}, {}, {}, {}, {}, {}
	for _, o in ipairs(gui:GetDescendants()) do
		if o:GetAttribute("Spin") then table.insert(spin, o) end
		if o:GetAttribute("Float") then table.insert(float, o) end
		if o:GetAttribute("Wiggle") then table.insert(wiggle, o) end
		if o:GetAttribute("Beat") then table.insert(beat, o) end
		if o:GetAttribute("Glint") ~= nil then table.insert(glint, o) end
		if o:GetAttribute("Turn") then table.insert(turn, o) end
		if o:GetAttribute("Slide") then table.insert(slide, o) end
		if o:IsA("TextLabel") and o.Name:sub(-4) == "Drop" then
			local src = o.Parent:FindFirstChild(o.Name:sub(1, -5))
			if src then src:GetPropertyChangedSignal("Text"):Connect(function() o.Text = src.Text end) end
		end
		if o:GetAttribute("Reveal") and o.Name:sub(-6) ~= "Shadow" and not o:GetAttribute("Beat") and not o:GetAttribute("NoHover") then
			local l = o:FindFirstChild("Lift")
			o.MouseEnter:Connect(function()
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then return end
				TS:Create(l, BACK, { Scale = 1.03 }):Play()
			end)
			o.MouseLeave:Connect(function()
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
					l.Scale = 1
				else
					TS:Create(l, BACK, { Scale = 1 }):Play()
				end
			end)
		end
	end
	if not GuiService.ReducedMotionEnabled then
		local GOLD = hex("FFE600")
		RunService.RenderStepped:Connect(function()
			if not gui.Enabled or M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then return end
			local t = os.clock()
			for _, o in ipairs(spin) do o.Rotation = (t * 22) % 360 end
			for i, o in ipairs(float) do o.Position = UDim2.fromOffset(o.Position.X.Offset, o:GetAttribute("Float") + math.sin(t * 2 + i) * 4) end
			for i, o in ipairs(wiggle) do o.Rotation = o:GetAttribute("Wiggle") + math.sin(t * 3 + i) * 4 end
			for _, o in ipairs(beat) do o.Lift.Scale = 1 + (math.sin(t * 4) + 1) * 0.02 end
			for _, o in ipairs(glint) do o:FindFirstChildOfClass("UIStroke").Color = o:GetAttribute("Glint") and GOLD:Lerp(WHITE, (math.sin(t * 5) + 1) / 2) or BLACK end
			for _, o in ipairs(turn) do o.Rotation = (t * 60) % 360 end
			for _, o in ipairs(slide) do o.Offset = Vector2.new(math.sin(t * 0.8) * 0.1, 0) end
		end)
	end
	if gui.Enabled and gui:GetAttribute("FolkStud") ~= "hud" then M.show(gui, true) end
end

-- Piezas de estilo para construir HUD propio con la misma estética (uso del proyecto).
M.helpers = { new = new, round = round, ink = ink, grad = grad, rect = rect, text = text, shadow = shadow, sticker = sticker, button = button, studs = studs, art = art, glyph = vectorGlyph }

return M

end
__defs["Ui.Label"] = function()
--!strict
--[[
	Caja de texto que nunca se sale de su sitio: ajusta líneas y reduce el tamaño hasta caber.
	Úsala para cualquier texto que pueda ser largo (descripciones, nombres, premios). Los textos cortos
	de títulos siguen con H.text del kit.
]]

local Label = {}

local BLACK = Color3.new(0, 0, 0)

-- `size` es el tamaño máximo; si el texto no cabe, baja hasta 10 para que quepa en la caja.
function Label.box(parent: Instance, name: string, text: string, x: number, y: number, w: number, h: number, size: number, z: number?, color: Color3?, align: Enum.TextXAlignment?): TextLabel
	local label = Instance.new("TextLabel")
	label.Name = name
	label.BackgroundTransparency = 1
	label.BorderSizePixel = 0
	label.Position = UDim2.fromOffset(x, y)
	label.Size = UDim2.fromOffset(w, h)
	label.FontFace = Font.new("rbxasset://fonts/families/GothamSSm.json", Enum.FontWeight.Heavy)
	label.Text = text
	label.TextScaled = true
	label.TextWrapped = true
	label.TextColor3 = color or Color3.new(1, 1, 1)
	label.TextXAlignment = align or Enum.TextXAlignment.Center
	label.TextYAlignment = Enum.TextYAlignment.Center
	label.ZIndex = z or 5
	label.Parent = parent

	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = size
	limit.MinTextSize = 10
	limit.Parent = label

	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 3
	stroke.Color = BLACK
	stroke.Parent = label
	return label
end

return Label

end
__defs["Ui.InventoryWindow"] = function()
--!strict
--[[
	Inventario: todo lo que se guarda en la mochila (pociones, llaves, frutas, accesorios, materiales).
	Oro y gemas NO están aquí: son monedas de la cartera y se ven en la barra superior.
	Cada categoría tiene su color y su emblema dibujado con formas (sin depender de iconos).
	Las tarjetas se redibujan al cambiar de pestaña o de selección; sus clics se conectan a mano
	porque M.live solo conecta los botones que ya existían cuando se llamó.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local M = __req("FolkStudUI")
local H = M.helpers
local Label = __req("Ui.Label")

local InventoryWindow = {}

type Item = { id: string, name: string, rarity: string, category: string, count: number, desc: string?, stats: { { string } }?, use: string? }
type Options = {
	items: { Item },
	onUse: (itemId: string) -> (),
	notice: (title: string, body: string) -> (),
}

local W, HEIGHT = 900, 660
local WOOD = Color3.fromRGB(150, 90, 50)
local BLACK = Color3.new(0, 0, 0)
local WHITE = Color3.new(1, 1, 1)

local CATEGORIES = {
	{ id = "pocion", name = "POCIONES", pal = M.COLOR.purple },
	{ id = "llave", name = "LLAVES", pal = M.COLOR.gold },
	{ id = "fruta", name = "FRUTAS", pal = M.COLOR.lime },
	{ id = "accesorio", name = "ACCESORIOS", pal = M.COLOR.pink },
	{ id = "material", name = "MATERIALES", pal = M.COLOR.blue },
}
local PAL_OF: { [string]: { Color3 } } = {}
for _, c in CATEGORIES do
	PAL_OF[c.id] = c.pal
end

local RARITY_NAME: { [string]: string } = { Common = "COMÚN", Rare = "RARO", Epic = "ÉPICO", Legendary = "LEGENDARIO" }
local RARITY_COLOR: { [string]: Color3 } = {
	Common = Color3.fromRGB(255, 255, 255),
	Rare = Color3.fromRGB(47, 208, 255),
	Epic = Color3.fromRGB(230, 90, 255),
	Legendary = Color3.fromRGB(255, 230, 0),
}

-- Forma sencilla centrada en (cx, cy) dentro de su padre. Se usa para dibujar emblemas.
local function shape(parent: Instance, cx: number, cy: number, w: number, h: number, col: Color3, radius: number, rot: number?): Frame
	local f = H.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromOffset(cx, cy),
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = col,
		Rotation = rot or 0,
		ZIndex = parent.ZIndex + 1,
	}, parent) :: Frame
	H.new("UICorner", { CornerRadius = UDim.new(0, radius) }, f)
	return f
end

-- Emblema por categoría: cada una tiene una silueta propia.
local function emblem(parent: Instance, category: string, size: number)
	local root = H.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size), ZIndex = 6 }, parent)
	local pal = PAL_OF[category] or M.COLOR.blue
	local s = size
	if category == "pocion" then
		local body = shape(root, s / 2, s * 0.62, s * 0.6, s * 0.6, pal[1], s * 0.3)
		H.ink(body, 4)
		local neck = shape(root, s / 2, s * 0.28, s * 0.24, s * 0.3, pal[2], 4)
		H.ink(neck, 3)
		local cork = shape(root, s / 2, s * 0.1, s * 0.3, s * 0.12, WOOD, 4)
		H.ink(cork, 3)
		shape(body, s * 0.36, s * 0.42, s * 0.12, s * 0.22, WHITE, 6)
	elseif category == "llave" then
		local ring = shape(root, s * 0.3, s * 0.5, s * 0.42, s * 0.42, pal[1], s * 0.21)
		H.ink(ring, 4)
		shape(ring, s * 0.5, s * 0.5, s * 0.16, s * 0.16, BLACK, s * 0.08)
		local shaft = shape(root, s * 0.64, s * 0.5, s * 0.5, s * 0.12, pal[1], 4)
		H.ink(shaft, 3)
		local tooth1 = shape(root, s * 0.8, s * 0.6, s * 0.1, s * 0.2, pal[1], 3)
		H.ink(tooth1, 3)
		local tooth2 = shape(root, s * 0.92, s * 0.6, s * 0.1, s * 0.14, pal[1], 3)
		H.ink(tooth2, 3)
	elseif category == "fruta" then
		local body = shape(root, s / 2, s * 0.58, s * 0.72, s * 0.72, pal[1], s * 0.36)
		H.ink(body, 4)
		local stem = shape(root, s / 2, s * 0.14, s * 0.07, s * 0.2, Color3.fromRGB(120, 70, 30), 3)
		H.ink(stem, 2)
		local leaf = shape(root, s * 0.64, s * 0.15, s * 0.32, s * 0.16, pal[2], s * 0.08, -20)
		H.ink(leaf, 3)
		shape(body, s * 0.36, s * 0.4, s * 0.14, s * 0.2, WHITE, 6)
	elseif category == "accesorio" then
		local ring = shape(root, s / 2, s * 0.58, s * 0.66, s * 0.66, pal[1], s * 0.33)
		ring.BackgroundTransparency = 1
		H.ink(ring, 9, pal[1])
		local gem = shape(root, s / 2, s * 0.12, s * 0.3, s * 0.3, pal[2], 4, 45)
		H.ink(gem, 3)
	else -- material
		local diamond = shape(root, s / 2, s / 2, s * 0.58, s * 0.58, pal[1], 6, 45)
		H.ink(diamond, 4)
		shape(diamond, s * 0.42, s * 0.42, s * 0.16, s * 0.16, WHITE, 6, 45)
	end
	return root
end

function InventoryWindow.build(pg: PlayerGui, options: Options): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkMochila"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "inventory")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 14, 1)
	local win = H.rect(stage, "Window", 0, 0, W, HEIGHT, 14, 1)
	H.ink(win, 4)
	H.studs(win, Vector2.new(50, 46), 0.8, 12, 1)
	H.text(stage, "Title", "INVENTARIO", W / 2, 44, 50, 8)
	Label.box(stage, "Sub", "Oro y gemas van aparte, arriba a la derecha", 160, 80, 580, 34, 22, 5)
	local close = H.button(stage, "Close", W - 42, -26, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)

	-- Pestañas por categoría: cada una con su color.
	local selectedCategory = "pocion"
	local selectedId: string? = nil
	local tabs: { [string]: GuiObject } = {}
	local tabW, tabGap = 164, 8
	local startX = (W - (#CATEGORIES * tabW + (#CATEGORIES - 1) * tabGap)) / 2
	for index, category in CATEGORIES do
		local x = startX + (index - 1) * (tabW + tabGap)
		local b = H.button(stage, "Tab_" .. category.id, x, 124, tabW, 52, 14, category.pal, 6, { action = "tab", offer = category.id, lip = 5 })
		tabs[category.id] = b
		H.text(b, "Label", category.name, tabW / 2, 23, 24, b.ZIndex + 1)
	end

	-- Panel de la cuadrícula (izquierda) y panel de detalle (derecha).
	local panel = H.rect(stage, "Panel", 24, 196, 530, 440, 18, 2, Color3.fromRGB(40, 20, 70))
	H.ink(panel, 4)
	local grid = H.new("ScrollingFrame", {
		Name = "Grid",
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(14, 14),
		Size = UDim2.fromOffset(502, 412),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollBarThickness = 8,
		ZIndex = 3,
	}, panel) :: ScrollingFrame
	H.new("UIGridLayout", { CellSize = UDim2.fromOffset(140, 150), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder }, grid)
	H.new("UIPadding", { PaddingLeft = UDim.new(0, 6), PaddingTop = UDim.new(0, 6) }, grid)

	local detail = H.rect(stage, "Detalle", 574, 196, 302, 440, 18, 2, Color3.fromRGB(40, 20, 70))
	H.ink(detail, 4)

	local function itemsOf(category: string): { Item }
		local list: { Item } = {}
		for _, item in options.items do
			if item.category == category then
				table.insert(list, item)
			end
		end
		return list
	end

	local function findItem(id: string?): Item?
		for _, item in options.items do
			if item.id == id then
				return item
			end
		end
		return nil
	end

	local renderDetail: () -> ()
	local renderGrid: () -> ()

	local function select(id: string)
		selectedId = id
		renderGrid()
		renderDetail()
	end

	-- Tarjeta de un objeto: emblema, nombre, rareza y cantidad. El borde blanco marca la selección.
	local function card(item: Item, order: number)
		local pal = PAL_OF[item.category] or M.COLOR.blue
		local isSelected = item.id == selectedId
		local face = H.new("TextButton", {
			Name = "Item_" .. item.id,
			Text = "",
			AutoButtonColor = false,
			BackgroundColor3 = pal[1],
			Size = UDim2.fromOffset(140, 150),
			LayoutOrder = order,
			ZIndex = 4,
		}, grid)
		H.new("UICorner", { CornerRadius = UDim.new(0, 14) }, face)
		H.grad(face, pal[1], pal[2])
		H.ink(face, if isSelected then 6 else 3, if isSelected then WHITE else BLACK)
		emblem(face, item.category, 80).Position = UDim2.fromOffset(30, 14)
		Label.box(face, "Nombre", item.name, 8, 96, 124, 32, 20, 7)
		H.text(face, "Rareza", RARITY_NAME[item.rarity] or item.rarity, 70, 132, 18, 7, RARITY_COLOR[item.rarity] or WHITE)
		local badge = H.rect(face, "Badge", 94, 6, 40, 24, 12, 8, BLACK)
		H.text(badge, "Cantidad", `x{item.count}`, 20, 12, 18, 9)
		face.MouseButton1Click:Connect(function()
			select(item.id)
		end)
		return face
	end

	renderGrid = function()
		for _, child in grid:GetChildren() do
			if child:IsA("TextButton") then
				child:Destroy()
			end
		end
		local list = itemsOf(selectedCategory)
		table.sort(list, function(a, b)
			return a.name < b.name
		end)
		for index, item in list do
			card(item, index)
		end
		local oldEmpty = panel:FindFirstChild("Vacio")
		if oldEmpty then
			oldEmpty:Destroy()
		end
		if #list == 0 then
			Label.box(panel, "Vacio", "No tienes objetos de esta categoría todavía", 24, 180, 482, 70, 26, 6)
		end
	end

	-- Panel de detalle: emblema grande, datos y botón de uso.
	renderDetail = function()
		for _, child in detail:GetChildren() do
			if child.Name ~= "UICorner" and child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		local item = findItem(selectedId)
		local pal = PAL_OF[selectedCategory] or M.COLOR.blue
		if item == nil then
			Label.box(detail, "Ayuda", "Elige un objeto para verlo aquí", 20, 200, 260, 60, 24, 6)
			return
		end
		emblem(detail, item.category, 130).Position = UDim2.fromOffset(85, 30)
		Label.box(detail, "Nombre", item.name, 16, 174, 270, 44, 26, 6, WHITE)
		H.text(detail, "Rareza", RARITY_NAME[item.rarity] or item.rarity, 150, 234, 20, 6, RARITY_COLOR[item.rarity] or WHITE)
		Label.box(detail, "Descripcion", item.desc or "", 20, 262, 262, 90, 18, 6, WHITE, Enum.TextXAlignment.Left)
		H.text(detail, "Cantidad", `Tienes: {item.count}`, 150, 366, 20, 6)
		local use = H.button(detail, "Usar", 40, 384, 220, 46, 14, pal, 6, { action = "use", offer = item.id, lip = 4 })
		H.text(use, "Label", if selectedCategory == "pocion" then "USAR" else "SIN USO TODAVÍA", 110, 23, 20, use.ZIndex + 1)
	end

	M.live(gui, {
		tab = function(offer: any)
			selectedCategory = tostring(offer)
			for id, b in tabs do
				local stroke = b:FindFirstChildOfClass("UIStroke")
				local active = id == selectedCategory
				if stroke then
					stroke.Color = if active then WHITE else BLACK
					stroke.Thickness = if active then 5 else 4
				end
			end
			-- Al cambiar de pestaña se selecciona el primer objeto de la categoría, si lo hay.
			local list = itemsOf(selectedCategory)
			selectedId = if #list > 0 then list[1].id else nil
			renderGrid()
			renderDetail()
		end,
		use = function(offer: any)
			local id = if type(offer) == "string" then offer else selectedId
			if id == nil then
				return
			end
			if selectedCategory == "pocion" then
				options.onUse(id)
			else
				options.notice("Inventario", "Este objeto todavía no tiene uso. Llegará con sus sistemas.")
			end
		end,
	})

	-- Estado inicial: primera pestaña y primer objeto.
	local firstList = itemsOf(selectedCategory)
	selectedId = if #firstList > 0 then firstList[1].id else nil
	renderGrid()
	renderDetail()
	return gui
end

return InventoryWindow

end
__defs["Ui.RewardsWindow"] = function()
--!strict
--[[
	Ventana de premios con dos pestañas:
	- DIARIO: racha de 7 días; cada día entras y reclamas el premio de hoy.
	- TIEMPO: hitos de minutos seguidos en la sesión; más tiempo, mejor premio.
	El estado sale del servidor (RewardsState). El cliente solo lo dibuja: el servidor decide qué se entrega.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local M = __req("FolkStudUI")
local H = M.helpers
local DailyReward = __req("Shared.Util.DailyReward")
local PlaytimeRewards = __req("Shared.Util.PlaytimeRewards")
local Items = __req("Shared.Definitions.Items")
local Label = __req("Ui.Label")
local Perks = __req("Shared.Util.Perks")
local Shop = __req("Shared.Definitions.Shop")

local localPlayer = game:GetService("Players").LocalPlayer

-- Multiplicador del regalo diario según los pases del jugador (Regalo Doble). El servidor aplica el mismo.
local function dailyMultiplier(): number
	local perks = Perks.fromPasses(Shop.GAMEPASSES :: any, function(id: string)
		return localPlayer:GetAttribute("Pase_" .. id) == true
	end)
	return perks.dailyMult
end

local RewardsWindow = {}

type Options = {
	remotes: Folder,
	notice: (title: string, body: string) -> (),
}

type State = { streak: number, nextStreak: number, claimedToday: boolean, cycleDay: number, elapsed: number, claimed: { number } }

local W, HEIGHT = 1000, 660
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local DAY_PALS = { M.COLOR.lime, M.COLOR.blue, M.COLOR.purple, M.COLOR.amber, M.COLOR.pink, M.COLOR.orange, M.COLOR.red }
local TIME_PAL = M.COLOR.hudBlue

local ERRORS: { [string]: string } = {
	ya_reclamado_hoy = "Ya reclamaste el regalo de hoy. Vuelve mañana.",
	aun_no_disponible = "Todavía no has llegado a ese tiempo.",
	ya_reclamado = "Ese premio ya lo reclamaste en esta sesión.",
	inventario_lleno = "No cabe en el inventario ahora mismo.",
	demasiadas_peticiones = "Espera un momento antes de volver a pulsar.",
	perfil_no_cargado = "Tu perfil todavía se está cargando.",
}

-- Texto de un premio en una línea: "300 ORO · 2 GEMAS · Llave Dorada x1".
local function describe(reward: { gold: number?, gems: number?, itemId: string?, quantity: number? }): string
	local parts = {}
	if reward.gold ~= nil then
		table.insert(parts, `{reward.gold} ORO`)
	end
	if reward.gems ~= nil then
		table.insert(parts, `{reward.gems} GEMAS`)
	end
	if reward.itemId ~= nil then
		local item = Items[reward.itemId]
		local name = if item then item.displayName else reward.itemId
		table.insert(parts, `{name} x{reward.quantity or 1}`)
	end
	return table.concat(parts, " · ")
end

local function invoke(remotes: Folder, name: string, arg: any?): any?
	local remote = remotes:FindFirstChild(name)
	if remote == nil or not remote:IsA("RemoteFunction") then
		return nil
	end
	local ok, result = pcall(function()
		return remote:InvokeServer(arg)
	end)
	if ok then
		return result
	end
	return nil
end

function RewardsWindow.build(pg: PlayerGui, options: Options): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkPremios"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "rewards")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 14, 1)
	local win = H.rect(stage, "Window", 0, 0, W, HEIGHT, 14, 1)
	H.ink(win, 4)
	H.studs(win, Vector2.new(50, 46), 0.8, 12, 1)
	H.text(stage, "Title", "PREMIOS", W / 2, 44, 50, 8, M.COLOR.amber[1])
	H.text(stage, "Sub", "Entra cada día y juega más tiempo seguido", W / 2, 96, 22, 5)
	local close = H.button(stage, "Close", W - 42, -26, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)

	-- Pestañas: DIARIO y TIEMPO.
	local tabs: { [string]: GuiObject } = {}
	local panes: { [string]: Frame } = {}
	local current = "diario"
	for index, info in { { id = "diario", name = "DIARIO", pal = M.COLOR.amber }, { id = "tiempo", name = "TIEMPO", pal = TIME_PAL } } do
		local x = 230 + (index - 1) * 270
		local b = H.button(stage, "Tab_" .. info.id, x, 124, 240, 52, 14, info.pal, 6, { action = "tab", offer = info.id, lip = 5 })
		H.text(b, "Label", info.name, 120, 23, 26, b.ZIndex + 1)
		tabs[info.id] = b
		local pane = H.new("Frame", { Name = "Pane_" .. info.id, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Visible = index == 1 }, stage) :: Frame
		panes[info.id] = pane
	end

	local daily = panes.diario
	local timePane = panes.tiempo
	local message = H.text(stage, "Mensaje", "", W / 2, HEIGHT - 26, 22, 7, WHITE)
	local timeInfo = H.text(timePane, "Sesion", "", W / 2, 200, 30, 6, WHITE)

	local state: State? = nil
	local fetchedAt = os.clock()
	local refresh: () -> ()

	local function flash(text: string)
		message.Text = text
	end

	local function claimDaily()
		local result = invoke(options.remotes, "ClaimDaily")
		if type(result) == "table" and result.ok then
			flash(`Racha: {result.streak} días. Premio recibido.`)
		elseif type(result) == "table" then
			flash(ERRORS[result.error] or "No se pudo reclamar.")
		end
		refresh()
	end

	local function claimTime(index: number)
		local result = invoke(options.remotes, "ClaimPlaytime", index)
		if type(result) == "table" and result.ok then
			flash("Premio de tiempo recibido.")
		elseif type(result) == "table" then
			flash(ERRORS[result.error] or "No se pudo reclamar.")
		end
		refresh()
	end

	-- Icono de cada premio: moneda para oro, gema para gemas, poción para pociones y corona para llaves.
	local ICON_KIND: { [string]: string } = { gold = "coin", gems = "gem", potion = "potion", key = "crown" }
	local ICON_PAL: { [string]: { Color3 } } = { gold = M.COLOR.gold, gems = M.COLOR.green, potion = M.COLOR.hudPurple, key = M.COLOR.amber }

	local function iconKindOf(reward: any): string
		if reward.gold ~= nil then
			return "gold"
		end
		if reward.gems ~= nil then
			return "gems"
		end
		if reward.itemId == "llave_dorada" or reward.itemId == "llave_brasa" then
			return "key"
		end
		return "potion"
	end

	-- Dibuja el pane de DIARIO: banner de racha, 7 días con icono propio, puntos de progreso y el botón.
	local function renderDaily(s: State)
		for _, child in daily:GetChildren() do
			child:Destroy()
		end
		-- Días ya cogidos en este ciclo: si hoy está reclamado, cuenta el día de hoy también.
		local done = if s.claimedToday then s.cycleDay else s.cycleDay - 1

		local banner = H.rect(daily, "Banner", W / 2 - 420, 186, 840, 44, 16, 3, M.COLOR.amber[1])
		H.grad(banner, M.COLOR.amber[1], M.COLOR.amber[2])
		H.ink(banner, 4)
		local giftTag = if dailyMultiplier() > 1 then `  ·  REGALO x{dailyMultiplier()}` else ""
		H.text(banner, "Racha", `RACHA: {s.streak} DÍAS  ·  SEMANA {done}/7{giftTag}`, 420, 22, 26, 5)

		local tileW, gap = 124, 12
		local startX = (W - (7 * tileW + 6 * gap)) / 2
		for day = 1, 7 do
			local reward = DailyReward.scale(DailyReward.days()[day], dailyMultiplier())
			local x = startX + (day - 1) * (tileW + gap)
			local isToday = day == s.cycleDay
			local pal = DAY_PALS[day]
			local tile = H.rect(daily, `Dia_{day}`, x, 240, tileW, 200, 16, 3, pal[1])
			H.grad(tile, pal[1], pal[2])
			H.ink(tile, if isToday then 6 else 3, if isToday then WHITE else BLACK)
			H.text(tile, "Dia", `DÍA {day}`, tileW / 2, 24, 22, 4)

			local kind = iconKindOf(reward)
			H.glyph(tile, "Icono", ICON_KIND[kind], tileW / 2, 84, 64, ICON_PAL[kind], 4)
			local amount = if reward.gold ~= nil then `{reward.gold} ORO` elseif reward.gems ~= nil then `{reward.gems} GEMAS` else ""
			H.text(tile, "Valor", amount, tileW / 2, 138, 20, 4)
			-- Si el día trae un objeto, se nombra debajo.
			local itemDef = if reward.itemId ~= nil then Items[reward.itemId] else nil
			local extra = if itemDef then `{itemDef.displayName} x{reward.quantity or 1}` else ""
			Label.box(tile, "Extra", extra, 8, 150, tileW - 16, 30, 16, 4)

			if day <= done then
				-- Día ya cogido: se atenúa y dice LISTO.
				local shade = H.rect(tile, "Hecho", 0, 0, tileW, 200, 16, 5, BLACK)
				shade.BackgroundTransparency = 0.45
				H.text(shade, "Listo", "LISTO", tileW / 2, 100, 26, 6, WHITE)
			elseif isToday then
				H.text(tile, "Hoy", "HOY", tileW / 2, 190, 18, 5, WHITE)
			end
		end

		-- Puntos de la semana: verde = cogido, borde blanco = el de hoy.
		for day = 1, 7 do
			local filled = day <= done
			local dot = H.rect(daily, `Punto_{day}`, W / 2 - 86 + (day - 1) * 26, 452, 16, 16, 8, 3, if filled then M.COLOR.lime[1] else Color3.fromRGB(40, 20, 70))
			H.ink(dot, 3, if day == s.cycleDay then WHITE else BLACK)
		end

		local canClaim = not s.claimedToday
		local label = if canClaim then "RECLAMAR EL REGALO DE HOY" else "YA RECLAMADO · VUELVE MAÑANA"
		local claimPal = if canClaim then M.COLOR.lime else M.COLOR.purple
		local button = H.button(daily, "Reclamar", W / 2 - 240, 484, 480, 74, 18, claimPal, 6, { plain = true, lip = 5 })
		H.text(button, "Label", label, 240, 37, 24, button.ZIndex + 1)
		if canClaim then
			button.MouseButton1Click:Connect(claimDaily)
		end
	end

	-- Dibuja el pane de TIEMPO: un hito por fila, con barra de progreso y botón.
	local function renderTime(s: State)
		for _, child in timePane:GetChildren() do
			if child.Name ~= "Sesion" then
				child:Destroy()
			end
		end
		local claimedSet: { [number]: boolean } = {}
		for _, index in s.claimed do
			claimedSet[index] = true
		end
		local elapsed = s.elapsed + (os.clock() - fetchedAt)
		for index, tier in PlaytimeRewards.tiers() do
			local y = 240 + (index - 1) * 80
			local needed = tier.minutes * 60
			local row = H.rect(timePane, `Hito_{index}`, 30, y, 940, 68, 16, 3, Color3.fromRGB(40, 20, 70))
			H.ink(row, 3)
			H.text(row, "Minutos", `{tier.minutes} MIN`, 20, 34, 30, 4, M.COLOR.amber[1], "left")
			Label.box(row, "Premio", describe(tier), 190, 12, 350, 44, 22, 4, WHITE, Enum.TextXAlignment.Left)
			local track = H.rect(row, "Barra", 560, 26, 220, 16, 8, 4, BLACK)
			local fraction = math.clamp(elapsed / needed, 0, 1)
			local fill = H.rect(track, "Relleno", 0, 0, math.floor(220 * fraction), 16, 8, 5, TIME_PAL[1])
			H.grad(fill, TIME_PAL[1], TIME_PAL[2])
			local done = claimedSet[index] == true
			local ready = elapsed >= needed and not done
			local label = if done then "RECLAMADO" elseif ready then "RECLAMAR" else `FALTAN {math.ceil((needed - elapsed) / 60)} MIN`
			local pal = if ready then M.COLOR.lime elseif done then M.COLOR.purple else M.COLOR.red
			local button = H.button(row, "Boton", 800, 10, 160, 48, 14, pal, 5, { plain = true, lip = 4 })
			H.text(button, "Label", label, 80, 24, 17, button.ZIndex + 1)
			if ready then
				button.MouseButton1Click:Connect(function()
					claimTime(index)
				end)
			end
		end
		timeInfo.Text = `Llevas {math.floor(elapsed / 60)} min seguidos en esta sesión`
	end

	refresh = function()
		local result = invoke(options.remotes, "RewardsState")
		if type(result) == "table" then
			state = result :: any
			fetchedAt = os.clock()
		end
		local s = state
		if s ~= nil then
			renderDaily(s)
			renderTime(s)
		end
	end

	-- Cambio de pestaña: solo se muestra un pane a la vez.
	local function showTab(id: string)
		current = id
		for key, pane in panes do
			pane.Visible = key == id
		end
		for key, b in tabs do
			local stroke = b:FindFirstChildOfClass("UIStroke")
			if stroke then
				stroke.Color = if key == id then WHITE else BLACK
				stroke.Thickness = if key == id then 5 else 4
			end
		end
	end

	M.live(gui, {
		tab = function(offer: any)
			showTab(tostring(offer))
		end,
	})
	showTab(current)

	gui:GetPropertyChangedSignal("Enabled"):Connect(function()
		if gui.Enabled then
			task.spawn(refresh)
		end
	end)

	-- Mientras la ventana está abierta, el tiempo y los hitos se actualizan solos.
	task.spawn(function()
		while true do
			task.wait(5)
			if gui.Enabled then
				refresh()
			end
		end
	end)

	return gui
end

return RewardsWindow

end
__defs["Shared.Util.DailyReward"] = function()
--!strict
--[[
	Regalo diario y racha. Reglas puras (sin Roblox), se prueban en DailyReward.spec.
	- Un premio por día (día = 86400 s, en UTC). Solo se reclama una vez al día.
	- Si se reclama el día siguiente al anterior, la racha sube; si se salta un día, vuelve a 1.
	- Los premios van en un ciclo de 7 días: el día 8 de racha vuelve al premio del día 1.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Result = __req("Shared.Util.Result")

type Reward = { gold: number?, gems: number?, itemId: string?, quantity: number? }
type State = { lastDay: number, streak: number }
type Status = { claimedToday: boolean, streak: number, nextStreak: number, reward: Reward, cycleDay: number }

local DailyReward = {}

DailyReward.CYCLE = 7
DailyReward.SECONDS_PER_DAY = 86400

-- Premio de cada día del ciclo (índice = día dentro del ciclo, 1..7).
local DAYS: { Reward } = {
	{ gold = 100 },
	{ gems = 2 },
	{ itemId = "xp_potion_10", quantity = 1 },
	{ gold = 300 },
	{ itemId = "llave_dorada", quantity = 1 },
	{ gems = 5 },
	{ itemId = "xp_potion_15", quantity = 2, gems = 10 },
}

function DailyReward.dayOf(unixSeconds: number): number
	return math.floor(unixSeconds / DailyReward.SECONDS_PER_DAY)
end

function DailyReward.empty(): State
	return { lastDay = 0, streak = 0 }
end

-- Qué pasa hoy: si ya se reclamó, cuánta racha hay y qué premio toca.
function DailyReward.status(state: State, today: number): Status
	local claimedToday = state.lastDay == today
	local continuing = state.lastDay == today - 1
	-- Si hoy no está reclamado, la racha que se obtendría al reclamar.
	local nextStreak = if claimedToday then state.streak elseif continuing then state.streak + 1 else 1
	local cycleDay = ((nextStreak - 1) % DailyReward.CYCLE) + 1
	return {
		claimedToday = claimedToday,
		streak = state.streak,
		nextStreak = nextStreak,
		reward = DAYS[cycleDay],
		cycleDay = cycleDay,
	}
end

-- Reclama el premio de hoy. Devuelve el estado nuevo y el premio, o un error si ya se reclamó.
function DailyReward.claim(state: State, today: number): Result.Result<{ state: State, reward: Reward, streak: number }>
	local status = DailyReward.status(state, today)
	if status.claimedToday then
		return Result.err("ya_reclamado_hoy")
	end
	local nextState: State = { lastDay = today, streak = status.nextStreak }
	return Result.ok({ state = nextState, reward = status.reward, streak = status.nextStreak })
end

function DailyReward.days(): { Reward }
	return DAYS
end

-- Premio con el oro y las gemas multiplicados (pase Regalo Doble). Los objetos no se multiplican.
function DailyReward.scale(reward: Reward, mult: number): Reward
	if mult == 1 then
		return reward
	end
	return {
		gold = if reward.gold ~= nil then math.floor(reward.gold * mult + 0.5) else nil,
		gems = if reward.gems ~= nil then math.floor(reward.gems * mult + 0.5) else nil,
		itemId = reward.itemId,
		quantity = reward.quantity,
	}
end

return table.freeze(DailyReward)

end
__defs["Shared.Util.PlaytimeRewards"] = function()
--!strict
--[[
	Premios por tiempo de juego seguido. Reglas puras, se prueban en PlaytimeRewards.spec.
	- Cuenta el tiempo desde que entras al servidor; si sales, vuelve a empezar.
	- Cada hito se reclama una vez por sesión. Más tiempo = mejor premio.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Result = __req("Shared.Util.Result")

type Tier = { minutes: number, gold: number?, gems: number?, itemId: string?, quantity: number? }

local PlaytimeRewards = {}

local TIERS: { Tier } = {
	{ minutes = 15, gold = 300 },
	{ minutes = 30, gems = 3 },
	{ minutes = 60, gold = 800, itemId = "llave_dorada", quantity = 1 },
	{ minutes = 90, gems = 8, itemId = "xp_potion_15", quantity = 2 },
	{ minutes = 120, gems = 15, itemId = "llave_brasa", quantity = 1 },
}

function PlaytimeRewards.tiers(): { Tier }
	return TIERS
end

-- Índices de los hitos ya cumplidos (alcanzados por el tiempo) y sin reclamar.
function PlaytimeRewards.ready(elapsedSeconds: number, claimed: { [number]: boolean }): { number }
	local list = {}
	for index, tier in TIERS do
		if elapsedSeconds >= tier.minutes * 60 and not claimed[index] then
			table.insert(list, index)
		end
	end
	return list
end

-- Reclama un hito. Error si no se ha alcanzado o ya se reclamó en esta sesión.
function PlaytimeRewards.claim(index: number, elapsedSeconds: number, claimed: { [number]: boolean }): Result.Result<Tier>
	local tier = TIERS[index]
	if tier == nil then
		return Result.err("hito_desconocido")
	end
	if claimed[index] then
		return Result.err("ya_reclamado")
	end
	if elapsedSeconds < tier.minutes * 60 then
		return Result.err("aun_no_disponible")
	end
	claimed[index] = true
	return Result.ok(tier)
end

return table.freeze(PlaytimeRewards)

end
__defs["Shared.Definitions.Items"] = function()
--!strict
-- Definiciones de ítems. La rareza y la categoría viven aquí como datos: el loot, el inventario y la UI las leen de esta tabla.
-- Oro y gemas no están aquí: son monedas de la cartera, no objetos de la mochila.
-- Valores provisionales: se ajustan en la pasada de balance.
local Types = __req("Shared.Types")

local Items: { [string]: Types.ItemDef } = {
	-- Materiales: lo que sueltan los mobs.
	ember_shard = { id = "ember_shard", displayName = "Fragmento de Brasa", rarity = "Common", category = "material", maxStack = 999 },
	wolf_pelt = { id = "wolf_pelt", displayName = "Piel de Lobo", rarity = "Common", category = "material", maxStack = 999 },
	stone_core = { id = "stone_core", displayName = "Núcleo de Piedra", rarity = "Common", category = "material", maxStack = 99 },
	spark_essence = { id = "spark_essence", displayName = "Esencia Chispa", rarity = "Rare", category = "material", maxStack = 99 },

	-- Frutas: se usarán con el sistema de frutas (pendiente).
	fruit_ember_moon = { id = "fruit_ember_moon", displayName = "Fruta Luna de Brasa", rarity = "Epic", category = "fruta", maxStack = 1 },

	-- Pociones: se usan desde el inventario.
	xp_potion_5 = { id = "xp_potion_5", displayName = "Poción de XP (5 min)", rarity = "Common", category = "pocion", maxStack = 99 },
	xp_potion_10 = { id = "xp_potion_10", displayName = "Poción de XP (10 min)", rarity = "Rare", category = "pocion", maxStack = 99 },
	xp_potion_15 = { id = "xp_potion_15", displayName = "Poción de XP (15 min)", rarity = "Rare", category = "pocion", maxStack = 99 },
	xp_potion_mega = { id = "xp_potion_mega", displayName = "Poción de XP Mega (10 min)", rarity = "Epic", category = "pocion", maxStack = 99 },
	gold_potion_10 = { id = "gold_potion_10", displayName = "Poción de Oro (10 min)", rarity = "Rare", category = "pocion", maxStack = 99 },
	gold_potion_30 = { id = "gold_potion_30", displayName = "Poción de Oro (30 min)", rarity = "Epic", category = "pocion", maxStack = 99 },
	gem_potion_10 = { id = "gem_potion_10", displayName = "Poción de Gemas (10 min)", rarity = "Epic", category = "pocion", maxStack = 99 },
	luck_potion_5 = { id = "luck_potion_5", displayName = "Poción de Suerte (5 min)", rarity = "Common", category = "pocion", maxStack = 99 },
	luck_potion_10 = { id = "luck_potion_10", displayName = "Poción de Suerte (10 min)", rarity = "Rare", category = "pocion", maxStack = 99 },
	luck_potion_30 = { id = "luck_potion_30", displayName = "Poción de Suerte (30 min)", rarity = "Epic", category = "pocion", maxStack = 99 },

	-- Llaves: abren cofres y accesos (todavía sin uso; se entregan por premios).
	llave_dorada = { id = "llave_dorada", displayName = "Llave Dorada", rarity = "Rare", category = "llave", maxStack = 20 },
	llave_brasa = { id = "llave_brasa", displayName = "Llave de Brasa", rarity = "Epic", category = "llave", maxStack = 5 },

	-- Accesorios: se equipan (pendiente de la ranura de equipo).
	anillo_brasa = { id = "anillo_brasa", displayName = "Anillo de Brasa", rarity = "Rare", category = "accesorio", maxStack = 1 },
	collar_lobo = { id = "collar_lobo", displayName = "Collar de Lobo", rarity = "Common", category = "accesorio", maxStack = 1 },
}

return table.freeze(Items)

end
-- ===== HUD =====
--!strict
--[[
	HUD con el kit Folk Stud UI. Los raíles laterales abren la tienda, rangos, mejoras,
	índice, mochila, habilidades, modos, premios, inicio y ajustes.
	Los paneles nuevos leen definiciones compartidas; el cliente solo presenta los datos.
]]

print("[FolkHud] iniciando")

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local GuiService = game:GetService("GuiService")
local Progression = __req("Shared.Util.Progression")
local Rewards = __req("Shared.Util.Rewards")
local Shop = __req("Shared.Definitions.Shop")
local Potions = __req("Shared.Definitions.Potions")
local Ranks = __req("Shared.Definitions.Ranks")
local UpgradeDefs = __req("Shared.Definitions.Upgrades")
local Perks = __req("Shared.Util.Perks")
local PotionInfo = __req("Shared.Util.PotionInfo")
local UpgradeRules = __req("Shared.Util.UpgradeRules")
local Abilities = __req("Shared.Definitions.Abilities")
local Types = __req("Shared.Types")
local MarketplaceService = game:GetService("MarketplaceService")
-- Si el módulo de imágenes no está, el HUD sigue funcionando con sus iconos de respaldo.
local okAssets, UiAssets = pcall(function()
	return __req("Shared.Definitions.UiAssets")
end)
if not okAssets then
	warn("[FolkHud] no encontré UiAssets; uso los iconos de respaldo")
	UiAssets = { get = function(_: string): string? return nil end }
end
local M = __req("FolkStudUI")
local H = M.helpers
local Label = __req("Ui.Label")

type IndexEntry = {
	label: string,
	target: string,
	glyph: string?,
	icon: string?,
	color: { Color3 },
}

local player = Players.LocalPlayer
local pg = player:WaitForChild("PlayerGui")
local remotes = ReplicatedStorage:WaitForChild("Remotes", 15)
local walletFx = if remotes then remotes:FindFirstChild("WalletFx") :: RemoteEvent? else nil
local rankUpRemote = if remotes then remotes:FindFirstChild("RankUp") :: RemoteEvent? else nil
local exchangeRemote = if remotes then remotes:FindFirstChild("ExchangeCurrency") :: RemoteEvent? else nil
local usePotionRemote = if remotes then remotes:FindFirstChild("UsePotion") :: RemoteEvent? else nil
local buyPotionRemote = if remotes then remotes:FindFirstChild("BuyPotion") :: RemoteEvent? else nil
local buyUpgradeRemote = if remotes then remotes:FindFirstChild("BuyUpgrade") :: RemoteEvent? else nil
local backpackRemote = if remotes then remotes:FindFirstChild("BackpackList") :: RemoteFunction? else nil
if walletFx == nil or rankUpRemote == nil then
	warn("[FolkHud] no encontré los remotos de economía: la interfaz se muestra, pero sin ganancias en vivo")
end

local WHITE = Color3.new(1, 1, 1)

local function compact(n: number): string
	if n >= 1e6 then
		return string.format("%.1fM", n / 1e6)
	elseif n >= 1e3 then
		return string.format("%dK", math.floor(n / 1e3))
	end
	return tostring(math.floor(n))
end

local function attributeNumber(name: string): number
	return tonumber(player:GetAttribute(name)) or 0
end

local function currentRank(): Rewards.RankDef
	return Rewards.rankOrDefault(tostring(player:GetAttribute("Rank") or "novato"))
end

-- 12345 -> "12.345": oro y gemas dentro de las ventanas.
local function grouped(n: number): string
	local text = tostring(math.floor(n))
	local reversed = text:reverse():gsub("(%d%d%d)", "%1."):reverse()
	return (reversed:gsub("^%.", ""))
end

local function ownsPass(id: string): boolean
	return player:GetAttribute("Pase_" .. id) == true
end

-- Niveles de mejora que publica el servidor como atributos "Mejora_<id>".
local function upgradeLevels(): UpgradeRules.Levels
	local levels: UpgradeRules.Levels = {}
	for _, def in UpgradeDefs do
		levels[def.id] = attributeNumber("Mejora_" .. def.id)
	end
	return levels
end

-- Descuento al subir de rango (pase + mejora). Es el mismo cálculo que hace el servidor, para enseñar el mismo precio.
local function rankDiscount(): number
	return Perks.combine({ Perks.fromPasses(Shop.GAMEPASSES, ownsPass), UpgradeRules.effects(upgradeLevels()) }).rankDiscount
end

-- Ventana con la lista de rangos. Se asigna más abajo, cuando existe; la ventana de rango la abre desde aquí.
local openRankList: () -> () = function() end

local function setLabel(parent: Instance, name: string, value: string)
	local l = parent:FindFirstChild(name)
	if l ~= nil and l:IsA("TextLabel") then
		l.Text = value
	end
end

-- Ventana sencilla con el estilo del kit: cartel con borde negro, texto y botón.
local function buildNotice(name: string, title: string, body: string): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name = name
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "notice")
	-- el kit calcula el tamaño de cada ventana con estos dos atributos; sin ellos falla al arrancar
	gui:SetAttribute("NeedW", 560 + 64)
	gui:SetAttribute("NeedH", 300 + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(560, 300) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, 560, 300, 14, 1)
	local card = H.rect(stage, "Window", 0, 0, 560, 300, 14, 1)
	H.ink(card, 4)
	H.studs(card, Vector2.new(50, 46), 0.8, 12, 1)
	H.text(stage, "Title", title, 280, 44, 42, 5)
	-- Long messages wrap and shrink inside a fixed safe area instead of stretching past the panel.
	Label.box(stage, "Body", body, 34, 88, 492, 112, 26, 5, WHITE)
	local ok = H.button(stage, "Ok", 140, 218, 280, 60, 16, M.COLOR.lime, 5, { action = "close" })
	H.text(ok, "Label", "ENTENDIDO", 140, 30, 34, ok.ZIndex + 1)
	M.live(gui, {})
	return gui
end

local notice = buildNotice("FolkAviso", "", "")

local function showNotice(title: string, body: string)
	setLabel(notice.Root.Stage, "Title", title)
	setLabel(notice.Root.Stage, "Body", body)
	M.show(notice, true)
end

-- ---------- Ventana de rangos (ventana de rebirth del kit) ----------
local rankGui = M.rebirth(pg, {
	name = "FolkRango",
	title = "Rangos",
	icon = M.ART.rebirth,
	from = "",
	to = "",
	gainFrom = "",
	gainTo = "",
	warn = "",
	barText = "",
	barFrac = 0,
	skip = "Ver rangos",
	skipSub = "",
})
rankGui.Enabled = false
local rankStage = rankGui.Root.Stage
local giftButton = rankStage:FindFirstChild("Gift")
if giftButton ~= nil then
	giftButton:Destroy() -- sin regalos todavía: no mostrar un botón que no hace nada
end
local rankLabel = rankStage:FindFirstChild("Rebirth")
if rankLabel ~= nil then
	-- El texto del kit (53 px) es más ancho que el botón y se solapaba con "Cerrar".
	-- Se cambia también la sombra (LabelDrop) y se reduce hasta caber con fitLabels.
	for _, name in { "Label", "LabelDrop" } do
		local label = rankLabel:FindFirstChild(name)
		if label ~= nil and label:IsA("TextLabel") then
			label.Text = "SUBIR DE RANGO"
			label.TextSize = 40
		end
	end
	M.fitLabels(rankGui)
end

local function refreshRankWindow()
	local rank = currentRank()
	local nxt = Rewards.nextRank(rank.id)
	local level = math.max(1, math.floor(attributeNumber("Level")))

	setLabel(rankStage, "From", rank.name)
	setLabel(rankStage, "To", if nxt ~= nil then nxt.name else "MÁXIMO")
	local plateFrom = rankStage:FindFirstChild("PlateFrom")
	local plateTo = rankStage:FindFirstChild("PlateTo")
	if plateFrom ~= nil then
		setLabel(plateFrom, "Value", `Oro x{rank.goldMult}`)
	end
	if plateTo ~= nil then
		setLabel(plateTo, "Value", `Oro x{if nxt ~= nil then nxt.goldMult else rank.goldMult}`)
	end
	if nxt ~= nil then
		-- Precio real: con el pase Rangos -25 % o la mejora Negociante sale más barato, igual que en el servidor.
		local cost = Rewards.rankCost(nxt, rankDiscount())
		setLabel(rankStage, "Warn", `Coste: {grouped(cost.gold)} oro · {cost.gems} gemas · nivel {nxt.minLevel}`)
		setLabel(rankStage, "BarText", `Nivel {level} / {nxt.minLevel}`)
		M.setBar(rankGui, math.clamp(level / nxt.minLevel, 0, 1))
	else
		setLabel(rankStage, "Warn", "Ya estás en el rango máximo")
		setLabel(rankStage, "BarText", "Rango máximo")
		M.setBar(rankGui, 1)
	end
end

local function openRank()
	refreshRankWindow()
	M.show(rankGui, true)
end

-- El botón RANGO del menú abre la ventana directamente: hay que rellenarla también al abrirla.
rankGui:GetPropertyChangedSignal("Enabled"):Connect(function()
	if rankGui.Enabled then
		refreshRankWindow()
	end
end)
player:GetAttributeChangedSignal("Level"):Connect(function()
	if rankGui.Enabled then
		refreshRankWindow()
	end
end)

M.live(rankGui, {
	rebirth = function()
		if rankUpRemote ~= nil then
			rankUpRemote:FireServer()
		end
	end,
	skip = function()
		openRankList()
	end,
})
-- El precio cambia si se compra el pase de descuento o se sube la mejora Negociante con la ventana abierta.
for _, attribute in { "Pase_descuento_rango", "Mejora_negociante" } do
	player:GetAttributeChangedSignal(attribute):Connect(function()
		if rankGui.Enabled then
			refreshRankWindow()
		end
	end)
end

-- ---------- Tienda: paquete, pases de Robux, pociones y cambio oro <-> gemas ----------
local EXCHANGE_RATE = 200 -- igual que Economy.EXCHANGE.goldPerGem en el servidor
local EXCHANGE_ERRORS: { [string]: string } = {
	cantidad_invalida = "La cantidad no es válida",
	oro_insuficiente = "Te falta oro para ese cambio",
	gemas_insuficientes = "Te faltan gemas para ese cambio",
	direccion_invalida = "Ese cambio no existe",
	profile_not_loaded = "Tu progreso todavía se está cargando",
	payload_invalido = "La petición no es válida",
	demasiadas_peticiones = "Espera un momento y vuelve a probar",
}

local function palette(name: string?): { Color3 }
	return (if name ~= nil then M.COLOR[name] else nil) or M.COLOR.amber
end

-- Imágenes de cada pase (ver UiAssets). Sin ID, la tarjeta dibuja su icono vectorial.
local PASS_ART: { [string]: string } = {
	doble_oro = "pase_oro",
	gemas_x2 = "pase_gemas",
	suerte_vip = "pase_suerte",
	suerte_dragon = "pase_suerte",
	pack_capitan = "pase_pack",
}

local function findPass(id: string): Shop.GamePass?
	for _, item in Shop.GAMEPASSES do
		if item.id == id then
			return item
		end
	end
	return nil
end

-- La tienda usa la ventana con secciones del kit. Todo sale de los catálogos compartidos:
-- Shop (pases y paquete), Potions (pociones) y la tasa de cambio. Aquí solo se presenta.
local function buildShopWindow(): ScreenGui
	local passOffers: { any } = {}
	local bundleOffer: any = nil
	for _, item in Shop.GAMEPASSES do
		if item.includes == nil then
			-- Imagen subida (UiAssets) o, si no hay, la del kit que pida el pase ("star", "gift"); si no, el dibujo vectorial.
			local kitArt = if item.icon ~= nil then (M.ART :: any)[item.icon] else nil
			table.insert(passOffers, { id = item.id, title = item.title, desc = item.desc, price = item.price, glyph = item.glyph, art = UiAssets.get(PASS_ART[item.id] or "") or kitArt, color = palette(item.color), tag = item.tag })
		elseif bundleOffer == nil then
			local show: { any } = {}
			for _, includedId in item.includes do
				local included = findPass(includedId)
				if included ~= nil then
					table.insert(show, { glyph = included.glyph or "gem", color = palette(included.color) })
				end
			end
			local percent = Shop.savingsPercent(item)
			bundleOffer = {
				id = item.id,
				title = item.title,
				price = item.price,
				old = item.oldPrice,
				off = if percent > 0 then `-{percent}%` else nil,
				glyph = item.glyph,
				show = show,
				lines = {
					{ `Los {#show} pases juntos`, WHITE },
					{ "Tuyos para siempre", WHITE },
					{ if percent > 0 then `Ahorras el {percent} %` else item.desc, M.COLOR.gold[1] },
				},
			}
		end
	end

	-- Todas las pociones del catálogo, en su orden. Se pagan con gemas u oro según la poción.
	local potionList: { Potions.Potion } = {}
	for _, def in Potions do
		table.insert(potionList, def)
	end
	table.sort(potionList, function(a: Potions.Potion, b: Potions.Potion): boolean
		return a.order < b.order
	end)
	local kindColors: { [string]: { Color3 } } = { xp = M.COLOR.purple, gold = M.COLOR.gold, gems = M.COLOR.green, luck = M.COLOR.lime }
	local potionOffers: { any } = {}
	for _, def in potionList do
		table.insert(potionOffers, {
			id = def.id,
			title = PotionInfo.title(def),
			desc = PotionInfo.describe(def),
			priceText = if def.goldPrice ~= nil then `{grouped(def.goldPrice)} oro` else `{def.gemPrice or 0} gemas`,
			action = "buyPotion",
			glyph = "potion",
			art = UiAssets.get("pocion_" .. def.kind) or UiAssets.get("pocion_xp"),
			color = if def.id == "xp_potion_mega" then M.COLOR.pink else (kindColors[def.kind] or M.COLOR.purple),
		})
	end

	local tradeOffers = {
		{ id = "oro_gemas", title = "Oro a gemas", rate = `{EXCHANGE_RATE} oro = 1 gema`, glyph = "gem", color = M.COLOR.gold, direction = "goldToGems" },
		{ id = "gemas_oro", title = "Gemas a oro", rate = `1 gema = {EXCHANGE_RATE} oro`, glyph = "coin", color = M.COLOR.green, direction = "gemsToGold" },
	}

	local gui = M.shop(pg, {
		name = "FolkTienda",
		title = "Tienda",
		icon = M.ART.shop,
		wallet = true,
		noGift = true,
		labels = { bundles = "PACK", passes = "PASES", potions = "POCIONES", trades = "CAMBIO" },
		bundle = bundleOffer,
		passes = passOffers,
		potions = potionOffers,
		trades = tradeOffers,
	})
	gui.Enabled = false

	M.live(gui, {
		buy = function(offer: any)
			local item = findPass(tostring(offer))
			if item == nil then
				return
			end
			if player:GetAttribute("Pase_" .. item.id) == true then
				showNotice(item.title, "Ya lo tienes: su efecto está activo.")
			elseif item.gamePassId == 0 then
				showNotice(item.title, "Este pase todavía no está a la venta.")
			else
				MarketplaceService:PromptGamePassPurchase(player, item.gamePassId)
			end
		end,
		buyPotion = function(offer: any)
			if buyPotionRemote ~= nil then
				buyPotionRemote:FireServer({ itemId = tostring(offer) })
			end
		end,
		exchange = function(offer: any)
			local direction, amountText = string.match(tostring(offer), "^(%a+):(%w+)$")
			if direction == nil or amountText == nil then
				return
			end
			local amount: number?
			if amountText == "max" then
				local have = if direction == "goldToGems" then math.floor(attributeNumber("Gold") / EXCHANGE_RATE) else attributeNumber("Gems")
				amount = math.floor(have)
			else
				amount = tonumber(amountText)
			end
			if amount == nil or amount < 1 then
				showNotice("Cambio", "No tienes lo suficiente para ese cambio")
				return
			end
			if exchangeRemote == nil then
				showNotice("Cambio no disponible", "Falta el servidor de cambio")
				return
			end
			exchangeRemote:FireServer({ direction = direction, amount = amount })
		end,
	})
	return gui
end

local shopGui = buildShopWindow()

-- ---------- Raíles de botones ----------
local screens: { [string]: ScreenGui } = { FolkRango = rankGui, FolkAviso = notice }
screens.FolkTienda = shopGui

-- Mochila (kit): el contenido sale del servidor. El kit no se actualiza solo, así que se reconstruye
-- al cambiar el inventario, conservando si estaba abierta.
local POTION_ERRORS: { [string]: string } = {
	no_es_pocion = "Ese objeto no se puede usar",
	sin_pocion = "No te quedan pociones de ese tipo",
	gemas_insuficientes = "Te faltan gemas",
	oro_insuficiente = "Te falta oro",
	pocion_sin_precio = "Esa poción no está a la venta",
	demasiadas_peticiones = "Espera un momento y vuelve a probar",
	payload_invalido = "La petición no es válida",
	profile_not_loaded = "Tu progreso todavía se está cargando",
	stack_full = "No cabe más de ese objeto",
	item_insuficiente = "Ya no te queda ese objeto",
}

local UPGRADE_ERRORS: { [string]: string } = {
	oro_insuficiente = "Te falta oro para esa mejora",
	gemas_insuficientes = "Te faltan gemas para esa mejora",
	nivel_maximo = "Esa mejora ya está al máximo",
	mejora_desconocida = "Esa mejora no existe",
	demasiadas_peticiones = "Espera un momento y vuelve a probar",
	payload_invalido = "La petición no es válida",
	profile_not_loaded = "Tu progreso todavía se está cargando",
}

local function fetchBackpack(): { any }
	local list: { any } = {}
	if backpackRemote ~= nil then
		local remote = backpackRemote :: RemoteFunction
		local ok, result = pcall(function()
			return remote:InvokeServer()
		end)
		if ok and type(result) == "table" then
			list = result
		end
	end
	return list
end

local InventoryWindow = __req("Ui.InventoryWindow")
local RewardsWindow = __req("Ui.RewardsWindow")

-- Inventario: todos los objetos de la mochila por categoría. Oro y gemas no están aquí.
local function buildBackpack(): ScreenGui
	local items: { any } = {}
	for _, it in fetchBackpack() do
		table.insert(items, {
			id = it.id,
			name = it.name,
			rarity = it.rarity,
			category = it.category or "material",
			count = it.count or 1,
			desc = it.desc,
			stats = it.stats,
			use = it.use,
		})
	end
	return InventoryWindow.build(pg, {
		items = items,
		onUse = function(id: string)
			if usePotionRemote ~= nil then
				usePotionRemote:FireServer({ itemId = id })
			end
		end,
		notice = showNotice,
	})
end

local function refreshBackpack()
	local old = screens.FolkMochila
	local wasOpen = old ~= nil and old.Enabled
	local gui = buildBackpack()
	gui.Enabled = wasOpen
	screens.FolkMochila = gui
	if old ~= nil then
		old:Destroy()
	end
end
screens.FolkMochila = buildBackpack()

-- El servidor pide abrir una ventana (por ejemplo, la tienda desde su cartel en el hub).
local openWindowRemote = if remotes then remotes:FindFirstChild("OpenWindow") :: RemoteEvent? else nil
if openWindowRemote ~= nil then
	openWindowRemote.OnClientEvent:Connect(function(screenName: any)
		local target = screens[tostring(screenName)]
		if target ~= nil then
			M.show(target, true)
		end
	end)
end

-- Premios: regalo diario (racha de 7 días) y premios por tiempo seguido.
if remotes ~= nil then
	screens.FolkPremios = RewardsWindow.build(pg, { remotes = remotes :: Folder, notice = showNotice })
end
screens.FolkMochila.Enabled = false

-- ---------- Lista de rangos: los que ya tienes, el siguiente con lo que te falta y los que quedan ----------
local RANK_COLORS: { [string]: { Color3 } } = {
	novato = M.COLOR.blue,
	aprendiz = M.COLOR.green,
	guerrero = M.COLOR.lime,
	veterano = M.COLOR.orange,
	maestro = M.COLOR.purple,
	elite = M.COLOR.pink,
	leyenda = M.COLOR.gold,
	campeon = M.COLOR.amber,
	mitico = M.COLOR.hudPurple,
	divino = M.COLOR.crimson,
}
local PANEL_DARK = Color3.fromRGB(28, 12, 58)
local PANEL_LOCKED = Color3.fromRGB(36, 24, 64)
local TEXT_DIM = Color3.fromRGB(160, 145, 190)
local BLACK = Color3.new(0, 0, 0)

local function buildRankListWindow(): ScreenGui
	local W, HEIGHT = 820, 700
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkRangos"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "ranks")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local window = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(window, M.COLOR.hudPurple[1], M.COLOR.hudPurple[3])
	H.ink(window, 4)
	H.studs(window, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "RANGOS", W / 2, 42, 48, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)
	local summary = Label.box(stage, "Sub", "", 44, 80, W - 88, 36, 22, 6, WHITE)

	-- Meta: qué te falta para el siguiente rango.
	local goal = H.rect(stage, "Meta", 28, 124, W - 56, 66, 14, 3, PANEL_DARK)
	H.ink(goal, 3)
	local goalText = Label.box(goal, "Texto", "", 14, 8, W - 84, 50, 20, 6, WHITE)

	local ROW_H, GAP = 96, 10
	local list = H.new("ScrollingFrame", {
		Name = "Lista",
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(28, 204),
		Size = UDim2.fromOffset(W - 56, 394),
		CanvasSize = UDim2.fromOffset(0, #Ranks * (ROW_H + GAP)),
		ScrollBarThickness = 8,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ZIndex = 3,
	}, stage) :: ScrollingFrame

	local goButton = H.button(stage, "SubirRango", W / 2 - 160, 618, 320, 62, 15, M.COLOR.lime, 6, { action = "openRankUp", lip = 5 })
	H.text(goButton, "Label", "SUBIR DE RANGO", 160, 31, 26, 8)

	local STATE_TEXT = { done = "LOGRADO", current = "TU RANGO", next = "SIGUIENTE", locked = "BLOQUEADO" }

	local function rebuild()
		for _, child in list:GetChildren() do
			child:Destroy()
		end
		local current = currentRank()
		local currentIndex = Rewards.rankIndex(current.id)
		local nxt = Rewards.nextRank(current.id)
		local level = math.floor(attributeNumber("Level"))
		local gold, gems = attributeNumber("Gold"), attributeNumber("Gems")
		local discount = rankDiscount()
		local rowW = W - 56 - 14 -- deja sitio a la barra de desplazamiento

		summary.Text = if nxt ~= nil then `Tu rango: {string.upper(current.name)}  ·  Siguiente: {string.upper(nxt.name)}` else `Tu rango: {string.upper(current.name)}  ·  ¡Rango máximo!`
		if nxt ~= nil then
			local cost = Rewards.rankCost(nxt, discount)
			local missing: { string } = {}
			if nxt.minLevel > level then
				table.insert(missing, `{nxt.minLevel - level} nivel(es)`)
			end
			if cost.gold > gold then
				table.insert(missing, `{grouped(cost.gold - gold)} oro`)
			end
			if cost.gems > gems then
				table.insert(missing, `{cost.gems - gems} gemas`)
			end
			goalText.Text = if #missing == 0 then `¡Ya cumples los requisitos para {string.upper(nxt.name)}! Pulsa SUBIR DE RANGO.` else `Para {string.upper(nxt.name)} te falta: {table.concat(missing, "  ·  ")}`
		else
			goalText.Text = "Has desbloqueado todos los rangos. ¡Eres una leyenda!"
		end

		for index, rank in Ranks do
			local pal = RANK_COLORS[rank.id] or M.COLOR.blue
			local state = if index < currentIndex then "done" elseif index == currentIndex then "current" elseif index == currentIndex + 1 then "next" else "locked"
			local y = (index - 1) * (ROW_H + GAP)
			local row = H.rect(list, "Rango_" .. rank.id, 0, y, rowW, ROW_H, 14, 4, if state == "current" then pal[1] elseif state == "locked" then PANEL_LOCKED else PANEL_DARK)
			if state == "current" then
				H.grad(row, pal[1], pal[3])
			end
			H.ink(row, if state == "current" or state == "next" then 5 else 3, if state == "current" then WHITE elseif state == "next" then M.COLOR.gold[1] else BLACK)

			local badge = H.rect(row, "Insignia", 14, 18, 60, 60, 30, 5, if state == "locked" then Color3.fromRGB(90, 80, 110) else pal[1])
			H.ink(badge, 3)
			H.text(badge, "Numero", tostring(index), 30, 30, 30, 6)

			local nameColor = if state == "locked" then TEXT_DIM else WHITE
			H.text(row, "Nombre", string.upper(rank.name), 92, 24, 28, 6, nameColor, "left")
			local requirements = if index == 1 then "Rango inicial" else `Nivel {rank.minLevel}  ·  {grouped(Rewards.rankCost(rank, discount).gold)} oro  ·  {Rewards.rankCost(rank, discount).gems} gemas`
			H.text(row, "Requisitos", requirements, 92, 56, 19, 6, nameColor, "left")
			local bonuses = `Oro x{rank.goldMult}  ·  Gemas x{rank.gemMult}  ·  Suerte +{math.floor(rank.luck * 100 + 0.5)} %`
			H.text(row, "Bonos", bonuses, 92, 78, 17, 6, if state == "locked" then TEXT_DIM elseif state == "current" then WHITE else M.COLOR.gold[1], "left")

			local pillColor = if state == "done" then M.COLOR.green[2] elseif state == "current" then M.COLOR.gold[2] elseif state == "next" then M.COLOR.amber[1] else Color3.fromRGB(70, 60, 95)
			local pill = H.rect(row, "Estado", rowW - 168, 14, 152, 32, 16, 5, pillColor)
			H.ink(pill, 3)
			H.text(pill, "Texto", STATE_TEXT[state], 76, 16, 17, 6)
		end
	end

	M.live(gui, {
		openRankUp = function()
			M.show(gui, false)
			M.show(rankGui, true)
		end,
	})
	gui:GetPropertyChangedSignal("Enabled"):Connect(function()
		if gui.Enabled then
			rebuild()
		end
	end)
	for _, attribute in { "Level", "Rank", "Gold", "Gems", "Pase_descuento_rango", "Mejora_negociante" } do
		player:GetAttributeChangedSignal(attribute):Connect(function()
			if gui.Enabled then
				rebuild()
			end
		end)
	end
	rebuild()
	return gui
end

local rankListGui = buildRankListWindow()
screens.FolkRangos = rankListGui
openRankList = function()
	M.show(rankGui, false)
	M.show(rankListGui, true)
end

-- ---------- Mejoras permanentes: se compran con oro o gemas y se quedan para siempre ----------
-- El servidor valida y cobra (UpgradeService). Aquí solo se muestran nivel, efecto y precio del siguiente nivel.
local function buildImprovementsWindow(): ScreenGui
	local W, HEIGHT = 820, 700
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkMejoras"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "upgrades")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local window = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(window, M.COLOR.lime[1], M.COLOR.green[3])
	H.ink(window, 4)
	H.studs(window, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "MEJORAS", W / 2, 42, 48, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)
	Label.box(stage, "Sub", "Mejoras permanentes: se compran con oro o gemas y se quedan para siempre.", 44, 80, W - 88, 40, 20, 6, WHITE)

	-- Saldo: oro y gemas, para saber qué puedes comprar.
	local goldChip = H.rect(stage, "Oro", 28, 128, 372, 50, 14, 3, PANEL_DARK)
	H.ink(goldChip, 3)
	H.text(goldChip, "Etiqueta", "ORO", 18, 25, 22, 6, M.COLOR.gold[1], "left")
	local goldValue = H.text(goldChip, "Valor", "0", 354, 25, 26, 6, WHITE, "right")
	local gemChip = H.rect(stage, "Gemas", 420, 128, 372, 50, 14, 3, PANEL_DARK)
	H.ink(gemChip, 3)
	H.text(gemChip, "Etiqueta", "GEMAS", 18, 25, 22, 6, M.COLOR.lime[1], "left")
	local gemValue = H.text(gemChip, "Valor", "0", 354, 25, 26, 6, WHITE, "right")

	-- Poción activa (de XP, oro, gemas o suerte).
	local potionCard = H.rect(stage, "Pocion", 28, 190, W - 56, 52, 14, 3, PANEL_DARK)
	H.ink(potionCard, 3)
	local potionText = Label.box(potionCard, "Texto", "", 14, 6, W - 84, 40, 19, 6, WHITE)

	local ROW_H, GAP = 96, 10
	local list = H.new("ScrollingFrame", {
		Name = "Lista",
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(28, 256),
		Size = UDim2.fromOffset(W - 56, 346),
		CanvasSize = UDim2.fromOffset(0, #UpgradeDefs * (ROW_H + GAP)),
		ScrollBarThickness = 8,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ZIndex = 3,
	}, stage) :: ScrollingFrame

	local ranksButton = H.button(stage, "ViewRanks", 100, 622, 270, 58, 15, M.COLOR.purple, 6, { action = "openRanks", lip = 5 })
	H.text(ranksButton, "Label", "VER RANGOS", 135, 29, 26, 8)
	local shopButton = H.button(stage, "OpenShop", 450, 622, 270, 58, 15, M.COLOR.lime, 6, { action = "openShop", lip = 5 })
	H.text(shopButton, "Label", "ABRIR TIENDA", 135, 29, 26, 8)

	-- Las filas se crean una vez y se actualizan en su sitio: el oro cambia con cada mob y no se deben
	-- destruir botones mientras el jugador los pulsa.
	type Row = { def: any, name: TextLabel, now: TextLabel, nextLabel: TextLabel, buy: GuiButton, buyLabel: TextLabel, maxTag: GuiObject }
	local rows: { Row } = {}
	local rowW = W - 56 - 14
	local CANT_PAY = Color3.fromRGB(255, 120, 120)

	for index, def in UpgradeDefs do
		local pal = palette(def.color)
		local y = (index - 1) * (ROW_H + GAP)
		local row = H.rect(list, "Mejora_" .. def.id, 0, y, rowW, ROW_H, 14, 4, PANEL_DARK)
		H.ink(row, 3)
		local icon = H.rect(row, "Icono", 14, 18, 60, 60, 30, 5, pal[1])
		H.ink(icon, 3)
		H.glyph(icon, "Dibujo", def.glyph, 30, 30, 44, pal, 6)
		local nameLabel = H.text(row, "Nombre", "", 92, 22, 26, 6, WHITE, "left")
		local nowLabel = H.text(row, "Ahora", "", 92, 52, 18, 6, M.COLOR.gold[1], "left")
		local nextLabel = H.text(row, "Siguiente", "", 92, 76, 16, 6, TEXT_DIM, "left")

		local buy = H.button(row, "Comprar", rowW - 196, 18, 180, 60, 14, M.COLOR.lime, 6, { lip = 5 })
		local buyLabel = H.text(buy, "Label", "", 90, 30, 22, buy.ZIndex + 1)
		local maxTag = H.rect(row, "Maximo", rowW - 196, 18, 180, 60, 14, 6, M.COLOR.green[3])
		H.ink(maxTag, 3)
		H.text(maxTag, "Texto", "MÁXIMO", 90, 30, 24, 7)

		buy.MouseButton1Click:Connect(function()
			local level = UpgradeRules.levelOf(upgradeLevels(), def.id)
			if level >= def.maxLevel then
				return
			end
			local cost = UpgradeRules.cost(def, level)
			local have = attributeNumber(if def.currency == "gold" then "Gold" else "Gems")
			if have < cost then
				showNotice("Mejora", if def.currency == "gold" then "Te falta oro para esa mejora" else "Te faltan gemas para esa mejora")
				return
			end
			if buyUpgradeRemote ~= nil then
				buyUpgradeRemote:FireServer({ upgradeId = def.id })
			end
		end)
		table.insert(rows, { def = def, name = nameLabel, now = nowLabel, nextLabel = nextLabel, buy = buy, buyLabel = buyLabel, maxTag = maxTag })
	end

	local function refresh()
		goldValue.Text = grouped(attributeNumber("Gold"))
		gemValue.Text = grouped(attributeNumber("Gems"))
		local levels = upgradeLevels()
		for _, row in rows do
			local def = row.def
			local level = UpgradeRules.levelOf(levels, def.id)
			local maxed = level >= def.maxLevel
			row.name.Text = `{string.upper(def.name)}  {level}/{def.maxLevel}`
			row.now.Text = `Ahora: {UpgradeRules.effectText(def, level)}`
			row.maxTag.Visible = maxed
			row.buy.Visible = not maxed
			if maxed then
				row.nextLabel.Text = def.desc
			else
				local cost = UpgradeRules.cost(def, level)
				local have = attributeNumber(if def.currency == "gold" then "Gold" else "Gems")
				row.nextLabel.Text = `Siguiente nivel: {UpgradeRules.effectText(def, level + 1)}`
				row.buyLabel.Text = `{grouped(cost)} {if def.currency == "gold" then "oro" else "gemas"}`
				row.buyLabel.TextColor3 = if have >= cost then WHITE else CANT_PAY
			end
		end
	end

	local function refreshPotion()
		local kind = tostring(player:GetAttribute("PotionKind") or "")
		local left = attributeNumber("PotionEnd") - workspace:GetServerTimeNow()
		local queued = attributeNumber("PotionQueue")
		if kind ~= "" and left > 0 then
			local effect = string.upper(PotionInfo.effectText(kind, attributeNumber("PotionMult")))
			local time = string.format("%d:%02d", math.floor(left / 60), math.floor(left % 60))
			potionText.Text = `POCIÓN ACTIVA: {effect}  ·  {time}` .. (if queued > 0 then `  ·  +{queued} en cola` else "")
		else
			potionText.Text = "Sin poción activa. Hay pociones de XP, oro, gemas y suerte en la tienda."
		end
	end

	M.live(gui, {
		openRanks = function()
			M.show(gui, false)
			openRankList()
		end,
		openShop = function()
			M.show(gui, false)
			M.show(shopGui, true)
		end,
	})
	refresh()
	refreshPotion()
	player:GetAttributeChangedSignal("Gold"):Connect(refresh)
	player:GetAttributeChangedSignal("Gems"):Connect(refresh)
	for _, def in UpgradeDefs do
		player:GetAttributeChangedSignal("Mejora_" .. def.id):Connect(refresh)
	end
	task.spawn(function()
		while gui.Parent ~= nil do
			if gui.Enabled then
				refreshPotion()
			end
			task.wait(1)
		end
	end)
	return gui
end

screens.FolkMejoras = buildImprovementsWindow()
-- La pantalla ÍNDICE se construye al final, cuando todos los destinos del HUD existen.

-- Catálogo real de habilidades: consume las mismas definiciones y el mismo orden que CombatClient.
local function buildAbilitiesWindow(): ScreenGui
	local W, HEIGHT = 760, 600
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkFrutas"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "abilities")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local window = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(window, M.COLOR.orange[1], M.COLOR.orange[3])
	H.ink(window, 4)
	H.studs(window, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "FRUTAS Y HABILIDADES", W / 2, 42, 42, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)
	local levelLine = H.text(stage, "LevelLine", "", W / 2, 91, 22, 6, WHITE)
	Label.box(stage, "Controls", "Usa las teclas 1–4 o despliega HABILIDADES en la pantalla para usar los botones táctiles.", 44, 108, W - 88, 42, 18, 6, WHITE)

	local ordered: { Types.AbilityDef } = {}
	for _, ability in Abilities do
		table.insert(ordered, ability)
	end
	table.sort(ordered, function(a, b)
		if a.requiredLevel ~= b.requiredLevel then
			return a.requiredLevel < b.requiredLevel
		end
		return a.id < b.id
	end)

	local stateLabels: { TextLabel } = {}
	for index, ability in ordered do
		local col = (index - 1) % 2
		local row = math.floor((index - 1) / 2)
		local x = 28 + col * 360
		local y = 164 + row * 184
		local palette = if ability.rarity == "Epic" then M.COLOR.pink elseif ability.rarity == "Rare" then M.COLOR.blue else M.COLOR.lime
		local card = H.rect(stage, "Ability_" .. ability.id, x, y, 344, 168, 14, 3, Color3.fromRGB(28, 12, 58))
		H.ink(card, 3)
		local key = H.rect(card, "Key", 14, 14, 48, 48, 24, 5, palette[1])
		H.grad(key, palette[1], palette[2])
		H.ink(key, 3)
		H.text(key, "Number", tostring(index), 24, 24, 28, 7)
		Label.box(card, "Name", ability.displayName, 72, 12, 254, 38, 24, 6, WHITE, Enum.TextXAlignment.Left)
		local status = Label.box(card, "State", "", 72, 54, 254, 24, 18, 6, WHITE, Enum.TextXAlignment.Left)
		table.insert(stateLabels, status)

		-- Tres líneas cortas en vez de una larga que se partía en dos: tipo, alcance y rareza.
		local kindLine = if ability.kind == "area"
			then "ÁREA"
			elseif ability.kind == "multi"
			then "COMBO " .. tostring(ability.hits) .. " GOLPES"
			else "OBJETIVO"
		local reachLine = if ability.kind == "area"
			then "RADIO " .. tostring(ability.radius)
			else "ALCANCE " .. tostring(ability.range)
		local rarityLabel = if ability.rarity == "Common" then "COMÚN" elseif ability.rarity == "Rare" then "RARO" elseif ability.rarity == "Epic" then "ÉPICO" else string.upper(ability.rarity)
		local stats = "DAÑO " .. tostring(ability.damage) .. " · " .. kindLine
			.. "\n" .. reachLine .. " · RECARGA " .. tostring(ability.cooldown) .. "s"
			.. "\nRAREZA: " .. rarityLabel
		Label.box(card, "Stats", stats, 14, 90, 316, 70, 15, 6, WHITE, Enum.TextXAlignment.Left)
	end

	Label.box(stage, "FruitNotice", "El equipamiento y las habilidades propias de cada fruta aún no están activos. Este catálogo muestra las cuatro habilidades que ya funcionan.", 38, 542, W - 76, 42, 16, 5, WHITE)

	local function refreshAbilities()
		local level = math.max(1, math.floor(attributeNumber("Level")))
		local unlockedCount = 0
		for index, ability in ordered do
			local unlocked = level >= ability.requiredLevel
			if unlocked then unlockedCount += 1 end
			stateLabels[index].Text = if unlocked then "DESBLOQUEADA" else "BLOQUEADA · NIVEL " .. tostring(ability.requiredLevel)
			stateLabels[index].TextColor3 = if unlocked then M.COLOR.lime[1] else M.COLOR.red[1]
		end
		levelLine.Text = string.format("TU NIVEL: %d  ·  HABILIDADES DESBLOQUEADAS: %d/%d", level, unlockedCount, #ordered)
	end

	M.live(gui, {})
	refreshAbilities()
	player:GetAttributeChangedSignal("Level"):Connect(refreshAbilities)
	return gui
end

screens.FolkFrutas = buildAbilitiesWindow()
-- Inicio: guía corta de cuatro pasos con lo que el jugador puede hacer ahora mismo.
local function buildHomeWindow(): ScreenGui
	local W, HEIGHT = 700, 540
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkInicio"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "home")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local card = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(card, M.COLOR.pink[1], M.COLOR.pink[3])
	H.ink(card, 4)
	H.studs(card, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "BIENVENIDO", W / 2, 42, 48, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)

	local steps = {
		{ glyph = "modes", palette = M.COLOR.purple, title = "1 · Combate", body = "Derrota a los enemigos de la isla para ganar oro, gemas y experiencia." },
		{ glyph = "upgrade", palette = M.COLOR.lime, title = "2 · Sube de nivel", body = "Al subir de nivel desbloqueas habilidades. Úsalas con las teclas 1 a 4." },
		{ glyph = "waves", palette = M.COLOR.hudBlue, title = "3 · Oleadas y jefes", body = "Abre MODOS para entrar a oleadas o enfrentarte a un jefe." },
		{ glyph = "gem", palette = M.COLOR.gold, title = "4 · Tienda", body = "Cambia oro por gemas, compra pociones de XP y mira los pases." },
	}
	local cw, ch, gap = 310, 150, 20
	for index, step in steps do
		local x = 30 + ((index - 1) % 2) * (cw + gap)
		local y = 100 + math.floor((index - 1) / 2) * (ch + 18)
		local tile = H.rect(stage, "Paso" .. index, x, y, cw, ch, 14, 3, Color3.fromRGB(28, 12, 58))
		H.ink(tile, 3)
		H.glyph(tile, "Icono", step.glyph, 44, 40, 58, step.palette, 4)
		H.text(tile, "Titulo", step.title, 88, 38, 24, 6, step.palette[1], "left")
		Label.box(tile, "Texto", step.body, 14, 76, cw - 28, ch - 88, 18, 6, WHITE, Enum.TextXAlignment.Left)
	end

	local play = H.button(stage, "Jugar", (W - 300) / 2, 446, 300, 64, 16, M.COLOR.lime, 6, { action = "close", lip = 5 })
	H.text(play, "Label", "A JUGAR", 150, 31, 34, play.ZIndex + 1)
	M.live(gui, {})
	return gui
end

screens.FolkInicio = buildHomeWindow()

-- Ajustes funcionales de accesibilidad local: no simulan opciones de audio que aún no existen.
local function buildSettingsWindow(): ScreenGui
	local W, HEIGHT = 620, 460
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkAjustes"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "settings")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local card = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(card, M.COLOR.hudPurple[1], M.COLOR.hudPurple[3])
	H.ink(card, 4)
	H.studs(card, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "AJUSTES", W / 2, 42, 48, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)
	Label.box(stage, "Sub", "Personaliza los efectos visuales de la interfaz.", 40, 76, W - 80, 42, 21, 6, WHITE)

	local function optionRow(name: string, y: number, title: string, description: string, action: string, enabled: boolean)
		local row = H.rect(stage, name, 34, y, W - 68, 104, 14, 3, Color3.fromRGB(28, 12, 58))
		H.ink(row, 3)
		Label.box(row, "Title", title, 18, 12, 340, 32, 22, 5, WHITE, Enum.TextXAlignment.Left)
		Label.box(row, "Description", description, 18, 47, 340, 46, 16, 5, WHITE, Enum.TextXAlignment.Left)
		local button = H.button(row, "Toggle", 378, 20, 118, 64, 13, if enabled then M.COLOR.lime else M.COLOR.red, 6, { action = action, lip = 5 })
		local value = H.text(button, "Value", if enabled then "SÍ" else "NO", 59, 31, 26, 8)
		return button, value
	end

	local motionButton, motionValue = optionRow(
		"ReducedMotion",
		132,
		"REDUCIR ANIMACIONES",
		"Desactiva rebotes, giros y movimientos decorativos.",
		"toggleMotion",
		M.PREFERENCES.reducedMotion
	)
	local blurButton, blurValue = optionRow(
		"Blur",
		252,
		"DESENFOQUE DE FONDO",
		"Suaviza el fondo al abrir ventanas. Puedes desactivarlo.",
		"toggleBlur",
		M.PREFERENCES.blurEnabled
	)
	Label.box(stage, "SessionOnly", "Estos ajustes se aplican a esta sesión de juego.", 40, 386, W - 80, 36, 16, 5, WHITE)

	local function paintToggle(button: TextButton, value: TextLabel, enabled: boolean)
		value.Text = if enabled then "SÍ" else "NO"
		button.BackgroundColor3 = if enabled then M.COLOR.lime[3] else M.COLOR.red[3]
		local face = button:FindFirstChild("Face")
		local gradient = if face then face:FindFirstChildOfClass("UIGradient") else nil
		if gradient then
			gradient.Color = ColorSequence.new(if enabled then M.COLOR.lime[1] else M.COLOR.red[1], if enabled then M.COLOR.lime[2] else M.COLOR.red[2])
		end
	end

	M.live(gui, {
		toggleMotion = function()
			M.setReducedMotion(not M.PREFERENCES.reducedMotion)
			paintToggle(motionButton, motionValue, M.PREFERENCES.reducedMotion)
			paintToggle(blurButton, blurValue, M.PREFERENCES.blurEnabled)
		end,
		toggleBlur = function()
			M.setBlurEnabled(not M.PREFERENCES.blurEnabled)
			paintToggle(blurButton, blurValue, M.PREFERENCES.blurEnabled)
		end,
	})
	return gui
end

local settingsGui = buildSettingsWindow()
screens.FolkAjustes = settingsGui

local left = M.hud(pg, {
	name = "FolkHudLeft",
	buttons = {
		{ label = "TIENDA", icon = M.ART.shop, color = M.COLOR.hudShop, opens = "FolkTienda" },
		{ label = "RANGO", icon = M.ART.rebirth, color = M.COLOR.hudPurple, opens = "FolkRango" },
		{ label = "MEJORAS", icon = UiAssets.get("mejoras"), glyph = "upgrade", color = M.COLOR.lime, opens = "FolkMejoras" },
		{ label = "ÍNDICE", icon = UiAssets.get("indice"), glyph = "index", color = M.COLOR.hudBlue, opens = "FolkIndice" },
			{ label = "MOCHILA", icon = UiAssets.get("mochila"), glyph = "backpack", color = M.COLOR.amber, opens = "FolkMochila" },
	},
})
local right = M.hud(pg, {
	name = "FolkHudRight",
	buttons = {
		{ label = "FRUTAS", icon = UiAssets.get("frutas"), glyph = "fruit", color = M.COLOR.orange, opens = "FolkFrutas" },
		{ label = "MODOS", icon = UiAssets.get("modos"), glyph = "modes", color = M.COLOR.purple, opens = "FolkModos" },
		{ label = "PREMIOS", icon = M.ART.gift, color = M.COLOR.amber, opens = "FolkPremios" },
		{ label = "INICIO", icon = UiAssets.get("inicio"), glyph = "home", color = M.COLOR.pink, opens = "FolkInicio" },
		{ label = "AJUSTES", icon = UiAssets.get("ajustes"), glyph = "settings", color = M.COLOR.crimson, opens = "FolkAjustes" },
	},
})
right.Root.AnchorPoint = Vector2.new(1, 0.5)
right.Root.Position = UDim2.new(1, -22, 0.5, 0)
M.hudLive(left, screens)
M.hudLive(right, screens)

-- ---------- Progreso y monedas, en una capa de diseño de 1920 x 1080 ----------
local statsGui = Instance.new("ScreenGui")
statsGui.Name = "FolkStats"
statsGui.ResetOnSpawn = false
statsGui.IgnoreGuiInset = true
statsGui.DisplayOrder = 20
statsGui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
statsGui.Parent = pg

local design = H.new("Frame", { Name = "Diseno", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(1920, 1080) }, statsGui)
local fit = H.new("UIScale", { Name = "Fit" }, design)
local designWidth = 1920
local compactHud = false
local hudCardScale = 1

-- The design keeps a 1080-unit height but adapts its logical width to the actual viewport.
-- This lets the same cards reflow between desktop corners and a central mobile column.
local function refit()
	local camera = workspace.CurrentCamera
	if camera ~= nil then
		local vp = camera.ViewportSize
		-- Fit even short landscape screens; a 0.5 floor made the 1080-unit layer taller than a 390px viewport.
		local scale = math.clamp(vp.Y / 1080, 0.3, 1)
		fit.Scale = scale
		designWidth = vp.X / scale
		design.Size = UDim2.fromOffset(designWidth, 1080)
	end
end
refit()

-- Progreso: arriba a la izquierda, morado con borde negro, como las tarjetas del kit.
local xpCard = H.rect(design, "Progreso", 22, 136, 330, 110, 18, 2)
local xpFit = H.new("UIScale", { Name = "ResponsiveScale" }, xpCard) -- y=136: deja libre la barra de Roblox y la franja de estadísticas
H.grad(xpCard, M.COLOR.hudPurple[1], M.COLOR.hudPurple[3])
H.ink(xpCard, 4)

local levelCircle = H.rect(xpCard, "Nivel", 14, 22, 66, 66, 33, 3, M.COLOR.gold[1])
H.grad(levelCircle, M.COLOR.gold[1], M.COLOR.gold[3])
H.ink(levelCircle, 4)
H.text(levelCircle, "Label", "1", 33, 33, 40, levelCircle.ZIndex + 1)

H.text(xpCard, "Rank", "NOVATO", 96, 30, 32, 4, nil, "left")
local xpTrack = H.rect(xpCard, "Pista", 96, 56, 218, 22, 11, 4)
H.ink(xpTrack, 3)
local xpFill = H.rect(xpTrack, "Relleno", 0, 0, 0, 22, 11, 5, M.COLOR.lime[1])
H.grad(xpFill, M.COLOR.lime[1], M.COLOR.lime[3])
H.text(xpCard, "Xp", "0 / 10 XP", 96, 92, 22, 4, nil, "left")

-- Estadísticas del rango, debajo del raíl izquierdo.
local statsCard = H.rect(design, "Estadisticas", 22, 812, 330, 128, 18, 2)
local statsFit = H.new("UIScale", { Name = "ResponsiveScale" }, statsCard)
H.grad(statsCard, M.COLOR.blue[1], M.COLOR.blue[3])
H.ink(statsCard, 4)
H.text(statsCard, "Luck", "Suerte +0%", 22, 30, 28, 4, nil, "left")
H.text(statsCard, "Gold", "Oro x1", 22, 66, 28, 4, nil, "left")
H.text(statsCard, "Gems", "Gemas x1", 22, 102, 28, 4, nil, "left")

-- Monedas: arriba a la derecha, ámbar con borde negro.
local waveLabel = H.text(design, "Oleada", "", 960, 214, 40, 12)
local walletCard = H.rect(design, "Monedas", 1568, 236, 330, 104, 18, 2)
local walletFit = H.new("UIScale", { Name = "ResponsiveScale" }, walletCard) -- y=236: separada del botón de misión
H.grad(walletCard, M.COLOR.amber[1], M.COLOR.amber[3])
H.ink(walletCard, 4)

-- Si hay imagen para la moneda, la muestra encima de su círculo de respaldo.
local function coinImage(shape: GuiObject, key: string)
	local id = UiAssets.get(key)
	if id == nil then
		local glyphKind = if key == "coin" then "coin" else "gem"
		local palette = if key == "coin" then M.COLOR.gold else M.COLOR.green
		H.glyph(walletCard, "Fallback_" .. key, glyphKind,
			shape.Position.X.Offset + shape.Size.X.Offset / 2,
			shape.Position.Y.Offset + shape.Size.Y.Offset / 2,
			38, palette, 5)
		return
	end
	shape.Visible = false
	local img = Instance.new("ImageLabel")
	img.Name = `Imagen_{key}`
	img.BackgroundTransparency = 1
	img.Image = id
	img.Size = UDim2.fromOffset(shape.Size.X.Offset + 6, shape.Size.Y.Offset + 6)
	img.Position = UDim2.fromOffset(shape.Position.X.Offset - 3, shape.Position.Y.Offset - 3)
	img.ZIndex = 4
	img.Parent = walletCard
end

local goldCoin = H.rect(walletCard, "IconoOro", 16, 14, 42, 42, 21, 3, M.COLOR.gold[1])
H.grad(goldCoin, M.COLOR.gold[1], M.COLOR.gold[3])
H.ink(goldCoin, 3)
H.text(walletCard, "Oro", "0", 72, 35, 34, 4, nil, "left")

local gemCoin = H.rect(walletCard, "IconoGemas", 16, 60, 42, 42, 21, 3, M.COLOR.green[1])
H.grad(gemCoin, M.COLOR.green[1], M.COLOR.green[3])
H.ink(gemCoin, 3)
coinImage(goldCoin, "coin")
coinImage(gemCoin, "gem")
H.text(walletCard, "Gemas", "0", 72, 81, 34, 4, nil, "left")

-- Poción activa: tarjeta abajo a la izquierda con frasco, multiplicador, tiempo y barra que se vacía.
-- El servidor publica PotionKind, PotionMult, PotionEnd y PotionQueue como atributos del jugador.
local boostCard = H.rect(design, "Pocion", 22, 956, 330, 100, 18, 2)
H.grad(boostCard, M.COLOR.lime[1], M.COLOR.lime[3])
H.ink(boostCard, 4)
local boostFit = H.new("UIScale", { Name = "ResponsiveScale" }, boostCard)
local boostPop = H.new("UIScale", { Name = "Pop" }, boostCard)
boostCard.Visible = false

-- frasco dibujado con formas: cuerpo redondo, cuello y tapón
local flaskBody = H.rect(boostCard, "FrascoCuerpo", 18, 44, 48, 48, 24, 5, M.COLOR.purple[1])
H.grad(flaskBody, M.COLOR.purple[1], M.COLOR.purple[3])
H.ink(flaskBody, 3)
local flaskNeck = H.rect(boostCard, "FrascoCuello", 32, 22, 20, 28, 4, 5, WHITE)
H.ink(flaskNeck, 3)
local flaskCap = H.rect(boostCard, "FrascoTapon", 29, 12, 26, 14, 5, 6, Color3.fromRGB(150, 90, 40))
H.ink(flaskCap, 3)
H.rect(flaskBody, "Brillo", 10, 8, 10, 10, 5, 6, WHITE).BackgroundTransparency = 0.35

local boostTitle = H.text(boostCard, "Titulo", "XP x2", 84, 24, 30, 5, nil, "left")
local boostTime = H.text(boostCard, "Tiempo", "0:00", 312, 24, 30, 5, nil, "right")
local boostTrack = H.rect(boostCard, "Pista", 84, 48, 228, 18, 9, 4)
H.ink(boostTrack, 3)
local boostFill = H.rect(boostTrack, "Relleno", 0, 0, 228, 18, 9, 5, M.COLOR.gold[1])
H.grad(boostFill, M.COLOR.gold[1], M.COLOR.gold[3])
H.text(boostCard, "Sub", "Poción de XP", 84, 82, 20, 5, nil, "left")
local boostQueue = H.text(boostCard, "Cola", "", 312, 82, 20, 5, nil, "right")

local function applyResponsiveLayout()
	local camera = workspace.CurrentCamera
	local viewportWidth = if camera then camera.ViewportSize.X else designWidth * fit.Scale
	local railScale = if camera then math.clamp(camera.ViewportSize.Y / 1080, 0.6, 1) else fit.Scale
	local railHalfWidth = 22 + 112 * railScale / math.max(fit.Scale, 0.01)
	local safeCardWidth = math.max(0, designWidth - 2 * railHalfWidth - 16)
	local compact = viewportWidth < 1100 or designWidth < 1500
	compactHud = compact
	-- Use the available corridor width; short landscape screens can grow cards without overflowing the rails.
	hudCardScale = if compact then math.clamp(safeCardWidth / 330, 0.4, 1.6) else 1
	xpFit.Scale = hudCardScale
	walletFit.Scale = hudCardScale
	statsFit.Scale = hudCardScale
	boostFit.Scale = hudCardScale

	if compact then
		local center = designWidth / 2
		-- Keep the top cards in the safe corridor between the two button rails.
		xpCard.AnchorPoint = Vector2.new(0.5, 0)
		xpCard.Position = UDim2.fromOffset(center, 70)
		walletCard.AnchorPoint = Vector2.new(0.5, 0)
		walletCard.Position = UDim2.fromOffset(center, 70 + 110 * hudCardScale + 14)
		waveLabel.AnchorPoint = Vector2.new(0.5, 0)
		waveLabel.Position = UDim2.fromOffset(center, 70 + 214 * hudCardScale + 32)

		-- Stats and active boost sit below the side rails, stacked in the middle.
		statsCard.AnchorPoint = Vector2.new(0.5, 1)
		statsCard.Position = UDim2.new(0.5, 0, 1, -12)
		boostCard.AnchorPoint = Vector2.new(0.5, 1)
		boostCard.Position = UDim2.new(0.5, 0, 1, -(12 + 128 * hudCardScale + 12))
	else
		-- Desktop: cards are pulled inward from the rails to prevent overlap.
		xpCard.AnchorPoint = Vector2.new(0, 0)
		xpCard.Position = UDim2.fromOffset(150, 136)
		walletCard.AnchorPoint = Vector2.new(0, 0)
		walletCard.Position = UDim2.fromOffset(designWidth - 540, 236)
		statsCard.AnchorPoint = Vector2.new(0, 0)
		statsCard.Position = UDim2.fromOffset(150, 812)
		boostCard.AnchorPoint = Vector2.new(0, 0)
		boostCard.Position = UDim2.fromOffset(22, 956)
		waveLabel.AnchorPoint = Vector2.new(0.5, 0.5)
		waveLabel.Position = UDim2.fromOffset(designWidth / 2, 214)
	end
end

local cameraViewportConnection: RBXScriptConnection? = nil
local function bindResponsiveCamera()
	if cameraViewportConnection ~= nil then
		cameraViewportConnection:Disconnect()
		cameraViewportConnection = nil
	end
	local camera = workspace.CurrentCamera
	if camera ~= nil then
		refit()
		applyResponsiveLayout()
		cameraViewportConnection = camera:GetPropertyChangedSignal("ViewportSize"):Connect(function()
			refit()
			applyResponsiveLayout()
		end)
	end
end

bindResponsiveCamera()
workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(bindResponsiveCamera)

local FLASK_COLORS: { [string]: { Color3 } } = {
	xp = M.COLOR.purple,
	gold = M.COLOR.gold,
	gems = M.COLOR.lime,
	luck = M.COLOR.pink,
}

task.spawn(function()
	local peak = 0 -- el mayor tiempo restante visto: la barra se vacía respecto a él
	local shown = false
	while true do
		local kind = tostring(player:GetAttribute("PotionKind") or "")
		local mult = attributeNumber("PotionMult")
		local left = attributeNumber("PotionEnd") - workspace:GetServerTimeNow()
		local active = kind ~= "" and mult > 0 and left > 0
		if active then
			peak = math.max(peak, left)
			boostTitle.Text = string.upper(PotionInfo.effectText(kind, mult))
			local flaskPal = FLASK_COLORS[kind] or M.COLOR.purple
			flaskBody.BackgroundColor3 = flaskPal[1]
			boostTime.Text = string.format("%d:%02d", math.floor(left / 60), math.floor(left % 60))
			boostFill.Size = UDim2.fromOffset(math.floor(math.clamp(left / peak, 0, 1) * 228), 18)
			local queued = attributeNumber("PotionQueue")
			boostQueue.Text = if queued > 0 then `+{queued} en cola` else ""
			if not shown then
				shown = true
				boostCard.Visible = true
				if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
					boostPop.Scale = 1
				else
					boostPop.Scale = 0.6
					TweenService:Create(boostPop, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
				end
			end
		else
			peak = 0
			if shown then
				shown = false
				boostCard.Visible = false
			end
		end
		task.wait(0.25)
	end
end)

local function setText(parent: Instance, name: string, value: string)
	setLabel(parent, name, value)
end

local function floatText(x: number, y: number, value: string, color: Color3)
	if compactHud then
		x = designWidth / 2 - (330 * hudCardScale) / 2 + 18
		y = walletCard.Position.Y.Offset + 34 * hudCardScale
	end
	local name = "Aviso" .. tostring(math.random(1, 1e9))
	H.text(design, name, value, x, y, 46, 12, color, "left")
	local l = design:FindFirstChild(name)
	if l ~= nil and l:IsA("TextLabel") then
		-- Entra con un pequeño rebote de escala y luego sube y se desvanece.
		local drop = design:FindFirstChild(name .. "Drop")
		if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
			-- Keep gain text still; remove it after the same short reading window without movement.
			pop.Scale = 1
			task.delay(1.3, function()
				if l.Parent ~= nil then l:Destroy() end
				if drop ~= nil and drop.Parent ~= nil then drop:Destroy() end
			end)
		else
			pop.Scale = 0.5
			pop.Parent = l
			TweenService:Create(pop, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
			TweenService:Create(l, TweenInfo.new(1.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
				Position = UDim2.fromOffset(x, y - 60),
				TextTransparency = 1,
				TextStrokeTransparency = 1,
			}):Play()
			-- El texto grande trae una sombra hermana ("<nombre>Drop") que también hay que quitar.
			if drop ~= nil and drop:IsA("TextLabel") then
				TweenService:Create(drop, TweenInfo.new(1.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
					Position = UDim2.fromOffset(x, y - 56),
					TextTransparency = 1,
				}):Play()
			end
			task.delay(1.3, function()
				if l.Parent ~= nil then l:Destroy() end
				if drop ~= nil and drop.Parent ~= nil then drop:Destroy() end
			end)
		end
	end
end

-- Cada tarjeta de pase (y el paquete) muestra ACTIVO cuando el jugador ya lo tiene.
local function refreshPassLabels()
	for _, item in Shop.GAMEPASSES do
		local card = shopGui:FindFirstChild(if item.includes ~= nil then "Bundle" else "Pass" .. item.id, true)
		local buy = if card then card:FindFirstChild("Buy") else nil
		local label = if buy then buy:FindFirstChild("Price") else nil
		if label ~= nil and label:IsA("TextLabel") then
			label.Text = if player:GetAttribute("Pase_" .. item.id) == true then "ACTIVO" else "R$ " .. item.price
		end
	end
end
for _, item in Shop.GAMEPASSES do
	player:GetAttributeChangedSignal("Pase_" .. item.id):Connect(refreshPassLabels)
end
refreshPassLabels()

-- Oro y gemas dentro de la tienda, con separador de miles.
local function refreshShopWallet()
	for key, attribute in { WalletGold = "Gold", WalletGems = "Gems" } do
		local chip = shopGui:FindFirstChild(key, true)
		local value = if chip then chip:FindFirstChild("Value") else nil
		if value ~= nil and value:IsA("TextLabel") then
			value.Text = grouped(attributeNumber(attribute))
		end
	end
end

-- ---------- Refresco de datos ----------
local function refreshProgress()
	local level = math.max(1, math.floor(attributeNumber("Level")))
	local xp = attributeNumber("Xp")
	local floorXp = Progression.xpForLevel(level)
	local nextXp = Progression.xpForLevel(level + 1)
	local span = math.max(nextXp - floorXp, 1)
	local fraction = math.clamp((xp - floorXp) / span, 0, 1)

	setLabel(levelCircle, "Label", tostring(level))
	setText(xpCard, "Xp", `{math.floor(xp - floorXp)} / {span} XP`)
	local targetSize = UDim2.fromOffset(math.floor(fraction * 218), 22)
	if M.PREFERENCES.reducedMotion or GuiService.ReducedMotionEnabled then
		xpFill.Size = targetSize
	else
		TweenService:Create(xpFill, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = targetSize }):Play()
	end
end

local function refreshStats()
	local rank = currentRank()
	setText(xpCard, "Rank", rank.name:upper())
	setText(statsCard, "Luck", `Suerte +{math.floor(rank.luck * 100)}%`)
	setText(statsCard, "Gold", `Oro x{rank.goldMult}`)
	setText(statsCard, "Gems", `Gemas x{rank.gemMult}`)
	setText(walletCard, "Oro", compact(attributeNumber("Gold")))
	setText(walletCard, "Gemas", compact(attributeNumber("Gems")))
	refreshShopWallet()
	if rankGui.Enabled then
		refreshRankWindow()
	end
end

player:GetAttributeChangedSignal("Level"):Connect(function()
	refreshProgress()
	refreshStats()
end)
player:GetAttributeChangedSignal("Xp"):Connect(refreshProgress)
player:GetAttributeChangedSignal("Rank"):Connect(refreshStats)
player:GetAttributeChangedSignal("Gold"):Connect(refreshStats)
player:GetAttributeChangedSignal("Gems"):Connect(refreshStats)
refreshProgress()
refreshStats()

-- Respuestas del servidor: ganancias (aviso flotante) y resultado de subir de rango.
local RANK_ERRORS: { [string]: string } = {
	nivel_insuficiente = "Te falta nivel para este rango",
	oro_insuficiente = "Te falta oro para este rango",
	gemas_insuficientes = "Te faltan gemas para este rango",
	rango_maximo = "Ya estás en el rango máximo",
}

if walletFx ~= nil then
	walletFx.OnClientEvent:Connect(function(payload: any)
		if payload.kind == "grant" then
			if payload.gold > 0 then
				floatText(1568, 196, `+{payload.gold} oro`, M.COLOR.gold[1])
			end
			if payload.gems > 0 then
				floatText(1568, 276, `+{payload.gems} gemas`, M.COLOR.lime[1])
			end
		elseif payload.kind == "exchange" then
			if payload.ok then
				floatText(1568, 196, "¡Cambio hecho!", M.COLOR.lime[1])
			else
				showNotice("No se pudo cambiar", EXCHANGE_ERRORS[payload.error] or "Inténtalo de nuevo")
			end
		elseif payload.kind == "potion" then
			if payload.ok then
				floatText(1568, 236, "¡Poción activa!", M.COLOR.gold[1])
				task.spawn(refreshBackpack)
			else
				showNotice("No se pudo usar", POTION_ERRORS[payload.error] or "Inténtalo de nuevo")
			end
		elseif payload.kind == "potion_buy" then
			if payload.ok then
				floatText(1568, 236, "¡Comprado!", M.COLOR.lime[1])
				task.spawn(refreshBackpack)
			else
				showNotice("No se pudo comprar", POTION_ERRORS[payload.error] or "Inténtalo de nuevo")
			end
		elseif payload.kind == "upgrade" then
			if payload.ok then
				floatText(1568, 236, "¡Mejora subida!", M.COLOR.lime[1])
			else
				showNotice("No se pudo mejorar", UPGRADE_ERRORS[payload.error] or "Inténtalo de nuevo")
			end
		elseif payload.kind == "rank" then
			if payload.ok then
				showNotice("¡Nuevo rango!", `Ahora eres {Rewards.rankOrDefault(payload.rank).name}`)
			else
				showNotice("No se pudo subir", RANK_ERRORS[payload.error] or "Inténtalo de nuevo")
			end
			refreshStats()
		end
	end)
end

-- Ventana de modalidades: tarjetas diferenciadas para supervivencia y jefes.
-- La lista y el bloqueo de jefes proceden del servidor; el cliente solo los presenta.
local goToModeRemote = if remotes then remotes:FindFirstChild("GoToMode") :: RemoteEvent? else nil
local bossList = if remotes then remotes:FindFirstChild("BossList") :: RemoteFunction? else nil

local function buildModesWindow(): ScreenGui
	local W, Hh = 880, 640
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkModos"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "modes")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", Hh + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, Hh) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, Hh, 14, 1)
	local win = H.rect(stage, "Window", 0, 0, W, Hh, 14, 1)
	H.ink(win, 4)
	H.studs(win, Vector2.new(50, 46), 0.8, 12, 1)
	-- El título queda dentro del lienzo; el anterior estaba centrado en Y=0 y se cortaba.
	H.text(stage, "Title", "MODALIDADES", W / 2, 43, 46, 8)
	local close = H.button(stage, "Close", W - 42, -26, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)

	local cardW = (W - 90) / 2
	local function modeCard(
		id: string,
		x: number,
		pal: { Color3 },
		heading: string,
		glyph: string,
		tag: string,
		body: string,
		offer: string,
		buttonText: string
	): (TextLabel, TextLabel)
		local card = H.rect(stage, id, x, 110, cardW, 470, 16, 2)
		H.grad(card, pal[1], pal[3])
		H.ink(card, 4)
		H.text(card, "Titulo", heading, cardW / 2, 38, 38, 5)

		-- Emblema vectorial grande: no depende de imágenes externas ni de IDs de Creator Store.
		local emblem = H.rect(card, "Emblem", cardW / 2 - 62, 82, 124, 124, 62, 3, Color3.fromRGB(20, 10, 35))
		emblem.BackgroundTransparency = 0.16
		H.ink(emblem, 3, WHITE)
		H.glyph(emblem, "Glyph", glyph, 62, 62, 86, pal, 6)

		local ribbon = H.rect(card, "Tag", cardW / 2 - 158, 220, 316, 34, 14, 4, Color3.fromRGB(12, 8, 24))
		ribbon.BackgroundTransparency = 0.12
		H.ink(ribbon, 2, pal[1])
		H.text(ribbon, "Label", tag, 158, 17, 16, 6, WHITE)

		local bodyLabel = Label.box(card, "Body", body, 24, 263, cardW - 48, 108, 19, 5, WHITE)
		local statusLabel = H.text(card, "Status", "", cardW / 2, 381, 17, 6, WHITE)
		local btn = H.button(card, "Ir", (cardW - 320) / 2, 398, 320, 60, 16, pal, 5, { action = "go", offer = offer, lip = 5 })
		H.text(btn, "Label", buttonText, 160, 30, 25, btn.ZIndex + 1)
		return bodyLabel :: TextLabel, statusLabel :: TextLabel
	end

	local waveBody = table.concat({
		"Resiste 20 oleadas de enemigos cada vez más fuertes.",
		"Entra por el portal verde y elige la dificultad en la arena.",
	}, "\n")
	local _, waveStatus = modeCard(
		"Oleadas",
		30,
		M.COLOR.lime,
		"OLEADAS",
		"waves",
		"SUPERVIVENCIA · 20 OLEADAS",
		waveBody,
		"wave",
		"IR A OLEADAS"
	)
	waveStatus.Text = "HASTA 4 JUGADORES · SIN REQUISITO"

	local _, bossStatus = modeCard(
		"Jefes",
		60 + cardW,
		M.COLOR.red,
		"JEFES",
		"boss",
		"RETO DE JEFES · GRUPO DE 4",
		"Consultando los jefes disponibles...",
		"boss",
		"IR A JEFES"
	)
	bossStatus.Text = "CARGANDO LISTA..."

	M.live(gui, {
		go = function(offer: any)
			if goToModeRemote == nil then
				showNotice("Modalidad no disponible", "El servidor todavía no ha publicado la entrada de esta modalidad.")
				return
			end
			goToModeRemote:FireServer({ mode = tostring(offer) })
			-- La entrada la resuelve el servidor; cerrar el panel deja visible la arena y los avisos.
			M.show(gui, false)
		end,
	})
	return gui
end

local modesGui = buildModesWindow()
screens.FolkModos = modesGui
local refreshModesWindow: () -> ()
local bossRefreshInFlight = false
local bossRefreshQueued = false

refreshModesWindow = function()
	if not modesGui.Enabled then
		return
	end
	if bossRefreshInFlight then
		bossRefreshQueued = true
		return
	end

	bossRefreshInFlight = true
	repeat
		bossRefreshQueued = false
		local okList, list = false, nil
		if bossList ~= nil then
			local remote = bossList :: RemoteFunction
			okList, list = pcall(function()
				return remote:InvokeServer()
			end)
		end

		if modesGui.Enabled then
			local currentLevel = math.max(1, math.floor(attributeNumber("Level")))
			local bossCard = modesGui:FindFirstChild("Jefes", true)
			local body = if bossCard then bossCard:FindFirstChild("Body") else nil
			local status = if bossCard then bossCard:FindFirstChild("Status") else nil
			local rows: { { name: string, minLevel: number, locked: boolean } } = {}
			if okList and type(list) == "table" then
				for _, boss in list do
					if type(boss) == "table" then
						local name = if type(boss.name) == "string" then boss.name elseif type(boss.id) == "string" then boss.id else "Jefe"
						local minLevel = math.max(1, math.floor(tonumber(boss.minLevel) or 1))
						local locked = boss.locked == true or currentLevel < minLevel
						table.insert(rows, { name = name, minLevel = minLevel, locked = locked })
					end
				end
				table.sort(rows, function(a, b)
					if a.minLevel ~= b.minLevel then
						return a.minLevel < b.minLevel
					end
					return a.name < b.name
				end)
			end

			if body ~= nil and body:IsA("TextLabel") then
				if not okList then
					body.Text = "No se pudo consultar la lista. Vuelve a abrir esta pantalla para intentarlo de nuevo."
				elseif #rows == 0 then
					body.Text = "No hay jefes configurados en este momento."
				else
					local lines = {}
					for _, boss in rows do
						local state = if boss.locked then "bloqueado" else "disponible"
						local levelText = if boss.locked then " · nivel " .. tostring(boss.minLevel) else ""
						table.insert(lines, boss.name .. " · " .. state .. levelText)
					end
					body.Text = table.concat(lines, "\n")
				end
			end

			if status ~= nil and status:IsA("TextLabel") then
				local unlocked = 0
				for _, boss in rows do
					if not boss.locked then unlocked += 1 end
				end
				if not okList then
					status.Text = "NO SE PUDO CARGAR LA LISTA"
					status.TextColor3 = M.COLOR.amber[1]
				elseif #rows == 0 then
					status.Text = "SIN JEFES CONFIGURADOS"
					status.TextColor3 = WHITE
				else
					status.Text = string.format("%d/%d DISPONIBLES · NIVEL %d", unlocked, #rows, currentLevel)
					status.TextColor3 = if unlocked > 0 then M.COLOR.lime[1] else M.COLOR.amber[1]
				end
			end
		end
	until not bossRefreshQueued or not modesGui.Enabled
	bossRefreshInFlight = false
end

modesGui:GetPropertyChangedSignal("Enabled"):Connect(function()
	if modesGui.Enabled then
		task.spawn(refreshModesWindow)
	end
end)
player:GetAttributeChangedSignal("Level"):Connect(function()
	if modesGui.Enabled then
		task.spawn(refreshModesWindow)
	end
end)

-- Oleadas y jefes comparten el canal WaveFx. Los mensajes de jefe llevan el campo "boss".
local WAVE_ERRORS: { [string]: string } = {
	ya_estas_dentro = "Ya estás dentro de la arena",
	arena_llena = "La arena está llena (4 jugadores)",
	faltan_plantillas = "La arena todavía no está lista",
	jefe_desconocido = "Ese jefe no existe",
	dificultad_invalida = "Esa dificultad no existe",
	nivel_insuficiente = "Te falta nivel para este jefe",
	otro_jefe_en_curso = "Ya hay otro jefe en curso",
	partida_llena = "La sala está llena (4 jugadores)",
	en_partida = "Sal de la partida actual antes de ir a otra modalidad",
}
local waveFx = if remotes then remotes:FindFirstChild("WaveFx") :: RemoteEvent? else nil
-- Marcador de la partida: oleada, si es de jefe y cuántos mobs quedan vivos.
local waveState = { wave = 0, total = 20, boss = false, alive = nil :: number? }
local function renderWave()
	if waveState.wave == 0 then
		waveLabel.Text = ""
		return
	end
	local text = `Oleada {waveState.wave} / {waveState.total}`
	if waveState.boss then
		text ..= "  ·  JEFE"
	end
	if waveState.alive ~= nil then
		text ..= `  ·  Quedan {waveState.alive}`
	end
	waveLabel.Text = text
end
local function clearWave()
	waveState.wave = 0
	waveState.alive = nil
	renderWave()
end

if waveFx ~= nil then
	waveFx.OnClientEvent:Connect(function(payload: any)
		if payload.kind == "wave" then
			waveState.wave = payload.wave
			waveState.total = payload.total
			waveState.boss = payload.boss == true
			renderWave()
		elseif payload.kind == "alive" then
			waveState.alive = payload.alive
			renderWave()
		elseif payload.kind == "end" and payload.boss ~= nil then
			-- Fin de una sala de jefes.
			clearWave()
			if payload.result == "victoria" then
				showNotice("¡Jefe derrotado!", "Recompensa de jefe entregada.")
			elseif payload.result == "derrota" then
				showNotice("Derrota", "Nadie quedó en la sala. El jefe sigue vivo.")
			elseif payload.result == "salida" then
				showNotice("Has salido", "Vuelves a la entrada de jefes.")
			else
				showNotice("Partida cancelada", "Hubo un problema con la sala de jefes.")
			end
			task.spawn(refreshModesWindow)
		elseif payload.kind == "end" then
			clearWave()
			if payload.result == "victoria" then
				showNotice("¡Oleadas superadas!", "Has superado las 20 oleadas.")
			elseif payload.result == "derrota" then
				showNotice("Derrota", `No queda nadie en la arena. Llegaste a la oleada {payload.wave}.`)
			elseif payload.result == "salida" then
				showNotice("Has salido", "Vuelves a la plaza.")
			else
				showNotice("Partida cancelada", "Hubo un problema con las oleadas.")
			end
		elseif payload.kind == "wave_error" then
			showNotice("No se pudo entrar", WAVE_ERRORS[payload.error] or "Inténtalo de nuevo")
		end
	end)
end



-- Índice como lanzador: cada tarjeta abre una ventana real ya registrada en screens.
local function buildIndexWindow(): ScreenGui
	local W, HEIGHT = 760, 620
	local gui = Instance.new("ScreenGui")
	gui.Name = "FolkIndice"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 40
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false
	gui:SetAttribute("FolkStud", "index")
	gui:SetAttribute("NeedW", W + 64)
	gui:SetAttribute("NeedH", HEIGHT + 90)
	gui.Parent = pg

	local root = H.new("Frame", { Name = "Root", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, HEIGHT) }, gui)
	H.new("UIScale", { Name = "Fit" }, root)
	local stage = H.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1) }, root)
	H.new("UIScale", { Name = "Pop" }, stage)

	H.shadow(stage, "Sombra", 0, 6, W, HEIGHT, 16, 1)
	local window = H.rect(stage, "Window", 0, 0, W, HEIGHT, 16, 2)
	H.grad(window, M.COLOR.hudBlue[1], M.COLOR.hudBlue[3])
	H.ink(window, 4)
	H.studs(window, Vector2.new(50, 46), 0.82, 14, 2)
	H.text(stage, "Title", "ÍNDICE", W / 2, 42, 48, 7)
	local close = H.button(stage, "Close", W - 42, -24, 66, 70, 12, M.COLOR.red, 9, { plain = true, action = "close" })
	H.text(close, "X", "X", 33, 32, 56, 10)
	Label.box(stage, "Sub", "Acceso directo a las pantallas del juego.", 40, 78, W - 80, 36, 20, 6, WHITE)

	local entries: { IndexEntry } = {
		{ label = "INICIO", target = "FolkInicio", glyph = "home", color = M.COLOR.pink },
		{ label = "TIENDA", target = "FolkTienda", icon = M.ART.shop, color = M.COLOR.hudShop },
		{ label = "RANGOS", target = "FolkRangos", icon = M.ART.rebirth, color = M.COLOR.hudPurple },
		{ label = "MEJORAS", target = "FolkMejoras", glyph = "upgrade", color = M.COLOR.lime },
		{ label = "MOCHILA", target = "FolkMochila", glyph = "backpack", color = M.COLOR.amber },
		{ label = "HABILIDADES", target = "FolkFrutas", glyph = "fruit", color = M.COLOR.orange },
		{ label = "MODOS", target = "FolkModos", glyph = "modes", color = M.COLOR.purple },
		{ label = "PREMIOS", target = "FolkPremios", icon = M.ART.gift, color = M.COLOR.amber },
		{ label = "AJUSTES", target = "FolkAjustes", glyph = "settings", color = M.COLOR.crimson },
	}

	for index, entry in entries do
		if screens[entry.target] ~= nil then
			local col = (index - 1) % 3
			local row = math.floor((index - 1) / 3)
			local x = 30 + col * 236
			local y = 132 + row * 130
			local button = H.button(stage, "Open_" .. entry.target, x, y, 220, 112, 14, entry.color, 5, { action = "openEntry", offer = entry.target, lip = 5 })
			if entry.icon then
				H.art(button, "Icon", entry.icon, 110, 42, 62, button.ZIndex + 1)
			elseif entry.glyph then
				H.glyph(button, "Icon", entry.glyph, 110, 42, 54, entry.color, button.ZIndex + 1)
			end
			H.text(button, "Label", entry.label, 110, 86, 19, button.ZIndex + 2)
		end
	end

	Label.box(stage, "Hint", "Las tarjetas abren las mismas ventanas que los botones laterales.", 40, 542, W - 80, 38, 16, 5, WHITE)
	M.live(gui, {
		openEntry = function(targetName: any)
			local target = screens[tostring(targetName)]
			if target ~= nil and target ~= gui then
				M.show(gui, false)
				M.show(target, true)
			end
		end,
	})
	return gui
end

screens.FolkIndice = buildIndexWindow()

print("[FolkHud] lista")
