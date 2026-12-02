--!strict
--[[
	Laboratorio de UI. Mapa vacío (solo suelo) para probar el kit FolkStudUI sin el mundo del juego.
	Uso: rojo serve ui_lab/ui_lab.project.json, luego Play en Studio. Pulsa TIENDA para abrir la ventana.
	Datos de ejemplo: los precios y pases de aquí no son los reales (esos viven en Shared/Definitions).
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FolkStudUI = require(ReplicatedStorage:WaitForChild("FolkStudUI"))
local player = Players.LocalPlayer
local pg = player:WaitForChild("PlayerGui")

-- Botón de prueba para abrir la tienda.
local launcher = Instance.new("ScreenGui")
launcher.Name = "UiLabLauncher"
launcher.ResetOnSpawn = false
launcher.Parent = pg

local open = Instance.new("TextButton")
open.Name = "AbrirTienda"
open.AnchorPoint = Vector2.new(0, 1)
open.Position = UDim2.fromScale(0.02, 0.96)
open.Size = UDim2.fromOffset(180, 56)
open.BackgroundColor3 = Color3.fromRGB(120, 230, 60)
open.TextColor3 = Color3.fromRGB(255, 255, 255)
open.Font = Enum.Font.GothamBlack
open.TextScaled = true
open.Text = "TIENDA"
open.Parent = launcher

local shop = FolkStudUI.shop(pg, {
	name = "UiLabTienda",
	title = "Tienda",
	icon = FolkStudUI.ART.star,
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
		show = { { glyph = "coin", color = FolkStudUI.COLOR.gold }, { glyph = "gem", color = FolkStudUI.COLOR.green } },
		lines = { { "Dos pases juntos", Color3.new(1, 1, 1) }, { "Tuyos para siempre", Color3.new(1, 1, 1) } },
	},
	passes = {
		{ id = "a", title = "Oro x2", desc = "Doble oro de todos los mobs", price = 399, glyph = "coin", color = FolkStudUI.COLOR.gold, tag = "MÁS VENDIDO" },
		{ id = "b", title = "Gemas x2", desc = "Doble probabilidad de gemas", price = 499, glyph = "gem", color = FolkStudUI.COLOR.green },
	},
	potions = {
		{ id = "p1", title = "XP x2 · 10 MIN", desc = "Multiplica tu XP x2 durante 10 minutos", priceText = "20 gemas", action = "noop", glyph = "potion", color = FolkStudUI.COLOR.purple },
	},
	trades = {
		{ id = "t1", title = "Oro a gemas", rate = "100 oro = 1 gema", glyph = "gem", color = FolkStudUI.COLOR.gold, direction = "goldToGems" },
		{ id = "t2", title = "Gemas a oro", rate = "1 gema = 100 oro", glyph = "coin", color = FolkStudUI.COLOR.green, direction = "gemsToGold" },
	},
})
shop.Enabled = false

-- Acciones de prueba: todas muestran qué botón se pulsó, sin tocar datos reales.
FolkStudUI.live(shop, {
	buy = function(offer: any) print("[UiLab] comprar pase", offer) end,
	buyPotion = function(offer: any) print("[UiLab] comprar poción", offer) end,
	exchange = function(offer: any) print("[UiLab] cambio", offer) end,
})

open.Activated:Connect(function()
	FolkStudUI.show(shop, not shop.Enabled)
end)
