--!strict
--[[
	Laboratorio de UI v3 (mapa vacío). Reproduce la disposición del HUD real (FolkHud):
	raíl izquierdo: TIENDA, RANGO, MEJORAS, ÍNDICE, MOCHILA
	raíl derecho:  FRUTAS, MODOS, PREMIOS, INICIO, AJUSTES
	Los datos son de prueba y no tocan el progreso real.
	Uso: rojo serve ui_lab/ui_lab_v3.project.json (o abre ui_lab/UI_Lab_v3.rbxlx y pulsa Play).
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FolkStudUI = require(ReplicatedStorage:WaitForChild("FolkStudUI"))
local COLOR, ART = FolkStudUI.COLOR, FolkStudUI.ART
local pg = Players.LocalPlayer:WaitForChild("PlayerGui")

-- Helpers para las ventanas de lista ------------------------------------------

local function questWindow(name: string, title: string, icon: any, sections: { any })
	return FolkStudUI.quests(pg, { name = name, title = title, icon = icon, sections = sections })
end

local function itemWindow(name: string, title: string, icon: any, sections: { any }, slots: string?)
	return FolkStudUI.backpack(pg, { name = name, title = title, icon = icon, slots = slots, sections = sections })
end

-- Ventanas ---------------------------------------------------------------------

local shop = FolkStudUI.shop(pg, {
	name = "FolkTienda",
	title = "Tienda",
	icon = ART.shop,
	wallet = true,
	noGift = true,
	labels = { bundles = "PACK", passes = "PASES", potions = "POCIONES", trades = "CAMBIO" },
	bundle = {
		id = "pack", title = "Pack del Capitán", price = 1099, old = 1996, off = "-45%", glyph = "crown",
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

local rango = questWindow("FolkRango", "Rango", ART.rebirth, {
	{ name = "Actual", icon = ART.rebirth, color = COLOR.hudPurple, quests = {
		{ id = "r1", title = "Rango 3 · Marino", desc = "Multiplicador de oro x1.5", have = 1, need = 1, state = "done", reward = "Rango", rewardIcon = ART.rebirth, color = COLOR.hudPurple },
		{ id = "r2", title = "Siguiente rango", desc = "Derrota 500 enemigos para subir", have = 320, need = 500, reward = "x2 oro", rewardIcon = ART.star, color = COLOR.purple, hero = true },
	} },
})

local mejoras = questWindow("FolkMejoras", "Mejoras", ART.star, {
	{ name = "Potenciadores", icon = ART.star, color = COLOR.lime, quests = {
		{ id = "m1", title = "Fuerza", desc = "Más daño en todas las habilidades", have = 4, need = 10, reward = "1000 oro", rewardIcon = ART.star, color = COLOR.lime },
		{ id = "m2", title = "Velocidad", desc = "Recarga más rápida", have = 2, need = 10, reward = "600 oro", rewardIcon = ART.star, color = COLOR.blue },
	} },
})

local indice = FolkStudUI.index(pg, {
	name = "FolkIndice",
	title = "Índice",
	icon = ART.star,
	sections = {
		{ name = "Islas", icon = ART.star, color = COLOR.green, reward = "50 gemas", rewardArt = ART.gift, items = {
			{ id = "i1", name = "Hub", rarity = "Rare", art = ART.star, found = true },
			{ id = "i2", name = "Arabesta", rarity = "Epic", art = ART.star, found = true },
			{ id = "i3", name = "Skypeia", rarity = "Legendary", art = ART.star, found = false },
			{ id = "i4", name = "Marinefort", rarity = "Mythic", art = ART.star, found = false },
		} },
	},
})
FolkStudUI.setFound(indice, "i1", true)
FolkStudUI.setFound(indice, "i2", true)

local mochila = itemWindow("FolkMochila", "Mochila", ART.star, {
	{ name = "Frutas", icon = ART.star, color = COLOR.purple, items = {
		{ id = "f1", name = "Fuego", rarity = "Epic", art = ART.star, equipped = true, desc = "Fruta del fuego", stats = { { "Daño", "+12%" } }, use = "EQUIPADA" },
		{ id = "f2", name = "Hielo", rarity = "Rare", art = ART.star, desc = "Ralentiza enemigos", stats = { { "Daño", "+6%" } }, use = "EQUIPAR" },
	} },
	{ name = "Armas", icon = ART.sword.id, color = COLOR.blue, items = {
		{ id = "w1", name = "Espada corta", rarity = "Rare", art = ART.sword, desc = "Un filo sencillo", stats = { { "Daño", "+4" } }, use = "EQUIPAR" },
		{ id = "w2", name = "Katana", rarity = "Mythic", art = ART.sword, desc = "Filo de otra era", stats = { { "Daño", "+30" } }, use = "EQUIPAR" },
	} },
}, "12/40")
FolkStudUI.equipItem(mochila, "f1")

local frutas = itemWindow("FolkFrutas", "Habilidades", ART.star, {
	{ name = "Puño de Magma", icon = ART.sword.id, color = COLOR.orange, items = {
		{ id = "h1", name = "Puño de Magma", rarity = "Rare", art = ART.sword, desc = "Golpe cuerpo a cuerpo · tecla 1", stats = { { "Daño", "18" } }, use = "EQUIPAR" },
		{ id = "h2", name = "Tormenta de Ceniza", rarity = "Epic", art = ART.star, desc = "Daño en área · tecla 2", stats = { { "Daño", "12" } }, use = "EQUIPAR" },
	} },
})

local modos = questWindow("FolkModos", "Modos", ART.star, {
	{ name = "Oleadas", icon = ART.sword.id, color = COLOR.purple, quests = {
		{ id = "o1", title = "Oleadas", desc = "Sobrevive a las oleadas de zombis", have = 0, need = 1, state = "go", reward = "Oro", rewardIcon = ART.star, color = COLOR.purple },
	} },
	{ name = "Dungeon", icon = ART.star, color = COLOR.red, quests = {
		{ id = "d1", title = "Dungeon", desc = "Próximamente: una nueva modalidad", have = 0, need = 1, state = "go", reward = "Gemas", rewardIcon = ART.gift, color = COLOR.red },
	} },
})

local premios = questWindow("FolkPremios", "Premios", ART.gift, {
	{ name = "Diarios", icon = ART.gift, color = COLOR.amber, quests = {
		{ id = "p1", title = "Conexión diaria", desc = "Vuelve cada día", have = 1, need = 1, state = "ready", reward = "100 oro", rewardIcon = ART.star, color = COLOR.amber, hero = true },
		{ id = "p2", title = "Primera caza", desc = "Consigue tu primer drop", have = 1, need = 1, state = "done", reward = "1 gema", rewardIcon = ART.gift, color = COLOR.amber },
	} },
})

local inicio = questWindow("FolkInicio", "Inicio", ART.star, {
	{ name = "Primeros pasos", icon = ART.star, color = COLOR.pink, quests = {
		{ id = "s1", title = "1. Acércate a un zombi", desc = "Golpea con la tecla 1", have = 1, need = 1, state = "done", reward = "Oro", rewardIcon = ART.star, color = COLOR.pink },
		{ id = "s2", title = "2. Abre la tienda", desc = "Pulsa TIENDA en el raíl izquierdo", have = 0, need = 1, state = "go", reward = "Gemas", rewardIcon = ART.gift, color = COLOR.pink },
	} },
})

local ajustes = FolkStudUI.settings(pg, {
	name = "FolkAjustes",
	title = "Ajustes",
	icon = ART.star,
	sections = {
		{ name = "Pantalla", icon = ART.star, color = COLOR.blue, rows = {
			{ id = "motion", title = "Reducir animaciones", desc = "Quita rebotes y transiciones", kind = "toggle", value = false, icon = ART.star, color = COLOR.blue },
			{ id = "blur", title = "Desenfoque de fondo", desc = "Oscurece el mundo al abrir una ventana", kind = "toggle", value = true, icon = ART.star, color = COLOR.purple },
		} },
	},
})

local screens: { [string]: Instance } = {
	FolkTienda = shop, FolkRango = rango, FolkMejoras = mejoras, FolkIndice = indice, FolkMochila = mochila,
	FolkFrutas = frutas, FolkModos = modos, FolkPremios = premios, FolkInicio = inicio, FolkAjustes = ajustes,
}
for _, g in pairs(screens) do (g :: any).Enabled = false end

-- Raíles, igual que FolkHud -----------------------------------------------------

local left = FolkStudUI.hud(pg, {
	name = "FolkHudLeft",
	buttons = {
		{ label = "TIENDA", icon = ART.shop, color = COLOR.hudShop, opens = "FolkTienda" },
		{ label = "RANGO", icon = ART.rebirth, color = COLOR.hudPurple, opens = "FolkRango" },
		{ label = "MEJORAS", glyph = "upgrade", color = COLOR.lime, opens = "FolkMejoras" },
		{ label = "ÍNDICE", glyph = "index", color = COLOR.hudBlue, opens = "FolkIndice" },
		{ label = "MOCHILA", glyph = "backpack", color = COLOR.amber, opens = "FolkMochila" },
	},
})

local right = FolkStudUI.hud(pg, {
	name = "FolkHudRight",
	buttons = {
		{ label = "FRUTAS", glyph = "fruit", color = COLOR.orange, opens = "FolkFrutas" },
		{ label = "MODOS", glyph = "modes", color = COLOR.purple, opens = "FolkModos" },
		{ label = "PREMIOS", icon = ART.gift, color = COLOR.amber, opens = "FolkPremios" },
		{ label = "INICIO", glyph = "home", color = COLOR.pink, opens = "FolkInicio" },
		{ label = "AJUSTES", glyph = "settings", color = COLOR.crimson, opens = "FolkAjustes" },
	},
})
right.Root.AnchorPoint = Vector2.new(1, 0.5)
right.Root.Position = UDim2.new(1, -22, 0.5, 0)

FolkStudUI.hudLive(left, screens)
FolkStudUI.hudLive(right, screens)

-- Acciones de prueba -------------------------------------------------------------

FolkStudUI.live(shop, {
	buy = function(offer: any) print("[UiLabV3] comprar pase", offer) end,
	buyPotion = function(offer: any) print("[UiLabV3] comprar poción", offer) end,
	exchange = function(offer: any) print("[UiLabV3] cambio", offer) end,
})

for _, w in ipairs({ rango, mejoras, modos, premios, inicio }) do
	FolkStudUI.live(w, {
		claim = function(id: any)
			print("[UiLabV3] reclamar", id)
			FolkStudUI.setQuest(w, tostring(id), nil, nil, "done")
		end,
		go = function(id: any) print("[UiLabV3] ir a", id) end,
	})
end

FolkStudUI.live(mochila, { pick = function(id: any) print("[UiLabV3] ver objeto", id) end })
FolkStudUI.live(frutas, { pick = function(id: any) print("[UiLabV3] ver habilidad", id) end })

local settingsState: { [string]: boolean } = { motion = false, blur = true }
FolkStudUI.live(ajustes, {
	toggle = function(id: any)
		local key = tostring(id)
		settingsState[key] = not settingsState[key]
		local on = settingsState[key]
		FolkStudUI.setSetting(ajustes, key, on)
		if key == "motion" then FolkStudUI.setReducedMotion(on) end
		if key == "blur" then FolkStudUI.setBlurEnabled(on) end
	end,
})
