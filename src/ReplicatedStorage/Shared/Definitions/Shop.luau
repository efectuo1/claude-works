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

export type GamePass = {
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
