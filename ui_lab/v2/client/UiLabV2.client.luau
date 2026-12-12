--!strict
--[[
	Laboratorio de UI v2 (mapa vacío).
	Un dock de navegación abre todas las ventanas del kit FolkStudUI conectadas entre sí:
	Tienda, Misiones, Mochila, Índice y Ajustes. Los datos son de prueba y no tocan el progreso real.
	Uso: rojo serve ui_lab/ui_lab_v2.project.json  (o construye el .rbxlx y pulsa Play en Studio).
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FolkStudUI = require(ReplicatedStorage:WaitForChild("FolkStudUI"))
local COLOR, ART = FolkStudUI.COLOR, FolkStudUI.ART
local pg = Players.LocalPlayer:WaitForChild("PlayerGui")

-- Ventanas -------------------------------------------------------------------

local shop = FolkStudUI.shop(pg, {
	name = "UiLabTienda",
	title = "Tienda",
	icon = ART.star,
	wallet = true,
	noGift = true,
	labels = { bundles = "PACK", passes = "PASES", potions = "POCIONES", trades = "CAMBIO" },
	bundle = {
		id = "pack",
		title = "Pack de prueba",
		price = 1099,
		old = 1996,
		off = "-45%",
		glyph = "crown",
		show = { { glyph = "coin", color = COLOR.gold }, { glyph = "gem", color = COLOR.green } },
		lines = { { "Dos pases juntos", Color3.new(1, 1, 1) }, { "Tuyos para siempre", Color3.new(1, 1, 1) } },
	},
	passes = {
		{ id = "a", title = "Oro x2", desc = "Doble oro de todos los mobs", price = 399, glyph = "coin", color = COLOR.gold, tag = "MÁS VENDIDO" },
		{ id = "b", title = "Gemas x2", desc = "Doble probabilidad de gemas", price = 499, glyph = "gem", color = COLOR.green },
	},
	potions = {
		{ id = "p1", title = "XP x2 · 10 MIN", desc = "Multiplica tu XP x2 durante 10 minutos", priceText = "20 gemas", action = "noop", glyph = "potion", color = COLOR.purple },
	},
	trades = {
		{ id = "t1", title = "Oro a gemas", rate = "100 oro = 1 gema", glyph = "gem", color = COLOR.gold, direction = "goldToGems" },
		{ id = "t2", title = "Gemas a oro", rate = "1 gema = 100 oro", glyph = "coin", color = COLOR.green, direction = "gemsToGold" },
	},
})

local quests = FolkStudUI.quests(pg, {
	name = "UiLabMisiones",
	title = "Misiones",
	icon = ART.quest,
	sections = {
		{
			name = "Diarias",
			icon = ART.quest,
			color = COLOR.lime,
			quests = {
				{ id = "q1", title = "Derrota 50 enemigos", desc = "Vence zombis en cualquier modo", icon = ART.sword, have = 32, need = 50, reward = "500 oro", rewardIcon = ART.star, color = COLOR.blue },
				{ id = "q2", title = "Primera caza", desc = "Consigue tu primer drop", have = 1, need = 1, state = "ready", reward = "1 gema", rewardIcon = ART.gift, hero = true },
				{ id = "q3", title = "Gira la ruleta", desc = "Usa la ruleta una vez", have = 0, need = 1, state = "go", reward = "200 oro", color = COLOR.purple },
			},
		},
		{
			name = "Semanales",
			icon = ART.star,
			color = COLOR.pink,
			timer = "3D 04H",
			quests = {
				{ id = "w1", title = "Completa 5 oleadas", desc = "Sobrevive hasta el final de cada oleada", have = 2, need = 5, reward = "2 gemas", rewardIcon = ART.gift, color = COLOR.pink },
				{ id = "w2", title = "Sube de rango", desc = "Alcanza el siguiente rango", have = 0, need = 1, state = "go", reward = "1000 oro", color = COLOR.gold },
			},
		},
	},
})

local backpack = FolkStudUI.backpack(pg, {
	name = "UiLabMochila",
	title = "Mochila",
	icon = ART.star,
	slots = "12/40",
	sections = {
		{
			name = "Frutas",
			icon = ART.star,
			color = COLOR.purple,
			items = {
				{ id = "f1", name = "Fuego", rarity = "Epic", art = ART.star, equipped = true, desc = "Fruta del fuego", stats = { { "Daño", "+12%" } }, use = "EQUIPADA" },
				{ id = "f2", name = "Hielo", rarity = "Rare", art = ART.star, desc = "Ralentiza a los enemigos", stats = { { "Daño", "+6%" } }, use = "EQUIPAR" },
				{ id = "f3", name = "Luz", rarity = "Legendary", art = ART.star, desc = "Rayo de luz", stats = { { "Daño", "+20%" } }, use = "EQUIPAR" },
			},
		},
		{
			name = "Armas",
			icon = ART.sword.id,
			color = COLOR.blue,
			items = {
				{ id = "w1", name = "Espada corta", rarity = "Rare", art = ART.sword, desc = "Un filo sencillo", stats = { { "Daño", "+4" } }, use = "EQUIPAR" },
				{ id = "w2", name = "Katana", rarity = "Mythic", art = ART.sword, desc = "Filo de otra era", stats = { { "Daño", "+30" } }, use = "EQUIPAR" },
			},
		},
	},
})
FolkStudUI.equipItem(backpack, "f1")

local index = FolkStudUI.index(pg, {
	name = "UiLabIndice",
	title = "Índice",
	icon = ART.star,
	sections = {
		{
			name = "Islas",
			icon = ART.star,
			color = COLOR.green,
			reward = "50 gemas",
			rewardArt = ART.gift,
			items = {
				{ id = "i1", name = "Hub", rarity = "Rare", art = ART.star, found = true },
				{ id = "i2", name = "Arabesta", rarity = "Epic", art = ART.star, found = true },
				{ id = "i3", name = "Skypeia", rarity = "Legendary", art = ART.star, found = false },
				{ id = "i4", name = "Marinefort", rarity = "Mythic", art = ART.star, found = false },
			},
		},
	},
})
for _, id in ipairs({ "i1", "i2" }) do FolkStudUI.setFound(index, id, true) end

local settingsState = { motion = false, blur = true }
local settings = FolkStudUI.settings(pg, {
	name = "UiLabAjustes",
	title = "Ajustes",
	icon = ART.star,
	sections = {
		{
			name = "Pantalla",
			icon = ART.star,
			color = COLOR.blue,
			rows = {
				{ id = "motion", title = "Reducir animaciones", desc = "Quita rebotes y transiciones", kind = "toggle", value = false, icon = ART.star, color = COLOR.blue },
				{ id = "blur", title = "Desenfoque de fondo", desc = "Oscurece el mundo al abrir una ventana", kind = "toggle", value = true, icon = ART.star, color = COLOR.purple },
			},
		},
	},
})

local screens: { [string]: Instance } = {
	FolkShop = shop,
	FolkQuests = quests,
	FolkBackpack = backpack,
	FolkIndex = index,
	FolkSettings = settings,
}
for _, g in pairs(screens) do (g :: any).Enabled = false end

-- Dock de navegación ---------------------------------------------------------

local hud = FolkStudUI.hud(pg, {
	name = "UiLabHud",
	buttons = {
		{ label = "Tienda", opens = "FolkShop", color = COLOR.hudShop, glyph = "coin", tag = "NUEVO" },
		{ label = "Misiones", opens = "FolkQuests", color = COLOR.hudPurple, glyph = "crown" },
		{ label = "Mochila", opens = "FolkBackpack", color = COLOR.hudBlue, glyph = "potion" },
		{ label = "Índice", opens = "FolkIndex", color = COLOR.hudBlue, glyph = "gem" },
		{ label = "Ajustes", opens = "FolkSettings", color = COLOR.hudPurple, glyph = "gem" },
	},
})
FolkStudUI.hudLive(hud, screens)

-- Acciones de prueba ---------------------------------------------------------

FolkStudUI.live(shop, {
	buy = function(offer: any) print("[UiLabV2] comprar pase", offer) end,
	buyPotion = function(offer: any) print("[UiLabV2] comprar poción", offer) end,
	exchange = function(offer: any) print("[UiLabV2] cambio", offer) end,
})

FolkStudUI.live(quests, {
	claim = function(id: any)
		print("[UiLabV2] reclamar", id)
		FolkStudUI.setQuest(quests, tostring(id), nil, nil, "done")
	end,
	go = function(id: any) print("[UiLabV2] ir a misión", id) end,
})

FolkStudUI.live(backpack, {
	pick = function(id: any) print("[UiLabV2] ver objeto", id) end,
})

FolkStudUI.live(settings, {
	toggle = function(id: any)
		local key = tostring(id)
		settingsState[key] = not settingsState[key]
		local on = settingsState[key]
		FolkStudUI.setSetting(settings, key, on)
		if key == "motion" then FolkStudUI.setReducedMotion(on) end
		if key == "blur" then FolkStudUI.setBlurEnabled(on) end
	end,
})
