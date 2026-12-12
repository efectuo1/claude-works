-- ============================================================================
-- FOLK UI — instalador de un clic (versión fusionada con el kit "Folk Stud")
-- Pega TODO este archivo en la BARRA DE COMANDOS de Roblox Studio (View > Command Bar)
-- y pulsa Enter. Crea  StarterPlayer > StarterPlayerScripts > FolkClient  con todo el UI.
-- Si ya existe una versión anterior, la reemplaza.
-- ============================================================================
local StarterPlayer = game:GetService("StarterPlayer")
local ChangeHistoryService = game:GetService("ChangeHistoryService")
local scripts = StarterPlayer:WaitForChild("StarterPlayerScripts")

local old = scripts:FindFirstChild("FolkClient")
if old then old:Destroy() end

local root = Instance.new("LocalScript")
root.Name = "FolkClient"
root.Source = [===[
--!nonstrict
-- FolkClient: punto de entrada del UI. Construye el ScreenGui, las ventanas y el HUD.
-- (LocalScript único; todo lo demás son ModuleScripts dentro de la carpeta "UI".)

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = script:WaitForChild("UI")
local UIManager = require(UI.UIManager)
local State = require(UI.State)

UIManager.init()

-- Estado: si el servidor tiene el RemoteEvent "UIState", el UI se alimenta de él.
-- Si no, modo DEMO con datos de ejemplo (para probar en Studio).
local stateRemote = ReplicatedStorage:FindFirstChild("UIState")
if stateRemote and stateRemote:IsA("RemoteEvent") then
	stateRemote.OnClientEvent:Connect(function(snapshot)
		State.patch(snapshot)
	end)
else
	State.loadDemo()
end

-- Un fallo en una pantalla no tumba las demás: se avisa en Output y se sigue.
local screens = {
	"Welcome", "Index", "Shop", "Ranks", "Upgrades",
	"Inventory", "Abilities", "Modes", "Rewards", "Settings",
}
for _, name in screens do
	local ok, err = pcall(function()
		local screen = require(UI.Screens[name])
		UIManager.register(screen.Id, screen.Build())
	end)
	if not ok then
		warn("[UI] Error construyendo " .. name .. ": " .. tostring(err))
	end
end

print("[UI] Ventanas registradas: " .. UIManager.count() .. "/" .. #screens)

local okHud, errHud = pcall(function()
	require(UI.Screens.HUD).build(UIManager.Layers.HUD)
end)
if not okHud then
	warn("[UI] Error construyendo el HUD: " .. tostring(errHud))
end

-- Bienvenida la primera vez.
task.delay(1.2, function()
	if not State.get("seenWelcome") and not UIManager.current() then
		UIManager.open("Welcome")
	end
end)
]===]

local function ensureFolder(parent, name)
	local f = parent:FindFirstChild(name)
	if not f then
		f = Instance.new("Folder")
		f.Name = name
		f.Parent = parent
	end
	return f
end

local modules = {
	{ "UI/Actions", [===[
--!nonstrict
-- Actions: TODO lo que el jugador "hace" desde el UI (comprar, cambiar, reclamar...).
--
-- · Si existe un RemoteEvent  ReplicatedStorage.UIAction  → se envía al servidor
--   (FireServer(nombre, datos)) y el servidor valida y responde con State.patch.
-- · Si no existe → MODO DEMO: se simula en el cliente para poder probar el UI en Studio.
--   NUNCA dejes la lógica demo en un juego publicado: el servidor debe decidir.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")

local Util = require(script.Parent.Util)
local Config = require(script.Parent.Config)
local State = require(script.Parent.State)
local Toast = require(script.Parent.Toast)
local Perks = require(script.Parent.Perks)
local Offers = require(script.Parent.Offers)

local Actions = {}

local function findRemote()
	local r = ReplicatedStorage:FindFirstChild("UIAction")
	if r and r:IsA("RemoteEvent") then
		return r
	end
	return nil
end

function Actions.isDemo()
	return findRemote() == nil
end

local function rankIndex(id)
	for i, r in Config.Ranks do
		if r.id == id then
			return i
		end
	end
	return 1
end

function Actions.currentRank()
	return Config.Ranks[rankIndex(State.get("rank"))]
end

function Actions.nextRank()
	return Config.Ranks[rankIndex(State.get("rank")) + 1]
end

-- Cantidad a cambiar según el botón (x1, x10, max)
local function exchangeAmount(mode, available, rate)
	if mode == "x1" then
		return 1
	elseif mode == "x10" then
		return 10
	end
	return math.floor(available / rate)
end

------------------------------------------------------------------ Demo
local demo = {}

function demo.ExchangeGold(p) -- oro -> gemas
	local rate = Config.GoldPerGem
	local n = exchangeAmount(p.mode, State.get("gold"), rate)
	if n < 1 or State.get("gold") < n * rate then
		Toast.show("Necesitas " .. Util.format(math.max(n, 1) * rate) .. " de oro", "error")
		return
	end
	State.set("gold", State.get("gold") - n * rate)
	State.set("gems", State.get("gems") + n)
	Toast.show("+" .. n .. " gemas", "ok")
end

function demo.ExchangeGems(p) -- gemas -> oro
	local n = exchangeAmount(p.mode, State.get("gems"), 1)
	if n < 1 or State.get("gems") < n then
		Toast.show("No tienes suficientes gemas", "error")
		return
	end
	State.set("gems", State.get("gems") - n)
	State.set("gold", State.get("gold") + n * Config.GoldPerGem)
	Toast.show("+" .. Util.format(n * Config.GoldPerGem) .. " de oro", "ok")
end

function demo.UpgradeRank()
	local nxt = Actions.nextRank()
	if not nxt then
		Toast.show("Ya eres el rango máximo", "info")
		return
	end
	if State.get("level") < nxt.level then
		Toast.show("Necesitas nivel " .. nxt.level, "error")
		return
	end
	local gold, gems = Perks.rankCost(nxt)
	if State.get("gold") < gold or State.get("gems") < gems then
		Toast.show("Te falta oro o gemas", "error")
		return
	end
	State.set("gold", State.get("gold") - gold)
	State.set("gems", State.get("gems") - gems)
	State.set("rank", nxt.id)
	Toast.show("¡Nuevo rango: " .. nxt.name .. "!", "reward")
end

function demo.BuyUpgrade(p)
	for _, def in Config.Upgrades do
		if def.id == p.id then
			local level = Perks.upgradeLevel(def.id)
			if level >= def.maxLevel then
				Toast.show("Ya está al máximo", "info")
				return
			end
			local cost = Perks.upgradeCost(def, level)
			if State.get(def.currency) < cost then
				Toast.show("Te falta " .. (def.currency == "gold" and "oro" or "gemas"), "error")
				return
			end
			State.set(def.currency, State.get(def.currency) - cost)
			local up = table.clone(State.get("upgrades"))
			up[def.id] = level + 1
			State.set("upgrades", up)
			Toast.show(def.name .. " → nivel " .. (level + 1), "reward")
			return
		end
	end
end

function demo.BuyPotion(p)
	for _, potion in Config.Potions do
		if potion.id == p.id then
			if State.get("gems") < potion.gems then
				Toast.show("Te faltan " .. (potion.gems - State.get("gems")) .. " gemas", "error")
				return
			end
			State.set("gems", State.get("gems") - potion.gems)
			State.addItem(potion.id, 1)
			Toast.show("Comprada: " .. potion.name, "ok")
			return
		end
	end
end

function demo.BuyPass(p)
	local owned = table.clone(State.get("passes"))
	if p.id == "pack_capitan" then
		for _, pass in Config.Passes do
			owned[pass.id] = true
		end
		owned.pack_capitan = true
		State.set("passes", owned)
		Toast.show("¡Pack del Capitán desbloqueado! (demo)", "reward")
		return
	end
	owned[p.id] = true
	State.set("passes", owned)
	Toast.show("Pase desbloqueado (demo)", "reward")
end

function demo.BuyOffer(p)
	local offer = Offers.find(p.id)
	if not offer then
		return
	end
	if Offers.remaining(offer) <= 0 then
		Toast.show("Esta oferta está agotada", "info")
		return
	end
	if offer.currency ~= "robux" then
		if State.get(offer.currency) < offer.price then
			Toast.show("Te falta " .. (offer.currency == "gold" and "oro" or "gemas"), "error")
			return
		end
		State.set(offer.currency, State.get(offer.currency) - offer.price)
	end
	Offers.grant(offer)
	local all = table.clone(State.get("offers"))
	all[offer.id] = { n = Offers.bought(offer) + 1, p = Offers.periodKey(offer) }
	State.set("offers", all)
	Toast.show(offer.name .. " comprada", "reward")
end

function demo.UseItem(p)
	local def = Config.Items[p.id]
	if not def or (State.get("inventory")[p.id] or 0) < 1 then
		return
	end
	if def.cat == "pociones" then
		for _, potion in Config.Potions do
			if potion.id == p.id then
				State.addItem(p.id, -1)
				State.set("xpBoost", { mult = potion.mult, endsAt = os.time() + potion.seconds })
				Toast.show("¡XP x" .. potion.mult .. " activada!", "reward")
				return
			end
		end
	end
	Toast.show("Equipado: " .. def.name, "info")
end

function demo.ClaimDaily()
	if State.get("dailyClaimedToday") then
		Toast.show("Ya reclamaste el regalo de hoy", "info")
		return
	end
	local day = (State.get("streak") % 7) + 1
	local reward = Config.Daily[day]
	if reward.kind == "gold" then
		State.set("gold", State.get("gold") + reward.amount)
	elseif reward.kind == "gems" then
		State.set("gems", State.get("gems") + reward.amount)
	elseif reward.kind == "item" and reward.item then
		State.addItem(reward.item, reward.amount)
	end
	if reward.kind ~= "item" and reward.item then
		State.addItem(reward.item, reward.itemAmount or 1)
	end
	State.set("streak", State.get("streak") + 1)
	State.set("dailyClaimedToday", true)
	Toast.show("¡Regalo del día " .. day .. " reclamado!", "reward")
end

function demo.ClaimTime(p)
	local reward = Config.TimeRewards[p.index]
	if not reward or State.get("timeClaimed")[p.index] then
		return
	end
	if State.minutesPlayed() < reward.minutes then
		Toast.show("Aún no has jugado " .. reward.minutes .. " min", "error")
		return
	end
	local claimed = table.clone(State.get("timeClaimed"))
	claimed[p.index] = true
	State.set("timeClaimed", claimed)
	if reward.kind == "gold" then
		State.set("gold", State.get("gold") + reward.amount)
	else
		State.set("gems", State.get("gems") + reward.amount)
	end
	Toast.show("¡Premio por tiempo reclamado!", "reward")
end

function demo.Teleport(p)
	Toast.show(p.target == "home" and "Teletransporte a la isla inicial (demo)" or "Teletransporte al punto guardado (demo)", "info")
end

function demo.EnterMode(p)
	Toast.show("Entrando a " .. tostring(p.mode) .. " (demo)", "info")
end

function demo.UseAbility(p)
	local ab = Config.Abilities[p.slot]
	if not ab then
		return
	end
	if State.get("level") < ab.level then
		Toast.show("Se desbloquea en el nivel " .. ab.level, "error")
		return
	end
	State.AbilityCooldown:Fire(p.slot, ab.cooldown)
end

------------------------------------------------------------------ API
function Actions.fire(name, payload)
	local remote = findRemote()
	if remote then
		remote:FireServer(name, payload or {})
		return
	end
	local fn = demo[name]
	if fn then
		fn(payload or {})
	else
		Toast.show("Acción sin implementar: " .. tostring(name), "info")
	end
end

-- Compra de Game Pass / producto: con productId real abre el cuadro oficial de Roblox.
function Actions.buyRobux(item)
	if item.productId and item.productId ~= 0 then
		MarketplaceService:PromptGamePassPurchase(Players.LocalPlayer, item.productId)
		return
	end
	Actions.fire("BuyPass", { id = item.id })
end

-- Compra de una oferta: en Robux con productId real abre el cuadro oficial (producto repetible).
function Actions.buyOffer(offer)
	if offer.currency == "robux" and offer.productId and offer.productId ~= 0 then
		MarketplaceService:PromptProductPurchase(Players.LocalPlayer, offer.productId)
		return
	end
	Actions.fire("BuyOffer", { id = offer.id })
end

return Actions
]===] },
	{ "UI/Components/Button", [===[
--!nonstrict
-- Button: botón chunky con labio 3D, brillo, hover, pulsación, "pop", destello y sonido.

local TweenService = game:GetService("TweenService")

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Sound = require(script.Parent.Parent.Sound)
local Icons = require(script.Parent.Parent.Icons)
local Responsive = require(script.Parent.Parent.Responsive)

local Button = {}

--[[ opts:
	Text, Color ("green"), Size, Position, AnchorPoint, LayoutOrder, ZIndex, Parent, Name
	TextSize (máx. 26; el texto se encoge solo si no cabe), TextColor
	Icon (nombre de Icons) + IconSize (34) + IconPalette (paleta para iconos vectoriales) + Layout ("row" | "stack": icono arriba, texto abajo)
	Radius (14), Lip (6), Shine (true = destello que pasa cada pocos segundos), Pulse (true = latido suave mientras está activo), ClickSound ("click"), HoverSound (nombre, opcional)
	OnClick (función)
]]
function Button.new(opts)
	opts = opts or {}
	local radius = opts.Radius or 14
	local lipH = opts.Lip or 6
	local pal = Theme.palette(opts.Color or "green")

	local self = { Enabled = true, Clicked = Util.Signal(), _alive = true }

	local root = Util.New("Frame", {
		Name = opts.Name or "Button",
		BackgroundTransparency = 1,
		Size = opts.Size or UDim2.fromOffset(200, 56),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		LayoutOrder = opts.LayoutOrder or 0,
		ZIndex = opts.ZIndex or 1,
	})
	-- "body" escala desde su centro (el pop/hover no desplaza el botón).
	local body = Util.New("Frame", {
		Name = "Body",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Parent = root,
	})
	local scale = Util.New("UIScale", { Scale = 1, Parent = body })

	local lip = Util.New("Frame", {
		Name = "Lip",
		BackgroundColor3 = pal.lip,
		Position = UDim2.fromOffset(0, lipH),
		Size = UDim2.new(1, 0, 1, -lipH),
		Parent = body,
	}, { Util.corner(radius), Util.stroke(3) })

	local gradient = Util.gradient(pal.top, pal.bottom, 90)
	local face
	if opts.Shine then
		-- CanvasGroup (recorta el destello a la forma redondeada); el degradado va en "Bg".
		face = Util.New("CanvasGroup", {
			Name = "Face",
			BackgroundTransparency = 1,
			Size = UDim2.new(1, 0, 1, -lipH),
			Parent = body,
		}, { Util.corner(radius), Util.stroke(3) })
		Util.New("Frame", {
			Name = "Bg",
			BackgroundColor3 = Color3.new(1, 1, 1),
			Size = UDim2.fromScale(1, 1),
			Parent = face,
		}, { gradient })
	else
		face = Util.New("Frame", {
			Name = "Face",
			BackgroundColor3 = Color3.new(1, 1, 1),
			Size = UDim2.new(1, 0, 1, -lipH),
			Parent = body,
		}, { Util.corner(radius), Util.stroke(3), gradient })
	end

	-- Tacos del kit Folk Stud
	if opts.Studs ~= false and Theme.Assets.StudTile ~= "" then
		Util.New("ImageLabel", {
			Name = "Studs",
			Size = UDim2.fromScale(1, 1),
			Image = Theme.Assets.StudTile,
			ScaleType = Enum.ScaleType.Tile,
			TileSize = UDim2.fromOffset(48, 48),
			ImageTransparency = opts.StudAlpha or 0.86,
			Parent = face,
		}, { Util.corner(radius) })
	end

	-- Brillo superior
	Util.New("Frame", {
		Name = "Gloss",
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0.9,
		Position = UDim2.new(0, 8, 0, 4),
		Size = UDim2.new(1, -16, 0.36, 0),
		ZIndex = 2,
		Parent = face,
	}, { Util.corner(math.max(radius - 6, 4)) })

	-- Contenido
	local stack = opts.Layout == "stack"
	local iconSize = opts.IconSize or 34
	local icon = nil
	local label = Util.label({
		Name = "Label",
		Text = opts.Text or "",
		TextColor3 = opts.TextColor or Color3.new(1, 1, 1),
		TextScaled = true,
		ZIndex = 4,
		Parent = face,
	}, opts.TextStroke or 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = opts.TextSize or 26, MinTextSize = 8, Parent = label })

	if opts.Icon then
		if stack then
			icon = Icons.new(opts.Icon, {
				Palette = opts.IconPalette,
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(0.5, 0, 0, 6),
				Size = UDim2.fromOffset(iconSize, iconSize),
				ZIndex = 4,
				Parent = face,
			})
			label.AnchorPoint = Vector2.new(0.5, 1)
			label.Position = UDim2.new(0.5, 0, 1, -4)
			label.Size = UDim2.new(1, -8, 0, 20)
		else
			icon = Icons.new(opts.Icon, {
				Palette = opts.IconPalette,
				AnchorPoint = Vector2.new(0, 0.5),
				Position = UDim2.new(0, 12, 0.5, 0),
				Size = UDim2.fromOffset(iconSize, iconSize),
				ZIndex = 4,
				Parent = face,
			})
			label.Position = UDim2.new(0, iconSize + 18, 0, 3)
			label.Size = UDim2.new(1, -(iconSize + 28), 1, -6)
		end
	else
		label.Position = UDim2.fromOffset(8, 3)
		label.Size = UDim2.new(1, -16, 1, -6)
	end

	-- Destello que cruza el botón (solo botones importantes).
	if opts.Shine then
		local sheen = Util.New("Frame", {
			Name = "Sheen",
			BackgroundColor3 = Color3.new(1, 1, 1),
			BackgroundTransparency = 0.7,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(-0.3, 0.5),
			Size = UDim2.new(0.2, 0, 1.8, 0),
			Rotation = 20,
			ZIndex = 3,
			Parent = face,
		})
		task.spawn(function()
			task.wait(math.random() * 1.5)
			while self._alive do
				if Util.isShown(root) and not Util.Flags.ReduceMotion then
					sheen.Position = UDim2.fromScale(-0.3, 0.5)
					local tw = TweenService:Create(
						sheen,
						TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut),
						{ Position = UDim2.fromScale(1.3, 0.5) }
					)
					tw:Play()
					tw.Completed:Wait()
				end
				task.wait(2.4)
			end
		end)
	end

	-- Zona clicable
	local hit = Util.New("TextButton", {
		Name = "Hit",
		Text = "",
		AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 10,
		Parent = body,
	})

	self.Root = root
	self.Body = body
	self.Face = face
	self.Label = label
	self.Icon = icon
	self.Hit = hit
	self.Scale = scale

	local function reset()
		face.Position = UDim2.new()
		if self.Enabled then
			Util.tween(scale, Theme.Tween.Fast, { Scale = 1 })
		end
	end

	hit.MouseEnter:Connect(function()
		if self.Enabled and not Responsive.isTouch() then
			Util.tween(scale, Theme.Tween.Fast, { Scale = 1.05 })
			if opts.HoverSound then
				Sound.play(opts.HoverSound, 0.5)
			end
		end
	end)
	hit.MouseLeave:Connect(reset)
	hit.InputBegan:Connect(function(input)
		if not self.Enabled then
			return
		end
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			face.Position = UDim2.fromOffset(0, math.min(4, lipH))
			Util.tween(scale, Theme.Tween.Fast, { Scale = 0.95 })
		end
	end)
	hit.InputEnded:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			face.Position = UDim2.new()
		end
	end)
	hit.Activated:Connect(function()
		face.Position = UDim2.new()
		if not self.Enabled then
			Sound.play("error", 0.5)
			Util.tween(scale, Theme.Tween.Fast, { Scale = 0.97 }, function()
				Util.tween(scale, Theme.Tween.Fast, { Scale = 1 })
			end)
			return
		end
		Sound.play(opts.ClickSound or "click", 0.5)
		Util.pop(scale, 1.1)
		if opts.OnClick then
			task.spawn(opts.OnClick)
		end
		self.Clicked:Fire()
	end)

	root.Destroying:Connect(function()
		self._alive = false
	end)

	function self:SetText(text)
		label.Text = text
	end

	function self:SetColor(color)
		pal = Theme.palette(color)
		gradient.Color = ColorSequence.new(pal.top, pal.bottom)
		lip.BackgroundColor3 = pal.lip
		self._color = color
	end

	-- Desactivado = gris y sin respuesta (pero sigue dando feedback de "no se puede").
	function self:SetEnabled(enabled)
		self.Enabled = enabled
		if enabled then
			self:SetColor(self._enabledColor or opts.Color or "green")
			label.TextTransparency = 0
		else
			self._enabledColor = self._color or opts.Color or "green"
			self:SetColor("gray")
			label.TextTransparency = 0.25
		end
		Util.tween(scale, Theme.Tween.Fast, { Scale = 1 })
	end

	-- Puntito rojo de notificación (texto opcional: "!" o un número). nil lo quita.
	function self:SetBadge(text)
		local existing = body:FindFirstChild("Badge")
		if text == nil then
			if existing then
				existing:Destroy()
			end
			return
		end
		if not existing then
			existing = Util.New("Frame", {
				Name = "Badge",
				BackgroundColor3 = Theme.Danger,
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.new(1, -4, 0, 6),
				Size = UDim2.fromOffset(26, 26),
				ZIndex = 12,
				Parent = body,
			}, { Util.corner(13), Util.stroke(2.5) })
			Util.label({
				Name = "Text",
				Size = UDim2.fromScale(1, 1),
				TextSize = 16,
				Text = text,
				ZIndex = 13,
				Parent = existing,
			}, 2)
		else
			local t = existing:FindFirstChild("Text")
			if t then
				t.Text = text
			end
		end
	end

	function self:Pop()
		Util.pop(scale, 1.14)
	end

	function self:Destroy()
		self._alive = false
		root:Destroy()
	end

	if opts.Pulse then
		local pulse = Util.New("UIScale", { Name = "Pulse", Scale = 1, Parent = root })
		task.spawn(function()
			task.wait(0.3 + math.random() * 0.8)
			local beat = TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
			while self._alive and root.Parent do
				if self.Enabled and Util.isShown(root) and not Util.Flags.ReduceMotion then
					Util.tween(pulse, beat, { Scale = 1.045 })
					task.wait(0.7)
					Util.tween(pulse, beat, { Scale = 1 })
					task.wait(0.9)
				else
					pulse.Scale = 1
					task.wait(0.5)
				end
			end
		end)
	end

	if opts.Parent then
		root.Parent = opts.Parent
	end
	return self
end

return Button
]===] },
	{ "UI/Components/Glyphs", [===[
--!nonstrict
-- Glyphs: iconos vectoriales dibujados con Frames (portados del kit "Folk Stud").
-- Son independientes de la resolución: todo va en escala 0-1 dentro de un cuadrado.

local Util = require(script.Parent.Parent.Util)

local Glyphs = {}

local BLACK = Color3.new(0, 0, 0)
local WHITE = Color3.new(1, 1, 1)
local LEAF = Color3.fromRGB(150, 255, 40)
local STEM = Color3.fromRGB(105, 65, 30)
local GOLD = Color3.fromRGB(255, 214, 0)

--[[ props: Size (UDim2 en offset, p.ej. fromOffset(52,52)), Position, AnchorPoint, ZIndex,
	LayoutOrder, Parent, Name, Palette ({main, accent} o paleta del Theme) ]]
function Glyphs.new(kind, props)
	props = props or {}
	local px = 48
	if props.Size and props.Size.X.Offset > 0 then
		px = props.Size.X.Offset
	end
	local thick = math.max(1.4, 2.6 * px / 64)
	local main = (props.Palette and props.Palette[1]) or WHITE
	local accent = (props.Palette and props.Palette[2]) or WHITE

	local root = Util.New("Frame", {
		Name = props.Name or ("Glyph_" .. kind),
		BackgroundTransparency = 1,
		Size = props.Size or UDim2.fromOffset(48, 48),
		Position = props.Position or UDim2.new(),
		AnchorPoint = props.AnchorPoint or Vector2.zero,
		ZIndex = props.ZIndex or 1,
		LayoutOrder = props.LayoutOrder or 0,
	})
	Util.New("UIAspectRatioConstraint", { Parent = root })

	local function part(x, y, w, h, color, rotation, radius, outline)
		local f = Util.New("Frame", {
			BackgroundColor3 = color,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(x / 64, y / 64),
			Size = UDim2.fromScale(w / 64, h / 64),
			Rotation = rotation or 0,
			Parent = root,
		})
		local r = radius or math.min(w, h) / 2
		Util.New("UICorner", { CornerRadius = UDim.new(math.clamp(r / math.min(w, h), 0, 0.5), 0), Parent = f })
		if outline ~= false then
			Util.New("UIStroke", {
				Thickness = thick,
				Color = outline or BLACK,
				ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
				LineJoinMode = Enum.LineJoinMode.Round,
				Parent = f,
			})
		end
		return f
	end

	local function line(x1, y1, x2, y2, thickness, color)
		local dx, dy = x2 - x1, y2 - y1
		local length = math.sqrt(dx * dx + dy * dy)
		local angle = math.deg(math.atan2(dy, dx))
		local mx, my = (x1 + x2) / 2, (y1 + y2) / 2
		part(mx, my, length, thickness + 5, BLACK, angle, (thickness + 5) / 2, false)
		return part(mx, my, length, thickness, color, angle, thickness / 2, false)
	end

	if kind == "upgrade" then
		line(10, 55, 55, 55, 4, WHITE)
		part(18, 45, 9, 17, accent, 0, 3)
		part(32, 38, 9, 31, main, 0, 3)
		part(46, 29, 9, 49, accent, 0, 3)
		line(13, 35, 44, 13, 5, WHITE)
		line(44, 13, 43, 26, 4, WHITE)
		line(44, 13, 31, 14, 4, WHITE)
	elseif kind == "index" then
		part(23, 33, 23, 38, WHITE, -4, 5)
		part(42, 33, 23, 38, accent, 4, 5)
		line(32, 17, 32, 59, 4, BLACK)
		line(17, 31, 27, 31, 2.5, main)
		line(17, 40, 27, 40, 2.5, main)
		line(37, 31, 47, 31, 2.5, main)
		line(37, 40, 47, 40, 2.5, main)
	elseif kind == "backpack" then
		part(32, 39, 39, 38, main, 0, 9)
		part(32, 48, 25, 16, accent, 0, 5)
		part(32, 14, 21, 12, accent, 0, 5)
		part(32, 15, 10, 5, BLACK, 0, 3, false)
		line(10, 29, 16, 54, 5, WHITE)
		line(54, 29, 48, 54, 5, WHITE)
		line(22, 46, 42, 46, 2.5, WHITE)
	elseif kind == "fruit" then
		part(25, 40, 28, 34, main, -8, 15)
		part(40, 40, 28, 34, accent, 8, 15)
		line(32, 20, 35, 10, 4, STEM)
		part(43, 15, 19, 9, LEAF, -28, 6)
		part(18, 34, 6, 11, WHITE, -25, 3, false)
	elseif kind == "modes" then
		line(13, 51, 49, 15, 5, WHITE)
		line(15, 15, 51, 51, 5, accent)
		line(10, 37, 25, 52, 5, main)
		line(39, 12, 54, 27, 5, main)
		part(10, 55, 10, 10, accent, 45, 3)
		part(54, 9, 10, 10, WHITE, 45, 3)
	elseif kind == "waves" then
		for row = 0, 2 do
			local y = 20 + row * 13
			line(9, y + 4, 21, y - 3, 5, WHITE)
			line(21, y - 3, 34, y + 4, 5, accent)
			line(34, y + 4, 48, y - 3, 5, WHITE)
		end
		part(53, 12, 6, 6, Color3.fromRGB(255, 230, 0), 45, 3, false)
	elseif kind == "boss" then
		line(17, 27, 8, 11, 6, WHITE)
		line(8, 11, 22, 20, 5, accent)
		line(47, 27, 56, 11, 6, WHITE)
		line(56, 11, 42, 20, 5, accent)
		part(32, 37, 39, 39, main, 0, 10)
		part(23, 28, 12, 5, accent, -18, 3)
		part(41, 28, 12, 5, accent, 18, 3)
		part(23, 37, 7, 9, WHITE, 0, 3)
		part(41, 37, 7, 9, WHITE, 0, 3)
		part(32, 52, 18, 5, BLACK, 0, 2, false)
		line(27, 48, 30, 54, 2.5, WHITE)
		line(37, 54, 40, 48, 2.5, WHITE)
	elseif kind == "home" then
		line(8, 31, 32, 10, 6, WHITE)
		line(32, 10, 56, 31, 6, WHITE)
		part(32, 42, 38, 30, main, 0, 5)
		part(32, 50, 12, 22, accent, 0, 3)
		part(20, 39, 7, 7, WHITE, 0, 2)
		part(44, 39, 7, 7, WHITE, 0, 2)
	elseif kind == "settings" then
		for i = 0, 7 do
			local angle = i * 45
			local rad = math.rad(angle)
			part(32 + math.cos(rad) * 23, 32 + math.sin(rad) * 23, 13, 11, main, angle, 3)
		end
		part(32, 32, 37, 37, accent, 0, 18)
		part(32, 32, 15, 15, BLACK, 0, 7, false)
		part(32, 32, 7, 7, WHITE, 0, 3, false)
	elseif kind == "coin" then
		part(32, 32, 43, 43, main, 0, 22)
		part(32, 32, 29, 29, accent, 0, 15)
		part(32, 32, 7, 21, WHITE, 0, 3, false)
	elseif kind == "gem" then
		part(32, 34, 38, 38, BLACK, 45, 5, false)
		part(32, 30, 35, 35, main, 45, 5)
		line(18, 28, 46, 28, 2.5, WHITE)
		line(32, 17, 32, 45, 2.5, accent)
	elseif kind == "clover" then
		line(33, 38, 43, 57, 4, accent)
		part(23, 23, 21, 21, main, 0, 10)
		part(41, 23, 21, 21, main, 0, 10)
		part(23, 40, 21, 21, main, 0, 10)
		part(41, 40, 21, 21, main, 0, 10)
		part(32, 32, 12, 12, accent, 45, 4)
	elseif kind == "crown" then
		part(32, 48, 44, 12, accent, 0, 4)
		part(17, 33, 10, 26, main, -14, 4)
		part(32, 28, 11, 34, main, 0, 4)
		part(47, 33, 10, 26, main, 14, 4)
		part(15, 18, 8, 8, WHITE, 0, 4)
		part(32, 11, 9, 9, WHITE, 0, 4)
		part(49, 18, 8, 8, WHITE, 0, 4)
		part(32, 48, 8, 5, WHITE, 0, 2, false)
	elseif kind == "potion" then
		part(32, 40, 36, 32, main, 0, 16)
		part(32, 20, 13, 22, WHITE, 0, 4)
		part(32, 9, 17, 9, accent, 0, 4)
		part(23, 38, 5, 14, WHITE, 0, 3, false)
	-- ============ Emblemas de rango (uno propio por rango) ============
	elseif kind == "rank_novato" then
		-- disco sencillo con una insignia en "V"
		part(32, 34, 50, 50, main, 0, 25)
		part(32, 34, 36, 36, accent, 0, 18)
		line(22, 29, 32, 40, 5, WHITE)
		line(42, 29, 32, 40, 5, WHITE)
		part(32, 48, 7, 7, WHITE, 45, 1, false)
	elseif kind == "rank_aprendiz" then
		-- brote que empieza a crecer
		part(32, 34, 50, 50, main, 0, 25)
		part(32, 34, 38, 38, accent, 0, 19)
		line(32, 50, 32, 27, 4, WHITE)
		part(22, 29, 18, 9, LEAF, -35, 5)
		part(42, 24, 18, 9, WHITE, 35, 5)
	elseif kind == "rank_guerrero" then
		-- escudo con espadas cruzadas
		part(32, 35, 42, 46, main, 0, 14)
		part(32, 35, 32, 36, accent, 0, 10)
		line(21, 22, 43, 50, 4, WHITE)
		line(43, 22, 21, 50, 4, WHITE)
		part(21, 22, 8, 8, GOLD, 45, 2)
		part(43, 22, 8, 8, GOLD, 45, 2)
	elseif kind == "rank_veterano" then
		-- escudo con tres galones y estrella
		part(32, 38, 42, 46, main, 0, 14)
		part(32, 38, 32, 36, accent, 0, 10)
		for i = 0, 2 do
			local y = 29 + i * 8
			line(22, y, 32, y + 6, 4, WHITE)
			line(42, y, 32, y + 6, 4, WHITE)
		end
		part(32, 12, 13, 13, GOLD, 45, 3)
	elseif kind == "rank_maestro" then
		-- gema grande con alas pequeñas
		part(10, 34, 9, 18, accent, -20, 4)
		part(54, 34, 9, 18, accent, 20, 4)
		part(32, 34, 36, 36, main, 45, 6)
		part(32, 34, 24, 24, accent, 45, 4)
		part(32, 34, 11, 11, WHITE, 0, 5)
	elseif kind == "rank_elite" then
		-- orbe con alas desplegadas
		part(15, 26, 24, 8, accent, -28, 4)
		part(13, 35, 24, 8, main, -10, 4)
		part(16, 44, 18, 8, accent, 10, 4)
		part(49, 26, 24, 8, accent, 28, 4)
		part(51, 35, 24, 8, main, 10, 4)
		part(48, 44, 18, 8, accent, -10, 4)
		part(32, 35, 26, 26, main, 0, 13)
		part(32, 35, 14, 14, WHITE, 0, 7)
	elseif kind == "rank_leyenda" then
		-- corona sobre medalla
		part(32, 36, 52, 52, main, 0, 26)
		part(32, 36, 40, 40, accent, 0, 20)
		part(21, 34, 8, 20, WHITE, -14, 3)
		part(32, 30, 9, 26, WHITE, 0, 3)
		part(43, 34, 8, 20, WHITE, 14, 3)
		part(32, 46, 30, 8, GOLD, 0, 3)
		part(32, 18, 6, 6, GOLD, 45, 1, false)
	elseif kind == "rank_campeon" then
		-- copa de campeón
		part(14, 26, 10, 16, accent, 0, 5)
		part(50, 26, 10, 16, accent, 0, 5)
		part(32, 26, 28, 32, main, 0, 12)
		part(32, 26, 12, 12, WHITE, 45, 2)
		part(32, 46, 9, 10, accent, 0, 2)
		part(32, 54, 26, 9, main, 0, 3)
	elseif kind == "rank_mitico" then
		-- estrella de ocho puntas con chispas
		part(32, 34, 34, 34, main, 0, 5)
		part(32, 34, 34, 34, accent, 45, 5)
		part(32, 34, 14, 14, WHITE, 0, 7)
		part(11, 11, 6, 6, GOLD, 45, 1, false)
		part(53, 11, 6, 6, GOLD, 45, 1, false)
		part(53, 57, 6, 6, GOLD, 45, 1, false)
		part(11, 57, 6, 6, GOLD, 45, 1, false)
	elseif kind == "rank_divino" then
		-- halo, alas y núcleo luminoso
		part(13, 34, 24, 8, WHITE, -30, 4)
		part(10, 44, 22, 8, accent, -10, 4)
		part(51, 34, 24, 8, WHITE, 30, 4)
		part(54, 44, 22, 8, accent, 10, 4)
		part(32, 40, 26, 26, main, 0, 13)
		part(32, 40, 14, 14, WHITE, 0, 7)
		part(32, 13, 28, 10, GOLD, 0, 5)
		part(32, 13, 14, 3, BLACK, 0, 1, false)
	end

	if props.Parent then
		root.Parent = props.Parent
	end
	return root
end

return Glyphs
]===] },
	{ "UI/Components/Kit", [===[
--!nonstrict
-- Kit: piezas pequeñas que se repiten en varias pantallas.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Surface = require(script.Parent.Surface)
local Button = require(script.Parent.Button)

local Fx = require(script.Parent.Parent.Fx)
local Kit = {}

-- Las tarjetas de un contenedor "crecen" una tras otra al abrir la ventana.
function Kit.cascade(container, step, startDelay)
	if Util.Flags.ReduceMotion then
		return
	end
	local i = 0
	for _, child in container:GetChildren() do
		if child:IsA("GuiObject") and child.Visible then
			i += 1
			local sc = Fx.scaleOf(child)
			sc.Scale = 0.6
			task.delay((startDelay or 0.1) + i * (step or 0.045), function()
				if sc.Parent then
					Util.tween(sc, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 })
				end
			end)
		end
	end
end

-- Zona con scroll vertical y lista automática.
function Kit.scroll(parent, padding)
	return Util.New("ScrollingFrame", {
		Name = "Scroll",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollBarThickness = 8,
		ScrollBarImageColor3 = Color3.fromRGB(160, 140, 235),
		ScrollingDirection = Enum.ScrollingDirection.Y,
		Parent = parent,
	}, { Util.list(padding or 14), Util.padding(0, 0, 4, 12, 18) })
end

-- Título de sección con línea (PACK, PASES, POCIONES...)
function Kit.section(parent, text, order)
	local f = Util.New("Frame", {
		Name = "Section_" .. text,
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, 44),
		LayoutOrder = order,
		Parent = parent,
	})
	Util.label({ Text = text, TextSize = 26, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(4, 0), Size = UDim2.new(1, -8, 1, -8), Parent = f }, 3)
	Util.New("Frame", {
		BackgroundColor3 = Theme.Gold,
		BackgroundTransparency = 0.45,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 1),
		Size = UDim2.new(1, 0, 0, 3),
		Parent = f,
	}, { Util.corner(2) })
	return f
end

-- Cuadrícula que se adapta: grid.set(columnas, altoDeCelda). El alto total se calcula
-- explícitamente según cuántos hijos tenga (sin AutomaticSize, que da problemas).
function Kit.grid(parent, order, cellHeight, pad)
	pad = pad or 14
	local f = Util.New("Frame", {
		Name = "Grid",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, cellHeight),
		LayoutOrder = order,
		Parent = parent,
	})
	local layout = Util.New("UIGridLayout", {
		CellPadding = UDim2.fromOffset(pad, pad),
		SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = Enum.HorizontalAlignment.Left,
		Parent = f,
	})
	local cols, height = 2, cellHeight
	local api = { Frame = f, Layout = layout }

	local function recalc()
		local n = 0
		for _, c in f:GetChildren() do
			if c:IsA("GuiObject") then
				n += 1
			end
		end
		local rows = math.max(math.ceil(n / cols), 1)
		f.Size = UDim2.new(1, 0, 0, rows * height + (rows - 1) * pad)
	end

	function api.set(c, h)
		cols = c
		height = h or height
		layout.CellSize = UDim2.new(1 / cols, -(pad * (cols - 1)) / cols - 0.5, 0, height)
		recalc()
	end
	f.ChildAdded:Connect(function()
		task.defer(recalc)
	end)
	api.set(2, cellHeight)
	return api
end

-- Barra "ORO 0 | GEMAS 0" de la Tienda.
function Kit.currencyBar(parent, order)
	local row = Util.New("Frame", {
		Name = "Currencies",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, 54),
		LayoutOrder = order or 0,
		Parent = parent,
	}, { Util.list(12, Enum.FillDirection.Horizontal) })

	local function pill(iconName, title, key, order2)
		local p = Surface.new({
			Color = "night",
			Size = UDim2.new(0.5, -6, 1, -4),
			Radius = 14,
			Lip = 4,
			LayoutOrder = order2,
			Parent = row,
		})
		Icons.new(iconName, {
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0, 10, 0.5, 0),
			Size = UDim2.fromOffset(34, 34),
			ZIndex = 3,
			Parent = p.Face,
		})
		Util.label({
			Text = title,
			TextSize = 20,
			TextColor3 = Theme.Gold,
			TextXAlignment = Enum.TextXAlignment.Left,
			Position = UDim2.fromOffset(52, 0),
			Size = UDim2.new(0.5, -52, 1, 0),
			Parent = p.Face,
		}, 2.5)
		local v = Util.label({
			Text = Util.format(State.get(key)),
			TextSize = 22,
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Right,
			Position = UDim2.new(0.4, 0, 0, 4),
			Size = UDim2.new(0.6, -14, 1, -12),
			Parent = p.Face,
		}, 2.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 9, Parent = v })
		State.Changed:Connect(function(k, new, old)
			if k == key then
				Util.countUp(v, old or 0, new, 0.5)
			end
		end)
	end
	pill("gold", "ORO", "gold", 1)
	pill("gems", "GEMAS", "gems", 2)
	return row
end

-- Barra de progreso: bar:Set(fracción, "texto")
function Kit.progress(parent, opts)
	opts = opts or {}
	local h = opts.Height or 46
	local bar = Surface.new({
		Name = "Progress",
		Color = "night",
		Size = opts.Size or UDim2.new(1, 0, 0, h),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		LayoutOrder = opts.LayoutOrder or 0,
		Radius = h / 2,
		Lip = 4,
		Parent = parent,
	})
	local pal = Theme.palette(opts.Color or "blue")
	local fill = Util.New("Frame", {
		Name = "Fill",
		BackgroundColor3 = Color3.new(1, 1, 1),
		Size = UDim2.fromScale(0.04, 1),
		Parent = bar.Face,
	}, { Util.corner(h / 2), Util.gradient(pal.top, pal.bottom, 90) })
	local text = Util.label({ TextScaled = true, Size = UDim2.new(1, -20, 1, -10), Position = UDim2.fromOffset(10, 5), ZIndex = 3, Parent = bar.Face }, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 9, Parent = text })
	local api = { Root = bar.Root }
	function api:Set(frac, label)
		Util.tween(fill, Theme.Tween.Bar, { Size = UDim2.fromScale(math.clamp(frac, 0.04, 1), 1) })
		text.Text = label or ""
	end
	return api
end

-- Pestañas: tabs:Select(id). defs = { {id=, text=, color=} }
function Kit.tabs(parent, defs, onSelect, order, height)
	local row = Util.New("Frame", {
		Name = "Tabs",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, height or 50),
		LayoutOrder = order or 0,
		Parent = parent,
	}, { Util.list(8, Enum.FillDirection.Horizontal) })
	local buttons = {}
	local api = { Root = row, Current = nil }
	function api:Select(id)
		self.Current = id
		for _, def in defs do
			local b = buttons[def.id]
			if def.id == id then
				b:SetColor(def.color)
			else
				b:SetColor("night")
			end
		end
		if onSelect then
			onSelect(id)
		end
	end
	for i, def in defs do
		buttons[def.id] = Button.new({
			Text = def.text,
			Color = "night",
			ClickSound = "tab",
			TextSize = 20,
			Size = UDim2.new(1 / #defs, -8 * (#defs - 1) / #defs - 0.5, 1, 0),
			LayoutOrder = i,
			Parent = row,
			OnClick = function()
				api:Select(def.id)
			end,
		})
	end
	return api
end

-- Etiqueta pequeña tipo "MÁS VENDIDO" (ligeramente girada).
function Kit.tag(parent, text, color, props)
	local t = Surface.new({
		Color = color or "red",
		Size = UDim2.fromOffset(120, 28),
		Radius = 12,
		Lip = 3,
		Stroke = 2.5,
		Rotation = 0,
		ZIndex = 8,
		Parent = parent,
	})
	if props then
		for k, v in props do
			t.Root[k] = v
		end
	end
	local l = Util.label({ Text = text, TextScaled = true, Size = UDim2.new(1, -10, 1, -6), Position = UDim2.fromOffset(5, 2), ZIndex = 9, Parent = t.Face }, 2)
	Util.New("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 7, Parent = l })
	return t
end

return Kit
]===] },
	{ "UI/Components/Surface", [===[
--!nonstrict
-- Surface: la "tarjeta chunky" base (degradado + borde negro + labio inferior 3D).
-- Todo lo demás (botones, ventanas, tarjetas, píldoras) se construye sobre esto.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)

local Surface = {}

--[[ opts:
	Color: nombre de paleta ("gold") o tabla {top,bottom,lip}
	Size, Position, AnchorPoint, LayoutOrder, ZIndex, Parent, Name
	Radius (16), Stroke (3), Lip (6 px de "grosor" 3D; 0 = sin labio)
	Canvas (true = CanvasGroup, permite fundir todo con GroupTransparency)
	Studs (false = sin tacos), StudAlpha (transparencia de los tacos, 0.72)
]]
function Surface.new(opts)
	opts = opts or {}
	local pal = Theme.palette(opts.Color or "white")
	local radius = opts.Radius or 16
	local strokeT = opts.Stroke or 3
	local lipH = opts.Lip
	if lipH == nil then
		lipH = 6
	end

	local root = Util.New("Frame", {
		Name = opts.Name or "Surface",
		BackgroundTransparency = 1,
		Size = opts.Size or UDim2.fromScale(1, 1),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		LayoutOrder = opts.LayoutOrder or 0,
		ZIndex = opts.ZIndex or 1,
	})

	local lip = nil
	if lipH > 0 then
		lip = Util.New("Frame", {
			Name = "Lip",
			BackgroundColor3 = pal.lip,
			Position = UDim2.fromOffset(0, lipH),
			Size = UDim2.new(1, 0, 1, -lipH),
			Parent = root,
		}, { Util.corner(radius), Util.stroke(strokeT) })
	end

	local gradient = Util.gradient(pal.top, pal.bottom, 90)
	local face
	if opts.Canvas then
		-- Un UIGradient sobre un CanvasGroup tiñe TODOS sus hijos: el degradado
		-- va en un Frame de fondo ("Bg") dentro del grupo.
		face = Util.New("CanvasGroup", {
			Name = "Face",
			BackgroundTransparency = 1,
			Size = UDim2.new(1, 0, 1, -lipH),
			Parent = root,
		}, { Util.corner(radius), Util.stroke(strokeT) })
		Util.New("Frame", {
			Name = "Bg",
			BackgroundColor3 = Color3.new(1, 1, 1),
			Size = UDim2.fromScale(1, 1),
			Parent = face,
		}, { gradient })
	else
		face = Util.New("Frame", {
			Name = "Face",
			BackgroundColor3 = Color3.new(1, 1, 1),
			Size = UDim2.new(1, 0, 1, -lipH),
			Parent = root,
		}, { Util.corner(radius), Util.stroke(strokeT), gradient })
	end

	-- Tacos del kit Folk Stud (se pueden quitar con Studs = false; paneles oscuros sin tacos).
	local dark = opts.Color == "night" or opts.Color == "dark" or opts.Color == "gray"
	if opts.Studs ~= false and not dark and Theme.Assets.StudTile ~= "" then
		Util.New("ImageLabel", {
			Name = "Studs",
			Size = UDim2.fromScale(1, 1),
			Image = Theme.Assets.StudTile,
			ScaleType = Enum.ScaleType.Tile,
			TileSize = UDim2.fromOffset(48, 48),
			ImageTransparency = opts.StudAlpha or 0.84,
			Parent = face,
		}, { Util.corner(radius) })
	end

	if opts.Parent then
		root.Parent = opts.Parent
	end

	local self = { Root = root, Face = face, Lip = lip, Gradient = gradient, LipHeight = lipH }

	function self:SetColor(color)
		local p = Theme.palette(color)
		gradient.Color = ColorSequence.new(p.top, p.bottom)
		if lip then
			lip.BackgroundColor3 = p.lip
		end
	end

	-- Degradado propio (por ejemplo el arcoíris del Pack).
	function self:SetGradient(sequence, rotation)
		gradient.Color = sequence
		gradient.Rotation = rotation or 0
	end

	function self:Destroy()
		root:Destroy()
	end

	return self
end

return Surface
]===] },
	{ "UI/Components/Window", [===[
--!nonstrict
-- Window: ventana con título, botón X, animación de abrir/cerrar y escala automática
-- para PC / móvil / tablet (horizontal y vertical).

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Sound = require(script.Parent.Parent.Sound)
local Icons = require(script.Parent.Parent.Icons)
local Responsive = require(script.Parent.Parent.Responsive)
local Surface = require(script.Parent.Surface)
local Button = require(script.Parent.Button)

local Window = {}

--[[ opts:
	Id (único), Title, Subtitle (opcional), Color (paleta del fondo, "white")
	OpenCue / CloseCue (nombres de Sound.Cues; por defecto "open" / "close")
	Landscape (Vector2 tamaño de diseño en horizontal), Portrait (Vector2 en vertical)
	OnClose (función opcional, la usa UIManager para cerrar con X)
]]
function Window.new(opts)
	local self = {
		Id = opts.Id,
		IsOpen = false,
		Opened = Util.Signal(),
		Closed = Util.Signal(),
		OrientationChanged = Util.Signal(), -- (isPortrait)
	}
	local landscape = opts.Landscape or Vector2.new(980, 640)
	local portrait = opts.Portrait or Vector2.new(620, 900)
	local headerH = opts.Subtitle and 118 or 88

	local holder = Util.New("Frame", {
		Name = "Window_" .. opts.Id,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(landscape.X, landscape.Y),
		Visible = false,
	})
	local fitScale = Util.New("UIScale", { Scale = 1, Parent = holder })

	local anim = Util.New("Frame", {
		Name = "Anim",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Parent = holder,
	})
	local animScale = Util.New("UIScale", { Scale = 1, Parent = anim })

	-- sombra suave bajo el panel
	local shadow = Util.New("Frame", {
		Name = "Shadow",
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.6,
		Position = UDim2.fromOffset(0, 14),
		Size = UDim2.fromScale(1, 1),
		Parent = anim,
	}, { Util.corner(28) })

	-- Marco de color (cada ventana tiene el suyo) con la cabecera arriba y un "pozo" oscuro
	-- para el contenido: las tarjetas de colores resaltan y el texto blanco siempre se lee.
	local accent = opts.Color
	if accent == nil or accent == "white" then
		accent = "hudPurple"
	end
	local panel = Surface.new({
		Name = "Panel",
		Color = accent,
		Canvas = true,
		Lip = 0,
		Radius = 26,
		Stroke = 4,
		Studs = false,
		Parent = anim,
	})
	panel.Face.Active = true -- que los clics no atraviesen la ventana

	Util.New("Frame", {
		Name = "HeaderGloss",
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0.86,
		Position = UDim2.fromOffset(10, 8),
		Size = UDim2.new(1, -20, 0, headerH - 28),
		Parent = panel.Face,
	}, { Util.corner(18) })
	local title = Util.label({
		Name = "Title",
		Text = opts.Title or "",
		TextSize = 44,
		TextScaled = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		Position = UDim2.fromOffset(88, 14),
		Size = UDim2.new(1, -230, 0, 54),
		TextColor3 = opts.TitleColor or Color3.new(1, 1, 1),
		Parent = panel.Face,
	}, 5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 48, MinTextSize = 16, Parent = title })

	local subtitle = nil
	if opts.Subtitle then
		subtitle = Util.label({
			Name = "Subtitle",
			Text = opts.Subtitle,
			FontFace = Theme.Fonts.Bold,
			TextSize = 20,
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Left,
			Position = UDim2.fromOffset(90, 70),
			Size = UDim2.new(1, -240, 0, 26),
			Parent = panel.Face,
		}, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 10, Parent = subtitle })
	end

	-- Icono de la sección: se entiende de un vistazo dónde estás.
	local SECTION_ICONS = { Shop = "shop", Ranks = "rank", Upgrades = "upgrades", Settings = "settings", Inventory = "backpack", Abilities = "abilities", Modes = "modes", Rewards = "rewards", Index = "index", Welcome = "home" }
	local emblem = Util.New("Frame", {
		Name = "SectionEmblem",
		BackgroundColor3 = Color3.new(1, 1, 1),
		Position = UDim2.fromOffset(20, 14),
		Size = UDim2.fromOffset(54, 54),
		Parent = panel.Face,
	}, { Util.corner(27), Util.stroke(3), Util.gradient(Theme.palette(accent).top:Lerp(Color3.new(1, 1, 1), 0.25), Theme.palette(accent).bottom, 90) })
	Icons.new(opts.Icon or SECTION_ICONS[opts.Id] or "star", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(36, 36), ZIndex = 3, Parent = emblem })

	-- Zona donde cada pantalla coloca su contenido.
	local well = Util.New("Frame", {
		Name = "Well",
		BackgroundColor3 = Color3.new(1, 1, 1),
		Position = UDim2.fromOffset(14, headerH - 10),
		Size = UDim2.new(1, -28, 1, -(headerH + 4)),
		Parent = panel.Face,
	}, {
		Util.corner(18),
		Util.stroke(3, Color3.fromRGB(20, 22, 66)),
		Util.gradient(Color3.fromRGB(86, 92, 188):Lerp(Theme.palette(accent).bottom, 0.1), Color3.fromRGB(58, 68, 150):Lerp(Theme.palette(accent).bottom, 0.1), 90),
	})
	local body = Util.New("Frame", {
		Name = "Body",
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(12, 12),
		Size = UDim2.new(1, -24, 1, -24),
		Parent = well,
	})

	-- Botón X (sobresale un poco por la esquina, como en las capturas)
	local close = Button.new({
		Name = "Close",
		Text = "X",
		Color = "red",
		TextSize = 40,
		Size = UDim2.fromOffset(82, 64),
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, 14, 0, -18),
		ZIndex = 20,
		Parent = anim,
		OnClick = function()
			if opts.OnClose then
				opts.OnClose()
			else
				-- UIManager lleva la cuenta de qué ventana está abierta (fondo, desenfoque...)
				require(script.Parent.Parent.UIManager).close(opts.Id)
			end
		end,
	})

	self.Holder = holder
	self.Panel = panel
	self.Body = body
	self.Title = title
	self.CloseButton = close

	local lastPortrait = nil
	local function layout()
		local isPortrait = Responsive.isPortrait()
		local size = landscape
		if isPortrait then
			size = portrait
		end
		holder.Size = UDim2.fromOffset(size.X, size.Y)
		fitScale.Scale = Responsive.fit(size, 0.03)
		if lastPortrait ~= isPortrait then
			lastPortrait = isPortrait
			self.OrientationChanged:Fire(isPortrait)
		end
	end
	Responsive.Changed:Connect(layout)
	layout()

	function self:IsPortrait()
		return lastPortrait == true
	end

	function self:SetTitle(text)
		title.Text = text
	end

	function self:Open(data)
		if self.IsOpen then
			if data then
				self.Opened:Fire(data)
			end
			return
		end
		self.IsOpen = true
		layout()
		holder.Visible = true
		animScale.Scale = 0.7
		body.Position = UDim2.fromOffset(12, 36)
		Util.tween(body, TweenInfo.new(0.45, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = UDim2.fromOffset(12, 12) })
		self.Opened:Fire(data)
	end

	function self:Close()
		if not self.IsOpen then
			return
		end
		self.IsOpen = false
		Util.tween(animScale, Theme.Tween.Close, { Scale = 0.86 })
		Util.tween(shadow, Theme.Tween.Close, { BackgroundTransparency = 1 })
		Util.tween(panel.Face, Theme.Tween.Close, { GroupTransparency = 1 }, function()
			if not self.IsOpen then
				holder.Visible = false
			end
		end)
		Sound.cue(opts.CloseCue or "close")
		self.Closed:Fire()
	end

	return self
end

return Window
]===] },
	{ "UI/Config", [===[
--!strict
-- Config: textos, precios y tablas que muestra el UI.
-- OJO: esto es la copia del CLIENTE (solo para mostrar). La verdad la decide el servidor:
-- precios, costes y recompensas se validan siempre allí.
-- Los valores marcados (placeholder) los puedes cambiar libremente.

local Config = {}

Config.GoldPerGem = 200
Config.InventorySize = 60 -- huecos de la mochila (solo para mostrar el contador)

------------------------------------------------------------------ Rangos
-- 10 rangos con su emblema propio (ver Components/Glyphs.luau: rank_<id>).
-- Subir exige nivel mínimo y pagar un coste; cada rango multiplica oro, gemas y suerte.
-- Todos los valores son PROVISIONALES hasta el balance final.
export type Rank = {
	id: string,
	name: string,
	epithet: string, -- frase corta bajo el nombre
	goldMult: number,
	gemMult: number,
	luck: number, -- % de suerte
	level: number, -- nivel mínimo
	gold: number,
	gems: number,
	color: string, -- paleta de la tarjeta
}

Config.Ranks = {
	{ id = "novato", name = "Novato", epithet = "Recién llegado a la isla", goldMult = 1, gemMult = 1, luck = 0, level = 1, gold = 0, gems = 0, color = "gray" },
	{ id = "aprendiz", name = "Aprendiz", epithet = "Dando los primeros pasos", goldMult = 1.15, gemMult = 1.1, luck = 5, level = 10, gold = 500, gems = 0, color = "green" },
	{ id = "guerrero", name = "Guerrero", epithet = "Filo, escudo y coraje", goldMult = 1.35, gemMult = 1.25, luck = 10, level = 20, gold = 2000, gems = 10, color = "red" },
	{ id = "veterano", name = "Veterano", epithet = "Mil batallas a la espalda", goldMult = 1.48, gemMult = 1.37, luck = 14, level = 28, gold = 4500, gems = 22, color = "hudBlue" },
	{ id = "maestro", name = "Maestro", epithet = "Dominio total del combate", goldMult = 1.6, gemMult = 1.5, luck = 18, level = 35, gold = 8000, gems = 40, color = "purple" },
	{ id = "elite", name = "Élite", epithet = "Solo los mejores llegan aquí", goldMult = 1.8, gemMult = 1.75, luck = 24, level = 42, gold = 14000, gems = 70, color = "blue" },
	{ id = "leyenda", name = "Leyenda", epithet = "Su nombre se canta en las islas", goldMult = 2, gemMult = 2, luck = 30, level = 50, gold = 25000, gems = 120, color = "gold" },
	{ id = "campeon", name = "Campeón", epithet = "Invicto en todas las arenas", goldMult = 2.3, gemMult = 2.15, luck = 36, level = 62, gold = 45000, gems = 200, color = "orange" },
	{ id = "mitico", name = "Mítico", epithet = "Más allá de cualquier mito", goldMult = 2.65, gemMult = 2.3, luck = 42, level = 78, gold = 80000, gems = 350, color = "pink" },
	{ id = "divino", name = "Divino", epithet = "Poder celestial sin límites", goldMult = 3, gemMult = 2.4, luck = 50, level = 100, gold = 150000, gems = 600, color = "white" },
} :: { Rank }

------------------------------------------------------------------ Mejoras permanentes
-- Nivel N+1 cuesta round(baseCost * growth ^ N). effect.field: xpMult, goldMult, gemMult,
-- potionDuration (multiplicadores: 1 + perLevel*nivel) · luck, rankDiscount (suman perLevel*nivel).
export type Upgrade = {
	id: string,
	name: string,
	desc: string,
	currency: string, -- "gold" | "gems"
	baseCost: number,
	growth: number,
	maxLevel: number,
	field: string,
	perLevel: number,
	label: string,
	icon: string,
	color: string,
}

Config.Upgrades = {
	{ id = "entrenamiento", name = "Entrenamiento", desc = "Ganas más experiencia con cada mob.", currency = "gold", baseCost = 1200, growth = 1.45, maxLevel = 10, field = "xpMult", perLevel = 0.05, label = "de XP", icon = "upgrades", color = "blue" },
	{ id = "botin", name = "Botín", desc = "Los mobs sueltan más oro.", currency = "gold", baseCost = 1500, growth = 1.5, maxLevel = 10, field = "goldMult", perLevel = 0.04, label = "de oro", icon = "gold", color = "gold" },
	{ id = "alquimia", name = "Alquimia", desc = "Tus pociones duran más tiempo.", currency = "gold", baseCost = 3000, growth = 1.6, maxLevel = 6, field = "potionDuration", perLevel = 0.05, label = "de duración en pociones", icon = "potion_purple", color = "orange" },
	{ id = "cazagemas", name = "Cazagemas", desc = "Los mobs sueltan gemas con más frecuencia.", currency = "gems", baseCost = 6, growth = 1.55, maxLevel = 8, field = "gemMult", perLevel = 0.04, label = "de probabilidad de gema", icon = "gems", color = "green" },
	{ id = "fortuna", name = "Fortuna", desc = "Mejores objetos al derrotar mobs.", currency = "gems", baseCost = 8, growth = 1.45, maxLevel = 10, field = "luck", perLevel = 0.015, label = "de suerte", icon = "clover_green", color = "green" },
	{ id = "negociante", name = "Negociante", desc = "Subir de rango cuesta menos.", currency = "gems", baseCost = 15, growth = 1.7, maxLevel = 5, field = "rankDiscount", perLevel = 0.02, label = "en el coste de rango", icon = "crown", color = "purple" },
} :: { Upgrade }

------------------------------------------------------------------ Tienda
Config.Pack = {
	id = "pack_capitan",
	name = "Pack del Capitán",
	lines = { "Los 4 pases juntos", "Tuyos para siempre", "Ahorras el 45 %" },
	price = 1099,
	was = 1996,
	discount = 45,
	productId = 0, -- id del Game Pass (0 = modo demo)
	icons = { "gold", "gems", "clover_green", "clover_purple" },
}

Config.Passes = {
	{ id = "gold2", name = "Oro x2", desc = "Doble oro de todos los mobs", price = 399, color = "gold", icon = "gold", badge = "MÁS VENDIDO", productId = 0 },
	{ id = "gems2", name = "Gemas x2", desc = "Doble probabilidad de gemas", price = 499, color = "green", icon = "gems", badge = nil, productId = 0 },
	{ id = "luck1", name = "Suerte VIP", desc = "+10 % de suerte en objetos", price = 299, color = "green", icon = "clover_green", badge = nil, productId = 0 },
	{ id = "luck2", name = "Suerte Dragón", desc = "+25 % de suerte en objetos", price = 799, color = "purple", icon = "clover_purple", badge = "ÉPICO", productId = 0 },
}

Config.Potions = {
	{ id = "xp10", name = "XP x2 • 10 MIN", desc = "Multiplica tu XP x2 durante 10 minutos", gems = 40, seconds = 600, mult = 2, color = "purple", icon = "potion_purple" },
	{ id = "xp15", name = "XP x2 • 15 MIN", desc = "Multiplica tu XP x2 durante 15 minutos", gems = 55, seconds = 900, mult = 2, color = "blue", icon = "potion_blue" },
}

------------------------------------------------------------------ Objetos del inventario
Config.Categories = {
	{ id = "pociones", name = "POCIONES", color = "purple" },
	{ id = "llaves", name = "LLAVES", color = "gold" },
	{ id = "frutas", name = "FRUTAS", color = "green" },
	{ id = "accesorios", name = "ACCESORIOS", color = "pink" },
	{ id = "materiales", name = "MATERIALES", color = "blue" },
}

export type Item = { id: string, name: string, cat: string, icon: string, rarity: string, desc: string, usable: boolean }

Config.Items = {
	xp10 = { id = "xp10", name = "Poción de XP (10 min)", cat = "pociones", icon = "potion_purple", rarity = "rara", desc = "Multiplica tu XP x2 durante 10 minutos.", usable = true },
	xp15 = { id = "xp15", name = "Poción de XP (15 min)", cat = "pociones", icon = "potion_blue", rarity = "epica", desc = "Multiplica tu XP x2 durante 15 minutos.", usable = true },
	llave_dorada = { id = "llave_dorada", name = "Llave Dorada", cat = "llaves", icon = "key", rarity = "epica", desc = "Abre cofres especiales de las islas.", usable = false },
	fruta_brasa = { id = "fruta_brasa", name = "Fruta de Brasa", cat = "frutas", icon = "fruit", rarity = "legendaria", desc = "Una fruta misteriosa. Dicen que arde por dentro.", usable = true },
	anillo_brasa = { id = "anillo_brasa", name = "Anillo de Brasa", cat = "accesorios", icon = "accessory", rarity = "rara", desc = "+5 % de daño cuerpo a cuerpo.", usable = true },
	hierro = { id = "hierro", name = "Mineral de Hierro", cat = "materiales", icon = "material", rarity = "comun", desc = "Material básico para mejoras.", usable = false },
	escama = { id = "escama", name = "Escama Brillante", cat = "materiales", icon = "material", rarity = "rara", desc = "Cae de enemigos de la costa.", usable = false },
} :: { [string]: Item }

------------------------------------------------------------------ Premios
export type DailyReward = { day: number, kind: string, amount: number, item: string?, itemAmount: number?, label: string, color: string }

Config.Daily = {
	{ day = 1, kind = "gold", amount = 100, label = "ORO", color = "green" },
	{ day = 2, kind = "gems", amount = 2, label = "GEMAS", color = "blue" },
	{ day = 3, kind = "item", amount = 1, item = "xp10", label = "Poción de XP (10 min) x1", color = "purple" },
	{ day = 4, kind = "gold", amount = 300, label = "ORO", color = "gold" },
	{ day = 5, kind = "item", amount = 1, item = "llave_dorada", label = "Llave Dorada x1", color = "pink" },
	{ day = 6, kind = "gems", amount = 5, label = "GEMAS", color = "orange" },
	{ day = 7, kind = "gems", amount = 10, item = "xp15", itemAmount = 2, label = "Poción de XP (15 min) x2", color = "red" },
} :: { DailyReward }

-- (placeholder) recompensas por tiempo jugado seguido
Config.TimeRewards = {
	{ minutes = 5, kind = "gold", amount = 150 },
	{ minutes = 10, kind = "gems", amount = 3 },
	{ minutes = 20, kind = "gold", amount = 500 },
	{ minutes = 30, kind = "gems", amount = 8 },
	{ minutes = 45, kind = "gold", amount = 1500 },
	{ minutes = 60, kind = "gems", amount = 20 },
}

------------------------------------------------------------------ Modos
Config.Bosses = {
	{ id = "capitan_ceniza", name = "Capitán de Ceniza", level = 5 },
	{ id = "tirano_brasa", name = "Tirano de Brasa", level = 10 },
}

------------------------------------------------------------------ Habilidades (teclas 1 a 4)
-- (placeholder) nombres, niveles y enfriamientos inventados
Config.Abilities = {
	{ slot = 1, name = "Tajo Ígneo", desc = "Un tajo de fuego que daña en línea recta.", level = 1, cooldown = 3, color = "red", icon = "flame" },
	{ slot = 2, name = "Onda de Choque", desc = "Empuja y aturde a los enemigos cercanos.", level = 5, cooldown = 6, color = "blue", icon = "shield" },
	{ slot = 3, name = "Salto Relámpago", desc = "Te lanza hacia delante a gran velocidad.", level = 10, cooldown = 8, color = "gold", icon = "bolt" },
	{ slot = 4, name = "Furia", desc = "Aumenta tu daño durante unos segundos.", level = 20, cooldown = 20, color = "purple", icon = "sword" },
}

------------------------------------------------------------------ Bienvenida
Config.Tips = {
	{ icon = "sword", color = "purple", title = "1 • Combate", text = "Derrota a los enemigos de la isla para ganar oro, gemas y experiencia." },
	{ icon = "upgrades", color = "green", title = "2 • Sube de nivel", text = "Al subir de nivel desbloqueas habilidades. Úsalas con las teclas 1 a 4." },
	{ icon = "waves", color = "blue", title = "3 • Oleadas y jefes", text = "Abre MODOS para entrar a oleadas o enfrentarte a un jefe." },
	{ icon = "gems", color = "gold", title = "4 • Tienda", text = "Cambia oro por gemas, compra pociones de XP y mira los pases." },
}

-- Ofertas de la Tienda. period: "once" (única), "flash" (cada 4 h), "daily" (cada día).
-- currency: "robux" | "gems" | "gold". productId 0 = demo (sin cobro real).
Config.Offers = {
	{ id = "starter", period = "once", limit = 1, name = "Pack de Inicio", tag = "ÚNICA VEZ", color = "hudShop", currency = "robux", price = 149, was = 399, productId = 0,
		give = { { kind = "gold", amount = 5000 }, { kind = "gems", amount = 50 }, { kind = "item", item = "xp10", amount = 2 } } },

	{ id = "flash_xp", period = "flash", limit = 2, name = "Doble XP Relámpago", tag = "RELÁMPAGO", color = "purple", currency = "gems", price = 70, was = 110,
		give = { { kind = "item", item = "xp15", amount = 2 } } },
	{ id = "flash_gold", period = "flash", limit = 3, name = "Saco de Oro", tag = "RELÁMPAGO", color = "gold", currency = "gems", price = 18, was = 30,
		give = { { kind = "gold", amount = 6000 } } },
	{ id = "flash_keys", period = "flash", limit = 2, name = "Llaves Doradas", tag = "RELÁMPAGO", color = "pink", currency = "gems", price = 45, was = 75,
		give = { { kind = "item", item = "llave_dorada", amount = 3 } } },

	{ id = "gems_s", period = "daily", limit = 3, name = "Bolsa de Gemas", color = "green", currency = "robux", price = 99, was = 149, productId = 0,
		give = { { kind = "gems", amount = 120 } } },
	{ id = "gems_m", period = "daily", limit = 2, name = "Cofre de Gemas", color = "blue", currency = "robux", price = 249, was = 399, productId = 0,
		give = { { kind = "gems", amount = 350 } } },
	{ id = "gold_m", period = "daily", limit = 3, name = "Tesoro de Oro", color = "orange", currency = "gems", price = 25, was = 40,
		give = { { kind = "gold", amount = 8000 } } },
	{ id = "gold_l", period = "daily", limit = 1, name = "Montaña de Oro", color = "gold", currency = "gems", price = 90, was = 150,
		give = { { kind = "gold", amount = 30000 } } },
	{ id = "potions", period = "daily", limit = 2, name = "Pack de Pociones", color = "purple", currency = "gems", price = 110, was = 165,
		give = { { kind = "item", item = "xp10", amount = 3 }, { kind = "item", item = "xp15", amount = 1 } } },
	{ id = "materials", period = "daily", limit = 2, name = "Kit de Materiales", color = "blue", currency = "gold", price = 4000, was = 6000,
		give = { { kind = "item", item = "hierro", amount = 20 }, { kind = "item", item = "escama", amount = 5 } } },
	{ id = "accessory", period = "daily", limit = 1, name = "Anillo de Brasa", color = "pink", currency = "gems", price = 60, was = 90,
		give = { { kind = "item", item = "anillo_brasa", amount = 1 } } },
	{ id = "fruit", period = "daily", limit = 1, name = "Fruta de Brasa", color = "orange", currency = "gems", price = 150, was = 220,
		give = { { kind = "item", item = "fruta_brasa", amount = 1 } } },
	{ id = "mix", period = "daily", limit = 1, name = "Pack Aventurero", color = "hudPurple", currency = "robux", price = 199, was = 349, productId = 0,
		give = { { kind = "gold", amount = 10000 }, { kind = "gems", amount = 120 }, { kind = "item", item = "xp15", amount = 2 } } },
}

return Config
]===] },
	{ "UI/Fx", [===[
--!nonstrict
-- Fx: efectos "juicy" hechos con UI (confeti, textos flotantes, destello).

local Util = require(script.Parent.Util)
local Theme = require(script.Parent.Theme)

local Fx = {}

local CONFETTI = {
	Color3.fromRGB(255, 214, 0),
	Color3.fromRGB(255, 80, 218),
	Color3.fromRGB(70, 214, 255),
	Color3.fromRGB(139, 255, 40),
	Color3.fromRGB(255, 88, 96),
}

-- Confeti que sale del centro de "parent" (un GuiObject cualquiera).
function Fx.confetti(parent, count, colors)
	if Util.Flags.ReduceMotion then
		return
	end
	colors = colors or CONFETTI
	for _ = 1, count or 24 do
		local piece = Util.New("Frame", {
			BackgroundColor3 = colors[math.random(1, #colors)],
			Size = UDim2.fromOffset(math.random(8, 14), math.random(8, 14)),
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Rotation = math.random(0, 360),
			ZIndex = 90,
			Parent = parent,
		}, { Util.corner(3) })
		local angle = math.random() * math.pi * 2
		local dist = math.random(90, 280)
		local target = UDim2.new(0.5, math.cos(angle) * dist, 0.5, math.sin(angle) * dist + math.random(40, 140))
		Util.tween(piece, TweenInfo.new(0.9 + math.random() * 0.5, Enum.EasingStyle.Quart, Enum.EasingDirection.Out), {
			Position = target,
			Rotation = piece.Rotation + math.random(-320, 320),
		})
		Util.tween(piece, TweenInfo.new(0.45, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, 0.9), {
			BackgroundTransparency = 1,
		}, function()
			piece:Destroy()
		end)
	end
end

-- Texto que sube y se desvanece ("+250").
function Fx.floatText(parent, text, color, position)
	if Util.Flags.ReduceMotion then
		return
	end
	local lbl = Util.label({
		Text = text,
		TextSize = 26,
		TextColor3 = color or Theme.Gold,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = position or UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(160, 34),
		ZIndex = 95,
		Parent = parent,
	}, 3)
	local start = lbl.Position
	Util.tween(lbl, TweenInfo.new(0.9, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		Position = UDim2.new(start.X.Scale, start.X.Offset, start.Y.Scale, start.Y.Offset - 46),
	})
	Util.tween(lbl, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, 0.6), {
		TextTransparency = 1,
	}, function()
		lbl:Destroy()
	end)
end

-- Destello blanco rápido sobre un GuiObject (aparece y se apaga).
function Fx.flash(gui, corner)
	if Util.Flags.ReduceMotion then
		return
	end
	local f = Util.New("Frame", {
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0.35,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 80,
		Parent = gui,
	}, { Util.corner(corner or 14) })
	Util.tween(f, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { BackgroundTransparency = 1 }, function()
		f:Destroy()
	end)
end

-- Onda circular que se expande y se desvanece (para rangos y desbloqueos).
function Fx.ring(parent, color, position, maxSize, delay)
	if Util.Flags.ReduceMotion then
		return
	end
	local ring = Util.New("Frame", {
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = position or UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(40, 40),
		ZIndex = 85,
		Parent = parent,
	}, { Util.New("UICorner", { CornerRadius = UDim.new(0.5, 0) }) })
	local stroke = Util.stroke(5, color or Theme.Gold)
	stroke.Parent = ring
	task.delay(delay or 0, function()
		if not ring.Parent then
			return
		end
		local info = TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		local size = maxSize or 260
		Util.tween(ring, info, { Size = UDim2.fromOffset(size, size) })
		Util.tween(stroke, info, { Transparency = 1 }, function()
			ring:Destroy()
		end)
	end)
end

-- Sello verde con un tick en la esquina de algo ya comprado (sin animar si ya era tuyo).
function Fx.stamp(root, animated)
	local existing = root:FindFirstChild("OwnedStamp")
	if existing then
		return existing
	end
	local s = Util.New("Frame", {
		Name = "OwnedStamp",
		BackgroundColor3 = Color3.fromRGB(70, 214, 60),
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -8, 0, 8),
		Size = UDim2.fromOffset(34, 34),
		ZIndex = 60,
		Parent = root,
	}, { Util.corner(17), Util.stroke(3) })
	Util.label({ Text = "✔", TextSize = 20, Size = UDim2.fromScale(1, 1), ZIndex = 61, Parent = s }, 2)
	local sc = Util.New("UIScale", { Parent = s })
	if animated and not Util.Flags.ReduceMotion then
		sc.Scale = 0
		Util.tween(sc, TweenInfo.new(0.45, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 })
	end
	return s
end

-- Un único UIScale por elemento para efectos (así rebotes y entradas no se pisan).
function Fx.scaleOf(gui)
	local sc = gui:FindFirstChild("FxScale")
	if not sc then
		sc = Util.New("UIScale", { Name = "FxScale", Parent = gui })
	end
	return sc
end

-- Desbloqueo de una tarjeta (Surface): rebote, destello, sello, texto flotante y confeti.
function Fx.unlock(surface, text, confettiCount, delay, noStamp)
	task.delay(delay or 0, function()
		if not surface.Root.Parent then
			return
		end
		local sc = Fx.scaleOf(surface.Root)
		Util.pop(sc, 1.1)
		Fx.flash(surface.Face, 20)
		if not noStamp then
			Fx.stamp(surface.Root, true)
		end
		Fx.floatText(surface.Root, text or "¡DESBLOQUEADO!", Theme.Gold, UDim2.new(0.5, 0, 0.3, 0))
		if confettiCount and confettiCount > 0 then
			Fx.confetti(surface.Root, confettiCount)
		end
	end)
end

return Fx
]===] },
	{ "UI/Icons", [===[
--!nonstrict
-- Icons: nombre -> icono. Orden de búsqueda:
--   1) Icons.Ids      : tus propias imágenes (rbxassetid://...). Vacío = se salta.
--   2) Icons.Art      : imágenes del kit "Folk Stud" (tienda, rango, estrella, flecha, espada).
--   3) Icons.Glyphs   : iconos vectoriales dibujados con Frames (kit "Folk Stud").
--   4) Emojis         : los iconos propios de modos, premios, gemas y mochila (y reservas).

local Theme = require(script.Parent.Theme)
local Util = require(script.Parent.Util)
local Glyphs = require(script.Parent.Components.Glyphs)

local Icons = {}

-- 1) Tus imágenes (opcional). Ejemplo: gems = "rbxassetid://123456".
Icons.Ids = {}

-- 2) Imágenes del kit Folk Stud
Icons.Art = {
	shop = "rbxassetid://79989192301898",
	rank = "rbxassetid://15254183826",
	star = "rbxassetid://140461427372196",
	arrow = "rbxassetid://133041450497410",
	sword = "rbxassetid://124012017159848",
}

-- 3) Iconos vectoriales: nombre = { glyph, paleta por defecto }
Icons.GlyphSpecs = {
	gold = { "coin", "gold" },
	upgrades = { "upgrade", "green" },
	index = { "index", "hudBlue" },
	abilities = { "fruit", "orange" },
	fruit = { "fruit", "orange" },
	home = { "home", "pink" },
	settings = { "settings", "crimson" },
	potion_purple = { "potion", "purple" },
	potion_blue = { "potion", "blue" },
	clover_green = { "clover", "green" },
	clover_purple = { "clover", "purple" },
	waves = { "waves", "hudBlue" },
	boss = { "boss", "red" },
	crown = { "crown", "purple" },
	-- emblemas de rango
	rank_novato = { "rank_novato", "gray" },
	rank_aprendiz = { "rank_aprendiz", "green" },
	rank_guerrero = { "rank_guerrero", "red" },
	rank_veterano = { "rank_veterano", "hudBlue" },
	rank_maestro = { "rank_maestro", "purple" },
	rank_elite = { "rank_elite", "blue" },
	rank_leyenda = { "rank_leyenda", "gold" },
	rank_campeon = { "rank_campeon", "orange" },
	rank_mitico = { "rank_mitico", "pink" },
	rank_divino = { "rank_divino", "amber" },
}

-- 4) Emojis (gemas, modos, premios y mochila son los iconos propios que se mantienen)
Icons.Emojis = {
	gems = "💎",
	backpack = "🎒",
	modes = "⚔️",
	rewards = "🎁",
	key = "🔑",
	accessory = "💍",
	material = "🪨",
	lock = "🔒",
	check = "✅",
	timer = "⏱️",
	flame = "🔥",
	bolt = "⚡",
	shield = "🛡️",
}

local function without(props, key)
	local copy = {}
	for k, v in props do
		if k ~= key then
			copy[k] = v
		end
	end
	return copy
end

-- Devuelve un GuiObject (ImageLabel, vector o TextLabel). Props: Size, Position, AnchorPoint,
-- ZIndex, LayoutOrder, Parent, Name y Palette (para iconos vectoriales).
function Icons.new(name, props)
	props = props or {}

	local custom = Icons.Ids[name]
	local art = Icons.Art[name]
	local image = nil
	if custom and custom ~= "" then
		image = custom
	elseif art then
		image = art
	end
	if image then
		local merged = without(props, "Palette")
		merged.Name = merged.Name or ("Icon_" .. name)
		merged.Image = image
		merged.ScaleType = Enum.ScaleType.Fit
		return Util.New("ImageLabel", merged)
	end

	local spec = Icons.GlyphSpecs[name]
	if spec then
		local glyphProps = table.clone(props)
		glyphProps.Palette = Theme.palette(props.Palette or spec[2])
		glyphProps.Name = glyphProps.Name or ("Icon_" .. name)
		return Glyphs.new(spec[1], glyphProps)
	end

	local merged = without(props, "Palette")
	merged.Name = merged.Name or ("Icon_" .. name)
	merged.Text = Icons.Emojis[name] or "?"
	merged.TextScaled = true
	merged.FontFace = Font.fromEnum(Enum.Font.GothamBold)
	return Util.New("TextLabel", merged)
end

return Icons
]===] },
	{ "UI/Offers", [===[
--!nonstrict
-- Offers: lógica pura de las ofertas de la Tienda (sin interfaz).
--   · "once"  : se compra una sola vez (Pack de Inicio)
--   · "flash" : rotan cada 4 horas (una oferta relámpago)
--   · "daily" : rotan cada día (tres ofertas del pool)
-- Qué se compró se guarda en State "offers" = { [id] = { n = compras, p = periodo } }.
-- El servidor es la autoridad: el cliente solo muestra y pide comprar.

local Config = require(script.Parent.Config)
local State = require(script.Parent.State)
local Util = require(script.Parent.Util)

local Offers = {}

local PERIOD_SECONDS = { once = 0, flash = 4 * 3600, daily = 24 * 3600 }

function Offers.periodKey(offer, now)
	local len = PERIOD_SECONDS[offer.period] or 0
	if len == 0 then
		return 0
	end
	return (now or os.time()) // len
end

-- Cuándo se renueva (os.time) o nil si no caduca.
function Offers.endsAt(offer, now)
	local len = PERIOD_SECONDS[offer.period] or 0
	if len == 0 then
		return nil
	end
	return ((now or os.time()) // len + 1) * len
end

function Offers.find(id)
	for _, o in Config.Offers do
		if o.id == id then
			return o
		end
	end
	return nil
end

function Offers.bought(offer)
	local rec = State.get("offers")[offer.id]
	if rec and rec.p == Offers.periodKey(offer) then
		return rec.n
	end
	return 0
end

function Offers.remaining(offer)
	return math.max((offer.limit or 1) - Offers.bought(offer), 0)
end

function Offers.discount(offer)
	return math.floor((1 - offer.price / offer.was) * 100 + 0.5)
end

local function pick(group, count, seed)
	local rng = Random.new(seed)
	local pool = table.clone(group)
	local out = {}
	for _ = 1, math.min(count, #pool) do
		table.insert(out, table.remove(pool, rng:NextInteger(1, #pool)))
	end
	return out
end

-- Ofertas visibles ahora: las únicas, 1 relámpago y 3 del día (estables durante su periodo).
function Offers.active(now)
	now = now or os.time()
	local once, flash, daily = {}, {}, {}
	for _, o in Config.Offers do
		if o.period == "once" then
			table.insert(once, o)
		elseif o.period == "flash" then
			table.insert(flash, o)
		else
			table.insert(daily, o)
		end
	end
	local list = {}
	for _, o in once do
		table.insert(list, o)
	end
	for _, o in pick(flash, 1, (now // PERIOD_SECONDS.flash) * 7919 + 1) do
		table.insert(list, o)
	end
	for _, o in pick(daily, 3, (now // PERIOD_SECONDS.daily) * 104729 + 13) do
		table.insert(list, o)
	end
	return list
end

function Offers.icon(offer)
	local g = offer.give[1]
	if g.kind == "item" then
		return Config.Items[g.item].icon
	end
	return g.kind
end

function Offers.currencyIcon(offer)
	if offer.currency == "gold" or offer.currency == "gems" then
		return offer.currency
	end
	return nil
end

function Offers.priceText(offer, price)
	price = price or offer.price
	if offer.currency == "robux" then
		return "R$ " .. price
	end
	return Util.format(price)
end

function Offers.giveLines(offer)
	local lines = {}
	for _, g in offer.give do
		if g.kind == "gold" then
			table.insert(lines, "+" .. Util.format(g.amount) .. " oro")
		elseif g.kind == "gems" then
			table.insert(lines, "+" .. Util.format(g.amount) .. " gemas")
		else
			table.insert(lines, "x" .. g.amount .. " " .. Config.Items[g.item].name)
		end
	end
	return lines
end

-- Entrega el contenido (modo demo; en el juego real lo hace el servidor).
function Offers.grant(offer)
	for _, g in offer.give do
		if g.kind == "gold" or g.kind == "gems" then
			State.set(g.kind, State.get(g.kind) + g.amount)
		else
			State.addItem(g.item, g.amount)
		end
	end
end

return Offers
]===] },
	{ "UI/Perks", [===[
--!nonstrict
-- Perks: cálculo (solo para MOSTRAR) de las bonificaciones activas: rango + pases + mejoras.
-- El servidor aplica las reales; esto solo refleja lo mismo en pantalla.

local Config = require(script.Parent.Config)
local State = require(script.Parent.State)

local Perks = {}

function Perks.rankIndex(id)
	for i, rank in Config.Ranks do
		if rank.id == id then
			return i
		end
	end
	return 1
end

function Perks.rank()
	return Config.Ranks[Perks.rankIndex(State.get("rank"))]
end

function Perks.nextRank()
	return Config.Ranks[Perks.rankIndex(State.get("rank")) + 1]
end

function Perks.upgradeLevel(id)
	return State.get("upgrades")[id] or 0
end

function Perks.upgradeCost(def, level)
	return math.floor(def.baseCost * def.growth ^ level + 0.5)
end

-- Suma de los efectos de las mejoras compradas.
local function upgradeEffects()
	local fx = { xpMult = 1, goldMult = 1, gemMult = 1, potionDuration = 1, luck = 0, rankDiscount = 0 }
	for _, def in Config.Upgrades do
		local amount = def.perLevel * Perks.upgradeLevel(def.id)
		if def.field == "luck" or def.field == "rankDiscount" then
			fx[def.field] += amount
		else
			fx[def.field] += amount
		end
	end
	return fx
end

-- Totales que ve el jugador: { gold, gems, luck (%), xp, potion, discount (0-1) }
function Perks.totals()
	local rank = Perks.rank()
	local passes = State.get("passes")
	local fx = upgradeEffects()
	return {
		gold = rank.goldMult * (passes.gold2 and 2 or 1) * fx.goldMult,
		gems = rank.gemMult * (passes.gems2 and 2 or 1) * fx.gemMult,
		luck = rank.luck + (passes.luck1 and 10 or 0) + (passes.luck2 and 25 or 0) + fx.luck * 100,
		xp = fx.xpMult,
		potion = fx.potionDuration,
		discount = fx.rankDiscount,
	}
end

-- Coste de subir a "rank" con el descuento de Negociante.
function Perks.rankCost(rank)
	local d = Perks.totals().discount
	return math.floor(rank.gold * (1 - d) + 0.5), math.floor(rank.gems * (1 - d) + 0.5)
end

function Perks.mult(n)
	return tostring(math.floor(n * 100 + 0.5) / 100)
end

function Perks.percent(n)
	return tostring(math.floor(n * 10 + 0.5) / 10)
end

return Perks
]===] },
	{ "UI/Responsive", [===[
--!nonstrict
-- Responsive: tamaño de pantalla, orientación y escalas para PC / móvil / tablet / consola.

local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Util = require(script.Parent.Util)

local Responsive = {}
Responsive.Changed = Util.Signal()

local sizeConn = nil
local guiConn = nil
local trackedGui = nil

local function viewport()
	-- El tamaño real del espacio de UI es el del ScreenGui (incluye DPI y bordes seguros).
	if trackedGui and trackedGui.AbsoluteSize.X > 100 and trackedGui.AbsoluteSize.Y > 100 then
		return trackedGui.AbsoluteSize
	end
	local cam = Workspace.CurrentCamera
	if cam and cam.ViewportSize.X > 100 and cam.ViewportSize.Y > 100 then
		return cam.ViewportSize
	end
	return Vector2.new(1280, 720)
end

-- UIManager llama a esto con el ScreenGui para medir el espacio de UI real.
function Responsive.setGui(gui)
	trackedGui = gui
	if guiConn then
		guiConn:Disconnect()
	end
	guiConn = gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		Responsive.Changed:Fire()
	end)
	Responsive.Changed:Fire()
end

function Responsive.viewport()
	return viewport()
end

function Responsive.isPortrait()
	local v = viewport()
	return v.Y > v.X * 1.05
end

function Responsive.isTouch()
	return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
end

-- Escala para que una ventana de diseño "design" (px) quepa en pantalla con margen.
function Responsive.fit(design, margin)
	local v = viewport()
	local m = margin or 0.04
	local s = math.min(v.X * (1 - 2 * m) / design.X, v.Y * (1 - 2 * m) / design.Y)
	return math.clamp(s, 0.2, 1.6)
end

-- Escala del HUD (referencia 1280x720 en horizontal, 480 de ancho en vertical).
function Responsive.hudScale()
	local v = viewport()
	local base
	if Responsive.isPortrait() then
		base = math.clamp(v.X / 480, 0.6, 1.3)
	else
		base = math.clamp(v.Y / 720, Responsive.isTouch() and 0.8 or 0.62, 1.4)
	end
	return base * Util.Flags.UIScaleMul
end

local function connectCamera()
	if sizeConn then
		sizeConn:Disconnect()
	end
	local cam = Workspace.CurrentCamera
	if cam then
		sizeConn = cam:GetPropertyChangedSignal("ViewportSize"):Connect(function()
			Responsive.Changed:Fire()
		end)
	end
end

connectCamera()
Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
	connectCamera()
	Responsive.Changed:Fire()
end)

return Responsive
]===] },
	{ "UI/Screens/Abilities", [===[
--!nonstrict
-- Habilidades: las 4 habilidades, sus teclas y el nivel que las desbloquea.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Kit = require(script.Parent.Parent.Components.Kit)

local Abilities = { Id = "Abilities" }

function Abilities.Build()
	local win = Window.new({
		Id = Abilities.Id,
		Title = "HABILIDADES",
		Subtitle = "Úsalas con las teclas 1 a 4 o tocando los botones de abajo.",
		Color = "orange",
		Landscape = Vector2.new(860, 600),
		Portrait = Vector2.new(620, 900),
	})
	local grid = Kit.grid(win.Body, 1, 200, 16)
	local cards = {}

	for i, ab in Config.Abilities do
		local c = Surface.new({ Color = "dark", Radius = 20, Lip = 6, LayoutOrder = i, Parent = grid.Frame })
		local iconBox = Surface.new({ Color = ab.color, Size = UDim2.fromOffset(88, 88), Position = UDim2.fromOffset(16, 16), Radius = 18, Lip = 5, Parent = c.Face })
		Icons.new(ab.icon, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.46), Size = UDim2.fromOffset(52, 52), ZIndex = 3, Parent = iconBox.Face })
		local key = Util.New("Frame", { BackgroundColor3 = Theme.Gold, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(16, 16), Size = UDim2.fromOffset(32, 32), ZIndex = 6, Parent = c.Face }, { Util.corner(16), Util.stroke(3) })
		Util.label({ Text = tostring(ab.slot), TextSize = 20, TextColor3 = Color3.new(0, 0, 0), Size = UDim2.fromScale(1, 1), ZIndex = 7, Parent = key }, 0)

		local name = Util.label({ Text = ab.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(118, 18), Size = UDim2.new(1, -130, 0, 34), Parent = c.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 30, MinTextSize = 10, Parent = name })
		local desc = Util.label({ Text = ab.desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(118, 56), Size = UDim2.new(1, -130, 0, 54), Parent = c.Face }, 2)
		Util.New("UITextSizeConstraint", { MaxTextSize = 17, MinTextSize = 8, Parent = desc })
		Util.label({ Text = "Enfriamiento: " .. ab.cooldown .. " s", TextSize = 16, TextColor3 = Theme.Cyan, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(16, 118), Size = UDim2.new(1, -32, 0, 22), Parent = c.Face }, 2.5)

		local status = Kit.tag(c.Face, "", "green", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -14), Size = UDim2.new(1, -32, 0, 40) })
		local statusLabel = status.Face:FindFirstChildOfClass("TextLabel")
		cards[i] = { surface = c, status = status, label = statusLabel, ab = ab }
	end

	local function refresh()
		for _, c in cards do
			local unlocked = State.get("level") >= c.ab.level
			c.label.Text = unlocked and "¡DESBLOQUEADA!" or ("SE DESBLOQUEA EN EL NIVEL " .. c.ab.level)
			c.status:SetColor(unlocked and "green" or "gray")
		end
	end
	State.Changed:Connect(function(key)
		if key == "level" then
			refresh()
		end
	end)
	win.Opened:Connect(refresh)
	win.OrientationChanged:Connect(function(isPortrait)
		if isPortrait then
			grid.set(1, 170)
		else
			grid.set(2, 200)
		end
	end)
	refresh()
	return win
end

return Abilities
]===] },
	{ "UI/Screens/HUD", [===[
--!nonstrict
-- HUD v2: todo vive en un "escenario" con una sola escala, así los márgenes son siempre
-- los mismos y nada se solapa a ningún tamaño de pantalla.
--   · raíles laterales (5 + 5): botones de color, uno por función
--   · arriba derecha: monedas + rango (+ potenciador de XP si hay)
--   · arriba centro: objetivo   · abajo izquierda: bonificaciones
--   · abajo centro: habilidades 1-4 y barra de XP

local UserInputService = game:GetService("UserInputService")

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Responsive = require(script.Parent.Parent.Responsive)
local Actions = require(script.Parent.Parent.Actions)
local Perks = require(script.Parent.Parent.Perks)
local Sound = require(script.Parent.Parent.Sound)
local Fx = require(script.Parent.Parent.Fx)
local Toast = require(script.Parent.Parent.Toast)
local UIManager = require(script.Parent.Parent.UIManager)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)

local HUD = {}

-- Medidas de diseño (unidades del escenario; la escala la pone Responsive.hudScale)
local TILE, GAP, M = 64, 8, 16 -- botón lateral, separación, margen a los bordes
local RAIL_H = 5 * TILE + 4 * GAP
local RAIL_DY = 36 -- los raíles bajan un poco para dejar sitio a la pila de arriba
local CLUSTER_W, WALLET_H, RANK_H, BOOST_H = 208, 88, 60, 26
local CLUSTER_H = WALLET_H + 8 + RANK_H
local BOTTOM_W, SLOT, SLOT_GAP, XP_H = 340, 64, 10, 30

local INK = Color3.new(1, 1, 1)
local SOFT = Color3.fromRGB(236, 228, 255)
local TRACK = Color3.fromRGB(14, 14, 20)

local function label(props, stroke)
	return Util.label(props, stroke or 2.5)
end

-- Panel de color (con tacos muy sutiles; los oscuros no llevan tacos).
local function panel(opts)
	opts.Color = opts.Color or "night"
	opts.StudAlpha = opts.StudAlpha or 0.88
	opts.Stroke = opts.Stroke or 2.5
	if opts.Lip == nil then
		opts.Lip = 4
	end
	return Surface.new(opts)
end

function HUD.build(layer)
	local stage = Util.New("Frame", { Name = "HudStage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = layer })
	local stageScale = Util.New("UIScale", { Parent = stage })
	local W, H, S = 1280, 720, 1

	------------------------------------------------------------ monedas que vuelan a la cartera
	local function flyCoins(iconName, target, amount)
		if Util.Flags.ReduceMotion or not target.Parent then
			return
		end
		local count = math.clamp(math.floor(math.log10(math.max(amount, 1))) + 3, 3, 8)
		local ox, oy = W / 2, H / 2
		local tx = (target.AbsolutePosition.X + target.AbsoluteSize.X / 2 - stage.AbsolutePosition.X) / S
		local ty = (target.AbsolutePosition.Y + target.AbsoluteSize.Y / 2 - stage.AbsolutePosition.Y) / S
		for i = 1, count do
			local coin = Icons.new(iconName, {
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromOffset(ox + math.random(-70, 70), oy + math.random(-40, 40)),
				Size = UDim2.fromOffset(30, 30),
				ZIndex = 70,
				Parent = stage,
			})
			task.delay(i * 0.06, function()
				if not coin.Parent then
					return
				end
				Util.tween(coin, TweenInfo.new(0.65, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {
					Position = UDim2.fromOffset(tx, ty),
					Size = UDim2.fromOffset(16, 16),
				}, function()
					coin:Destroy()
				end)
			end)
		end
	end

	------------------------------------------------------------ raíles laterales
	local tiles = {}
	local keyed = {} -- [Enum.KeyCode] = definición del botón
	local function open(def)
		if def.data then
			UIManager.open(def.id, def.data)
		else
			UIManager.toggle(def.id)
		end
	end

	local function rail(name, defs)
		local frame = Util.New("Frame", {
			Name = name,
			BackgroundTransparency = 1,
			Size = UDim2.fromOffset(TILE, RAIL_H),
			Parent = stage,
		}, { Util.list(GAP) })
		for i, def in defs do
			local t = Button.new({
				Name = "Tile_" .. def.label,
				Text = def.label,
				Icon = def.icon,
				IconPalette = def.color,
				Layout = "stack",
				IconSize = 34,
				HoverSound = "hover",
				TextSize = 12,
				TextColor = INK,
				TextStroke = 2,
				Color = def.color,
				StudAlpha = 0.88,
				Radius = 14,
				Lip = 4,
				Size = UDim2.fromOffset(TILE, TILE),
				LayoutOrder = i,
				Parent = frame,
				OnClick = function()
					open(def)
				end,
			})
			tiles[def.label] = t
			if def.key then
				keyed[Enum.KeyCode[def.key]] = def
				if not Responsive.isTouch() then
					local kb = Util.New("Frame", { BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.5, Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(16, 16), ZIndex = 8, Parent = t.Face }, { Util.corner(5) })
					label({ Text = def.key, FontFace = Theme.Fonts.Bold, TextSize = 11, Size = UDim2.fromScale(1, 1), ZIndex = 9, Parent = kb }, 0)
				end
			end
		end
		return frame
	end

	local railLeft = rail("RailLeft", {
		{ id = "Shop", label = "TIENDA", key = "T", icon = "shop", color = "hudShop" },
		{ id = "Ranks", label = "RANGO", key = "R", icon = "rank", color = "hudPurple" },
		{ id = "Upgrades", label = "MEJORAS", key = "U", icon = "upgrades", color = "green" },
		{ id = "Index", label = "ÍNDICE", key = "I", icon = "index", color = "hudBlue" },
		{ id = "Inventory", label = "MOCHILA", key = "B", icon = "backpack", color = "amber" },
	})
	railLeft.AnchorPoint = Vector2.new(0, 0.5)
	local railRight = rail("RailRight", {
		{ id = "Inventory", label = "FRUTAS", key = "F", icon = "fruit", color = "orange", data = { category = "frutas" } },
		{ id = "Modes", label = "MODOS", key = "M", icon = "modes", color = "purple" },
		{ id = "Rewards", label = "PREMIOS", key = "P", icon = "rewards", color = "amber" },
		{ id = "Welcome", label = "INICIO", key = "H", icon = "home", color = "pink" },
		{ id = "Settings", label = "AJUSTES", key = "O", icon = "settings", color = "crimson" },
	})
	railRight.AnchorPoint = Vector2.new(1, 0.5)

	local function updateRewardsBadge()
		if State.get("dailyClaimedToday") then
			tiles["PREMIOS"]:SetBadge(nil)
		else
			tiles["PREMIOS"]:SetBadge("!")
		end
	end
	updateRewardsBadge()

	local newItems = 0
	local function countItems(inv)
		local n = 0
		for _, c in inv do
			n += c
		end
		return n
	end
	local lastItemTotal = countItems(State.get("inventory"))
	UIManager.OpenChanged:Connect(function(id)
		if id == "Inventory" then
			newItems = 0
			tiles["MOCHILA"]:SetBadge(nil)
		end
	end)

	------------------------------------------------------------ pila arriba a la derecha
	local cluster = Util.New("Frame", {
		Name = "TopRight",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(1, 0),
		Size = UDim2.fromOffset(CLUSTER_W, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = stage,
	}, { Util.list(8, Enum.FillDirection.Vertical, Enum.HorizontalAlignment.Right) })

	-- monedas
	local wallet = panel({ Name = "Wallet", Color = "hudShop", Size = UDim2.fromOffset(CLUSTER_W, WALLET_H), Radius = 18, LayoutOrder = 1, Parent = cluster })
	Util.New("Frame", { Name = "Divider", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.82, Position = UDim2.fromOffset(14, 42), Size = UDim2.new(1, -28, 0, 1), ZIndex = 2, Parent = wallet.Face })
	local function walletRow(iconName, y, key, gainSound)
		local holder = Util.New("Frame", {
			BackgroundTransparency = 1,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromOffset(28, y),
			Size = UDim2.fromOffset(26, 26),
			ZIndex = 3,
			Parent = wallet.Face,
		})
		local iconScale = Util.New("UIScale", { Parent = holder })
		Icons.new(iconName, { Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = holder })
		local value = label({
			Text = Util.format(State.get(key)),
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Right,
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromOffset(50, y),
			Size = UDim2.new(1, -104, 0, 24),
			ZIndex = 3,
			Parent = wallet.Face,
		})
		Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 8, Parent = value })
		local plus = Button.new({
			Name = "Plus",
			Text = "+",
			Color = "green",
			TextColor = Color3.fromRGB(8, 44, 0),
			TextStroke = 0,
			TextSize = 22,
			Size = UDim2.fromOffset(36, 26),
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, -8, 0, y),
			Lip = 3,
			Radius = 9,
			Studs = false,
			ZIndex = 4,
			Parent = wallet.Face,
			OnClick = function()
				UIManager.open("Shop")
			end,
		})
		State.Changed:Connect(function(k, new, old)
			if k ~= key then
				return
			end
			Util.countUp(value, old or 0, new, 0.6)
			if new > (old or 0) and not State.isQuiet() then
				Util.pop(iconScale, 1.3)
				flyCoins(iconName, holder, new - (old or 0))
				Fx.floatText(wallet.Root, "+" .. Util.format(new - (old or 0)), key == "gems" and Theme.Cyan or Theme.Gold, UDim2.new(0.5, 0, 0, 2))
				Sound.play(gainSound, 0.25)
			end
		end)
	end
	walletRow("gold", 22, "gold", "coin")
	walletRow("gems", 62, "gems", "gem")

	-- rango
	local rankChip = panel({ Name = "RankChip", Color = "hudPurple", Size = UDim2.fromOffset(CLUSTER_W, RANK_H), Radius = 18, LayoutOrder = 2, Parent = cluster })
	local emblemHolder = Util.New("Frame", {
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 9, 0.5, -1),
		Size = UDim2.fromOffset(42, 42),
		ZIndex = 3,
		Parent = rankChip.Face,
	})
	local emblemScale = Util.New("UIScale", { Parent = emblemHolder })
	local rankName = label({ TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(60, 7), Size = UDim2.new(1, -72, 0, 19), ZIndex = 3, Parent = rankChip.Face })
	Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 8, Parent = rankName })
	local rankSub = label({ FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = SOFT, Position = UDim2.fromOffset(60, 27), Size = UDim2.new(1, -72, 0, 13), ZIndex = 3, Parent = rankChip.Face }, 1.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 11, MinTextSize = 6, Parent = rankSub })
	local rankTrack = Util.New("Frame", { BackgroundColor3 = TRACK, Position = UDim2.fromOffset(60, 44), Size = UDim2.new(1, -72, 0, 6), ZIndex = 3, Parent = rankChip.Face }, { Util.corner(3) })
	local rankFill = Util.New("Frame", { BackgroundColor3 = Color3.new(1, 1, 1), Size = UDim2.fromScale(0.05, 1), ZIndex = 4, Parent = rankTrack }, { Util.corner(3) })
	local rankFillGrad = Util.gradient(Theme.Palettes.green.top, Theme.Palettes.green.bottom, 90)
	rankFillGrad.Parent = rankFill
	local rankBadge = Util.New("Frame", {
		BackgroundColor3 = Theme.Danger,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(1, -6, 0, 6),
		Size = UDim2.fromOffset(20, 20),
		ZIndex = 9,
		Visible = false,
		Parent = rankChip.Root,
	}, { Util.corner(10), Util.stroke(2) })
	local rankBadgeScale = Util.New("UIScale", { Parent = rankBadge })
	label({ Text = "!", TextSize = 14, Size = UDim2.fromScale(1, 1), ZIndex = 10, Parent = rankBadge }, 1.5)
	local rankHit = Util.New("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = rankChip.Root })
	rankHit.Activated:Connect(function()
		Sound.play("click", 0.4)
		UIManager.open("Ranks")
	end)

	local shownRank = nil
	local function refreshRank()
		local current = Actions.currentRank()
		local nxt = Actions.nextRank()
		rankName.Text = string.upper(current.name)
		rankChip:SetColor(current.color == "gray" and "hudPurple" or current.color)
		if shownRank ~= current.id then
			shownRank = current.id
			for _, c in emblemHolder:GetChildren() do
				if not c:IsA("UIScale") then
					c:Destroy()
				end
			end
			Icons.new("rank_" .. current.id, { Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = emblemHolder })
		end
		if nxt then
			local lvl = State.get("level")
			rankSub.Text = nxt.name .. "  ·  Nv " .. math.min(lvl, nxt.level) .. "/" .. nxt.level
			Util.tween(rankFill, Theme.Tween.Bar, { Size = UDim2.fromScale(math.clamp(lvl / nxt.level, 0.05, 1), 1) })
			local gold, gems = Perks.rankCost(nxt)
			rankBadge.Visible = lvl >= nxt.level and State.get("gold") >= gold and State.get("gems") >= gems
		else
			rankSub.Text = "Rango máximo"
			Util.tween(rankFill, Theme.Tween.Bar, { Size = UDim2.fromScale(1, 1) })
			rankBadge.Visible = false
		end
		tiles["RANGO"]:SetBadge(rankBadge.Visible and "!" or nil)
	end
	refreshRank()
	task.spawn(function()
		while true do
			task.wait(0.9)
			if rankBadge.Visible and Util.isShown(rankBadge) and not Util.Flags.ReduceMotion then
				Util.pop(rankBadgeScale, 1.3)
			end
		end
	end)

	-- potenciador de XP (solo ocupa sitio mientras está activo)
	local boostChip = panel({ Name = "BoostChip", Color = "purple", Size = UDim2.fromOffset(CLUSTER_W, BOOST_H), Radius = 13, Lip = 2, LayoutOrder = 3, Parent = cluster })
	boostChip.Root.Visible = false
	local boostText = label({ TextScaled = true, TextColor3 = Color3.new(1, 1, 1), Size = UDim2.new(1, -16, 1, -6), Position = UDim2.fromOffset(8, 1), ZIndex = 3, Parent = boostChip.Face }, 2)
	Util.New("UITextSizeConstraint", { MaxTextSize = 13, MinTextSize = 7, Parent = boostText })

	------------------------------------------------------------ bonificaciones (abajo izquierda)
	local perks = panel({ Name = "Perks", Color = "hudBlue", AnchorPoint = Vector2.new(0, 1), Size = UDim2.fromOffset(236, 38), Radius = 16, Parent = stage })
	-- La lista va en su propio contenedor: la cara del panel tiene también tacos y brillos
	-- como hijos, y un UIListLayout directo los colocaría a ellos y desplazaría las celdas.
	local perksRow = Util.New("Frame", { Name = "Row", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = perks.Face })
	Util.New("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		Padding = UDim.new(0, 6),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = perksRow,
	})
	local perkLabels = {}
	for i, def in { { "clover_green", "luck" }, { "gold", "gold" }, { "gems", "gems" } } do
		local cell = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(68, 26), LayoutOrder = i, ZIndex = 3, Parent = perksRow })
		Icons.new(def[1], { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 0, 0.5, 0), Size = UDim2.fromOffset(20, 20), ZIndex = 3, Parent = cell })
		local l = label({ TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(24, 2), Size = UDim2.new(1, -24, 1, -4), ZIndex = 3, Parent = cell })
		Util.New("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 7, Parent = l })
		perkLabels[def[2]] = l
	end
	local perksHit = Util.New("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = perks.Root })
	perksHit.Activated:Connect(function()
		Sound.play("click", 0.4)
		UIManager.open("Upgrades")
	end)
	local function refreshPerks()
		local t = Perks.totals()
		perkLabels.luck.Text = "+" .. Perks.percent(t.luck) .. "%"
		perkLabels.gold.Text = "x" .. Perks.mult(t.gold)
		perkLabels.gems.Text = "x" .. Perks.mult(t.gems)
	end
	refreshPerks()

	-- punto rojo en MEJORAS cuando puedes comprar alguna
	local function refreshUpgradeBadge()
		local can = false
		for _, def in Config.Upgrades do
			local level = Perks.upgradeLevel(def.id)
			if level < def.maxLevel and State.get(def.currency) >= Perks.upgradeCost(def, level) then
				can = true
				break
			end
		end
		tiles["MEJORAS"]:SetBadge(can and "!" or nil)
	end
	refreshUpgradeBadge()

	-- el regalo diario sin reclamar da un saltito de vez en cuando
	task.spawn(function()
		while true do
			task.wait(3.2)
			if not State.get("dailyClaimedToday") and Util.isShown(tiles["PREMIOS"].Root) and not Util.Flags.ReduceMotion then
				tiles["PREMIOS"]:Pop()
			end
		end
	end)

	------------------------------------------------------------ objetivo (arriba centro)
	local objective = panel({ Name = "Objective", Color = "dark", AnchorPoint = Vector2.new(0.5, 0), Size = UDim2.fromOffset(330, 46), Radius = 16, Parent = stage })
	label({ Text = "OBJETIVO", FontFace = Theme.Fonts.Bold, TextSize = 10, TextColor3 = Theme.Gold, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(16, 6), Size = UDim2.new(1, -32, 0, 12), ZIndex = 3, Parent = objective.Face }, 0)
	local objectiveText = label({ TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(16, 20), Size = UDim2.new(1, -32, 0, 20), ZIndex = 3, Parent = objective.Face })
	Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 8, Parent = objectiveText })
	local function updateObjective()
		local o = State.get("objective")
		objectiveText.Text = o.title .. "  •  " .. o.sub
	end
	updateObjective()

	------------------------------------------------------------ grupo inferior: habilidades + XP
	local bottom = Util.New("Frame", {
		Name = "Bottom",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(BOTTOM_W, SLOT + 10 + XP_H),
		Parent = stage,
	}, { Util.list(10, Enum.FillDirection.Vertical, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Bottom) })
	local bottomScale = Util.New("UIScale", { Parent = bottom })

	local xpBar = panel({ Name = "XpBar", Size = UDim2.fromOffset(BOTTOM_W, XP_H), Radius = XP_H // 2, Lip = 3, LayoutOrder = 2, Parent = bottom })
	local xpStroke = xpBar.Face:FindFirstChildOfClass("UIStroke")
	local fill = Util.New("CanvasGroup", {
		Name = "Fill",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.05, 1),
		ZIndex = 2,
		Parent = xpBar.Face,
	}, { Util.corner(XP_H // 2) })
	Util.New("Frame", { Name = "Bg", BackgroundColor3 = Color3.new(1, 1, 1), Size = UDim2.fromScale(1, 1), Parent = fill }, { Util.gradient(Theme.Palettes.blue.top, Theme.Palettes.blue.bottom, 90) })
	local xpText = label({ TextScaled = true, Size = UDim2.new(1, -64, 1, -8), Position = UDim2.fromOffset(52, 3), ZIndex = 5, Parent = xpBar.Face }, 1.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 14, MinTextSize = 7, Parent = xpText })

	local bubble = Util.New("Frame", {
		Name = "LevelBubble",
		BackgroundColor3 = Color3.new(1, 1, 1),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0, 16, 0.5, -1),
		Size = UDim2.fromOffset(46, 46),
		ZIndex = 8,
		Parent = xpBar.Root,
	}, { Util.corner(23), Util.stroke(2.5), Util.gradient(Theme.Palettes.gold.top, Theme.Palettes.gold.bottom, 90) })
	local bubbleScale = Util.New("UIScale", { Parent = bubble })
	label({ Text = "NIVEL", FontFace = Theme.Fonts.Bold, TextSize = 8, Position = UDim2.fromOffset(0, 7), Size = UDim2.new(1, 0, 0, 9), ZIndex = 9, Parent = bubble }, 1)
	local levelText = label({ TextScaled = true, Position = UDim2.fromOffset(5, 15), Size = UDim2.new(1, -10, 0, 24), ZIndex = 9, Parent = bubble }, 2)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 9, Parent = levelText })

	local function updateXp(animate)
		local xp, xpMax = State.get("xp"), math.max(State.get("xpMax"), 1)
		local frac = math.clamp(xp / xpMax, 0.05, 1)
		xpText.Text = Util.format(xp) .. " / " .. Util.format(xpMax) .. " XP"
		levelText.Text = tostring(State.get("level"))
		if animate then
			Util.tween(fill, Theme.Tween.Bar, { Size = UDim2.fromScale(frac, 1) })
		else
			fill.Size = UDim2.fromScale(frac, 1)
		end
		if xpStroke then
			xpStroke.Color = (xp / xpMax >= 0.9) and Theme.Gold or Color3.new(0, 0, 0)
		end
	end
	updateXp(false)

	-- habilidades
	local abilityBar = Util.New("Frame", {
		Name = "Abilities",
		BackgroundTransparency = 1,
		Size = UDim2.fromOffset(4 * SLOT + 3 * SLOT_GAP, SLOT),
		LayoutOrder = 1,
		Parent = bottom,
	}, { Util.list(SLOT_GAP, Enum.FillDirection.Horizontal, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Bottom) })
	local slots, cooling = {}, {}
	local function useAbility(slot)
		local ab = Config.Abilities[slot]
		if not ab or cooling[slot] then
			return
		end
		Actions.fire("UseAbility", { slot = slot })
	end

	for i, ab in Config.Abilities do
		local accent = Theme.palette(ab.color).top
		local s = panel({ Name = "Slot" .. i, Color = ab.color, Size = UDim2.fromOffset(SLOT, SLOT), Radius = 14, LayoutOrder = i, Canvas = true, Parent = abilityBar })
		local slotIcon = Icons.new(ab.icon, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.46), Size = UDim2.fromOffset(38, 38), ZIndex = 3, Parent = s.Face })
		local iconScale = Util.New("UIScale", { Parent = slotIcon })
		local keyBadge = Util.New("Frame", { BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.45, Position = UDim2.fromOffset(5, 5), Size = UDim2.fromOffset(18, 18), ZIndex = 6, Parent = s.Face }, { Util.corner(9) })
		label({ Text = tostring(i), FontFace = Theme.Fonts.Bold, TextSize = 12, Size = UDim2.fromScale(1, 1), ZIndex = 7, Parent = keyBadge }, 0)
		keyBadge.Visible = not Responsive.isTouch()

		local cd = Util.New("Frame", { Name = "Cooldown", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.35, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.fromScale(1, 0), ZIndex = 8, Visible = false, Parent = s.Face })
		local cdText = label({ TextSize = 22, Size = UDim2.fromScale(1, 1), ZIndex = 9, Visible = false, Parent = s.Face }, 2)
		local lock = Util.New("Frame", { Name = "Lock", BackgroundColor3 = Color3.fromRGB(16, 16, 24), BackgroundTransparency = 0.12, Size = UDim2.fromScale(1, 1), ZIndex = 10, Parent = s.Face })
		Icons.new("lock", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.38), Size = UDim2.fromOffset(24, 24), ZIndex = 11, Parent = lock })
		label({ Text = "NV. " .. ab.level, TextSize = 11, TextColor3 = SOFT, Position = UDim2.new(0, 0, 1, -22), Size = UDim2.new(1, 0, 0, 16), ZIndex = 11, Parent = lock }, 1.5)

		local tip = panel({ Name = "Tooltip", Color = "dark", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -10), Size = UDim2.fromOffset(220, 80), Radius = 14, ZIndex = 40, Parent = s.Root })
		tip.Root.Visible = false
		local tipName = label({ Text = ab.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(12, 6), Size = UDim2.new(1, -24, 0, 20), ZIndex = 41, Parent = tip.Face })
		Util.New("UITextSizeConstraint", { MaxTextSize = 17, MinTextSize = 8, Parent = tipName })
		local tipDesc = label({ Text = ab.desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(12, 28), Size = UDim2.new(1, -24, 0, 28), ZIndex = 41, Parent = tip.Face }, 0)
		Util.New("UITextSizeConstraint", { MaxTextSize = 12, MinTextSize = 7, Parent = tipDesc })
		local tipInfo = label({ FontFace = Theme.Fonts.Bold, TextSize = 12, TextColor3 = Theme.Cyan, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(12, 58), Size = UDim2.new(1, -24, 0, 14), ZIndex = 41, Parent = tip.Face }, 0)

		local hit = Util.New("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = s.Root })
		hit.Activated:Connect(function()
			useAbility(i)
		end)
		hit.MouseEnter:Connect(function()
			if Responsive.isTouch() then
				return
			end
			if State.get("level") >= ab.level then
				tipInfo.Text = "Enfriamiento: " .. ab.cooldown .. " s"
				tipInfo.TextColor3 = Theme.Cyan
			else
				tipInfo.Text = "Se desbloquea en el nivel " .. ab.level
				tipInfo.TextColor3 = Theme.Danger
			end
			tip.Root.Visible = true
			Util.tween(iconScale, Theme.Tween.Fast, { Scale = 1.1 })
		end)
		hit.MouseLeave:Connect(function()
			tip.Root.Visible = false
			Util.tween(iconScale, Theme.Tween.Fast, { Scale = 1 })
		end)
		slots[i] = { surface = s, cd = cd, cdText = cdText, lock = lock, scale = iconScale }
	end

	local function refreshLocks()
		for i, ab in Config.Abilities do
			local unlocked = State.get("level") >= ab.level
			local was = not slots[i].lock.Visible
			slots[i].lock.Visible = not unlocked
			if unlocked and not was then
				Util.pop(slots[i].scale, 1.4)
				Fx.flash(slots[i].surface.Face, 14)
			end
		end
	end
	refreshLocks()

	State.AbilityCooldown:Connect(function(slot, seconds)
		local sl = slots[slot]
		if not sl or cooling[slot] then
			return
		end
		cooling[slot] = true
		Util.pop(sl.scale, 1.25)
		sl.cd.Visible = true
		sl.cdText.Visible = true
		sl.cd.Size = UDim2.fromScale(1, 1)
		Util.tween(sl.cd, TweenInfo.new(seconds, Enum.EasingStyle.Linear), { Size = UDim2.fromScale(1, 0) })
		task.spawn(function()
			local untilT = os.clock() + seconds
			while os.clock() < untilT do
				sl.cdText.Text = string.format("%.1f", math.max(untilT - os.clock(), 0))
				task.wait(0.1)
			end
			cooling[slot] = false
			sl.cd.Visible = false
			sl.cdText.Visible = false
			Util.pop(sl.scale, 1.3)
			Fx.flash(sl.surface.Face, 14)
		end)
	end)

	UserInputService.InputBegan:Connect(function(input, processed)
		if processed then
			return
		end
		local def = keyed[input.KeyCode]
		if def then
			Sound.play("click", 0.35)
			open(def)
			return
		end
		if input.KeyCode == Enum.KeyCode.Backspace and UIManager.current() then
			UIManager.closeAll()
			return
		end
		local keys = { [Enum.KeyCode.One] = 1, [Enum.KeyCode.Two] = 2, [Enum.KeyCode.Three] = 3, [Enum.KeyCode.Four] = 4 }
		local slot = keys[input.KeyCode]
		if slot and not UIManager.current() then
			useAbility(slot)
		end
	end)

	------------------------------------------------------------ banners de nivel y de rango
	local function banner(width, height, y)
		local holder = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, y), Size = UDim2.fromOffset(width, height), ZIndex = 65, Parent = stage })
		local sc = Util.New("UIScale", { Scale = 0.3, Parent = holder })
		Util.tween(sc, TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 })
		return holder, sc
	end
	local function dismiss(holder, sc, after)
		task.delay(after, function()
			Util.tween(sc, Theme.Tween.Close, { Scale = 0.01 }, function()
				holder:Destroy()
			end)
		end)
	end

	local function veilFlash(alpha)
		local veil = Util.New("Frame", { BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = alpha, Size = UDim2.fromScale(1, 1), ZIndex = 60, Parent = stage })
		Util.tween(veil, TweenInfo.new(0.6, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { BackgroundTransparency = 1 }, function()
			veil:Destroy()
		end)
	end

	local function levelUp(newLevel)
		Sound.play("levelup", 0.6)
		veilFlash(0.9)
		Fx.ring(xpBar.Root, Theme.Gold, UDim2.new(0, 16, 0.5, -1), 170, 0)
		Fx.ring(xpBar.Root, Color3.new(1, 1, 1), UDim2.new(0, 16, 0.5, -1), 130, 0.12)
		local holder, sc = banner(520, 110, 0.3)
		label({ Text = "¡NIVEL " .. newLevel .. "!", TextColor3 = Theme.Gold, TextScaled = true, Size = UDim2.fromScale(1, 1), ZIndex = 66, Parent = holder }, 6)
		Fx.confetti(holder, 34)
		Util.pop(bubbleScale, 1.4)
		dismiss(holder, sc, 2.2)
		for _, ab in Config.Abilities do
			if ab.level == newLevel then
				Toast.show("¡Habilidad nueva: " .. ab.name .. " (tecla " .. ab.slot .. ")!", "reward")
			end
		end
	end

	local function rankUp(rankId)
		local rank = Config.Ranks[Perks.rankIndex(rankId)]
		if not rank then
			return
		end
		Sound.play("rankup", 0.6)
		veilFlash(0.8)
		local holder, sc = banner(460, 140, 0.34)
		local card = panel({ Color = rank.color, Size = UDim2.fromScale(1, 1), Radius = 22, Lip = 6, Parent = holder })
		local emblem = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, -3), Size = UDim2.fromOffset(104, 104), ZIndex = 3, Parent = card.Face })
		Icons.new("rank_" .. rank.id, { Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = emblem })
		local emblemPop = Util.New("UIScale", { Scale = Util.Flags.ReduceMotion and 1 or 0, Parent = emblem })
		task.delay(0.25, function()
			Util.tween(emblemPop, TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 })
			Fx.ring(card.Face, Theme.Gold, UDim2.new(0, 66, 0.5, -3), 230, 0)
			Fx.ring(card.Face, Color3.new(1, 1, 1), UDim2.new(0, 66, 0.5, -3), 190, 0.12)
		end)
		label({ Text = "¡NUEVO RANGO!", FontFace = Theme.Fonts.Bold, TextSize = 16, TextColor3 = Theme.Gold, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(134, 20), Size = UDim2.new(1, -148, 0, 20), ZIndex = 3, Parent = card.Face }, 2.5)
		local nm = label({ Text = string.upper(rank.name), TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(134, 42), Size = UDim2.new(1, -148, 0, 46), ZIndex = 3, Parent = card.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 40, MinTextSize = 12, Parent = nm })
		local ep = label({ Text = rank.epithet, FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(134, 94), Size = UDim2.new(1, -148, 0, 20), ZIndex = 3, Parent = card.Face })
		Util.New("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 7, Parent = ep })
		Fx.confetti(holder, 40)
		dismiss(holder, sc, 3)
	end

	------------------------------------------------------------ estado
	State.Changed:Connect(function(key, new, old)
		if key == "xp" or key == "xpMax" then
			updateXp(true)
			if key == "xp" and old and new > old and not State.isQuiet() then
				Fx.floatText(xpBar.Root, "+" .. Util.format(new - old) .. " XP", Theme.Cyan, UDim2.new(0.5, 0, 0, -4))
			end
		elseif key == "level" then
			updateXp(false)
			refreshLocks()
			refreshRank()
			if old and new > old and not State.isQuiet() then
				levelUp(new)
			end
		elseif key == "rank" then
			refreshRank()
			refreshPerks()
			Util.pop(emblemScale, 1.4)
			Fx.flash(rankChip.Face, 18)
			if old and old ~= new and not State.isQuiet() then
				rankUp(new)
			end
		elseif key == "gold" or key == "gems" then
			refreshRank()
			refreshUpgradeBadge()
		elseif key == "passes" or key == "upgrades" then
			refreshPerks()
			refreshRank()
			refreshUpgradeBadge()
		elseif key == "objective" then
			updateObjective()
			Fx.flash(objective.Face, 16)
		elseif key == "dailyClaimedToday" then
			updateRewardsBadge()
		elseif key == "inventory" then
			local total = countItems(new)
			if total > lastItemTotal and UIManager.current() ~= "Inventory" and not State.isQuiet() then
				newItems += total - lastItemTotal
				tiles["MOCHILA"]:SetBadge(tostring(math.min(newItems, 99)))
				tiles["MOCHILA"]:Pop()
			end
			lastItemTotal = total
		end
	end)

	task.spawn(function()
		while true do
			task.wait(0.5)
			local boost = State.get("xpBoost")
			if boost and boost.endsAt > os.time() then
				boostChip.Root.Visible = true
				boostText.Text = "XP x" .. boost.mult .. "  ·  " .. Util.clock(boost.endsAt - os.time())
			else
				if boost then
					State.set("xpBoost", nil)
				end
				boostChip.Root.Visible = false
			end
		end
	end)

	------------------------------------------------------------ colocación (en unidades del escenario)
	local function layout()
		local v = Responsive.viewport()
		local s = Responsive.hudScale()
		local portrait = Responsive.isPortrait()
		W, H, S = v.X / s, v.Y / s, s
		stage.Size = UDim2.fromOffset(W, H)
		stageScale.Scale = s
		bottomScale.Scale = portrait and 0.88 or 1

		railLeft.Position = UDim2.new(0, M, 0.5, RAIL_DY)
		railRight.Position = UDim2.new(1, -M, 0.5, RAIL_DY)
		bottom.Position = UDim2.new(0.5, 0, 1, -(M + 6))
		objective.Root.Position = UDim2.new(0.5, 0, 0, M)

		-- Si la pantalla es baja, la pila de arriba se aparta del raíl derecho en vez de pisarlo.
		local railTop = H / 2 + RAIL_DY - RAIL_H / 2
		local clash = railTop < M + CLUSTER_H + 8 + BOOST_H + 8
		local clusterX = clash and -(M + TILE + 12) or -M
		cluster.Position = UDim2.new(1, clusterX, 0, M)

		-- Lo que no cabe en pantallas pequeñas se aparta o se oculta en vez de solaparse.
		local railBottom = H / 2 + RAIL_DY + RAIL_H / 2
		local perksX = (railBottom > H - M - 38 - 8) and (M + TILE + 12) or M
		perks.Root.Position = UDim2.new(0, perksX, 1, -M)
		local clusterLeft = W + clusterX - CLUSTER_W
		local bottomLeft = W / 2 - (BOTTOM_W * (portrait and 0.88 or 1)) / 2 - 6
		objective.Root.Visible = not portrait and (W / 2 + 165 < clusterLeft - 8)
		perks.Root.Visible = not portrait and (perksX + 236 + 8 < bottomLeft)
	end
	Responsive.Changed:Connect(layout)
	layout()

	-- entrada: cada grupo se desliza desde su borde
	local function slideIn(frame, dx, dy, delay)
		local final = frame.Position
		frame.Position = UDim2.new(final.X.Scale, final.X.Offset + dx, final.Y.Scale, final.Y.Offset + dy)
		task.delay(delay, function()
			Util.tween(frame, TweenInfo.new(0.6, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = final })
		end)
	end
	Sound.play("whoosh", 0.4)
	slideIn(railLeft, -160, 0, 0.05)
	slideIn(railRight, 160, 0, 0.15)
	slideIn(cluster, 0, -200, 0.25)
	slideIn(objective.Root, 0, -120, 0.3)
	slideIn(perks.Root, -260, 0, 0.35)
	slideIn(bottom, 0, 200, 0.2)

	return stage
end

return HUD
]===] },
	{ "UI/Screens/Index", [===[
--!nonstrict
-- Índice: acceso directo a todas las pantallas, con avisos en las que tienen novedades.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local State = require(script.Parent.Parent.State)
local Perks = require(script.Parent.Parent.Perks)
local UIManager = require(script.Parent.Parent.UIManager)
local Window = require(script.Parent.Parent.Components.Window)
local Button = require(script.Parent.Parent.Components.Button)

local Index = { Id = "Index" }

local TILES = {
	{ id = "Welcome", text = "INICIO", icon = "home", color = "pink" },
	{ id = "Shop", text = "TIENDA", icon = "shop", color = "hudShop" },
	{ id = "Ranks", text = "RANGOS", icon = "rank", color = "hudPurple" },
	{ id = "Upgrades", text = "MEJORAS", icon = "upgrades", color = "green" },
	{ id = "Inventory", text = "MOCHILA", icon = "backpack", color = "amber" },
	{ id = "Abilities", text = "HABILIDADES", icon = "abilities", color = "orange" },
	{ id = "Modes", text = "MODOS", icon = "modes", color = "purple" },
	{ id = "Rewards", text = "PREMIOS", icon = "rewards", color = "amber" },
	{ id = "Settings", text = "AJUSTES", icon = "settings", color = "crimson" },
}

function Index.Build()
	local win = Window.new({
		Id = Index.Id,
		OpenCue = "index_open",
		CloseCue = "index_close",
		Title = "ÍNDICE",
		Color = "hudBlue",
		Landscape = Vector2.new(900, 660),
		Portrait = Vector2.new(620, 900),
	})
	local body = win.Body

	-- La rejilla ocupa el cuerpo entero salvo la línea de ayuda de abajo.
	local gridFrame = Util.New("Frame", {
		Name = "Tiles",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 1, -40),
		Parent = body,
	})
	local layout = Util.New("UIGridLayout", {
		CellPadding = UDim2.fromOffset(14, 14),
		CellSize = UDim2.new(1 / 3, -10, 1 / 3, -10),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = gridFrame,
	})

	local buttons = {}
	for i, tile in TILES do
		buttons[tile.id] = Button.new({
			Name = tile.id,
			Text = tile.text,
			Icon = tile.icon,
			IconPalette = tile.color,
			Layout = "stack",
			IconSize = 64,
			TextSize = 22,
			Color = tile.color,
			LayoutOrder = i,
			Radius = 18,
			Lip = 7,
			Parent = gridFrame,
			OnClick = function()
				UIManager.open(tile.id)
			end,
		})
	end

	-- avisos: premio sin reclamar y rango listo para subir
	local function refresh()
		if State.get("dailyClaimedToday") then
			buttons.Rewards:SetBadge(nil)
		else
			buttons.Rewards:SetBadge("!")
		end
		local nxt = Perks.nextRank()
		local ready = false
		if nxt then
			local gold, gems = Perks.rankCost(nxt)
			ready = State.get("level") >= nxt.level and State.get("gold") >= gold and State.get("gems") >= gems
		end
		buttons.Ranks:SetBadge(ready and "!" or nil)
	end
	win.Opened:Connect(refresh)
	refresh()
	return win
end

return Index
]===] },
	{ "UI/Screens/Inventory", [===[
--!nonstrict
-- Mochila: categorías, rejilla de objetos y panel de detalle.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Actions = require(script.Parent.Parent.Actions)
local Sound = require(script.Parent.Parent.Sound)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Inventory = { Id = "Inventory" }

local RARITY_NAMES = { comun = "COMÚN", rara = "RARO", epica = "ÉPICO", legendaria = "LEGENDARIO" }

function Inventory.Build()
	local win = Window.new({
		Id = Inventory.Id,
		OpenCue = "bag_open",
		CloseCue = "bag_close",
		Title = "INVENTARIO",
		Color = "orange",
		Landscape = Vector2.new(980, 660),
		Portrait = Vector2.new(620, 920),
	})
	local body = win.Body

	local selectedCat = Config.Categories[1].id
	local selectedItem = nil

	local tabDefs = {}
	for _, cat in Config.Categories do
		table.insert(tabDefs, { id = cat.id, text = cat.name, color = cat.color })
	end

	local list, detail, grid, emptyText, scroll
	local render

	local tabs = Kit.tabs(body, tabDefs, function(id)
		selectedCat = id
		selectedItem = nil
		if render then
			render(true)
		end
	end, 0, 50)

	local area = Util.New("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 62), Size = UDim2.new(1, 0, 1, -62), Parent = body })

	list = Surface.new({ Color = "dark", Radius = 20, Lip = 5, Parent = area })
	detail = Surface.new({ Color = "dark", Radius = 20, Lip = 5, Parent = area })

	scroll = Util.New("ScrollingFrame", {
		BackgroundTransparency = 1,
		Size = UDim2.new(1, -16, 1, -20),
		Position = UDim2.fromOffset(8, 10),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollBarThickness = 6,
		Parent = list.Face,
	}, { Util.padding(6) })
	grid = Util.New("UIGridLayout", {
		CellSize = UDim2.fromOffset(92, 92),
		CellPadding = UDim2.fromOffset(10, 10),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = scroll,
	})
	emptyText = Util.label({
		Text = "No tienes objetos de esta categoría todavía",
		TextScaled = true,
		Size = UDim2.new(0.8, 0, 0, 60),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Parent = list.Face,
	}, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 10, Parent = emptyText })
	local emptyIcon = Icons.new("backpack", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0.5, -36), Size = UDim2.fromOffset(84, 84), Parent = list.Face })
	local capacity = Util.label({
		TextSize = 16,
		TextColor3 = Theme.Gold,
		TextXAlignment = Enum.TextXAlignment.Left,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 16, 1, -8),
		Size = UDim2.new(1, -32, 0, 20),
		ZIndex = 5,
		Parent = list.Face,
	}, 2.5)

	-- panel de detalle
	local detailHint = Util.label({
		Text = "Elige un objeto para verlo aquí",
		TextScaled = true,
		Size = UDim2.new(0.8, 0, 0, 60),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Parent = detail.Face,
	}, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 10, Parent = detailHint })

	local content = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = detail.Face })
	local dIconHolder = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 16), Size = UDim2.fromOffset(110, 110), Parent = content })
	local dIconScale = Util.New("UIScale", { Parent = dIconHolder })
	local dName = Util.label({ TextScaled = true, Position = UDim2.fromOffset(12, 134), Size = UDim2.new(1, -24, 0, 34), Parent = content }, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 28, MinTextSize = 10, Parent = dName })
	local dRarity = Util.label({ TextSize = 16, Position = UDim2.fromOffset(12, 170), Size = UDim2.new(1, -24, 0, 22), Parent = content }, 2.5)
	local dDesc = Util.label({ FontFace = Theme.Fonts.Bold, TextScaled = true, Position = UDim2.fromOffset(14, 198), Size = UDim2.new(1, -28, 0, 70), Parent = content }, 2)
	Util.New("UITextSizeConstraint", { MaxTextSize = 18, MinTextSize = 8, Parent = dDesc })
	local dCount = Util.label({ TextSize = 18, TextColor3 = Theme.Gold, Position = UDim2.fromOffset(12, 270), Size = UDim2.new(1, -24, 0, 24), Parent = content }, 2.5)
	local useBtn = Button.new({
		Text = "USAR",
		Color = "green",
		Shine = true,
		TextSize = 26,
		Size = UDim2.new(1, -40, 0, 54),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -18),
		Parent = content,
		OnClick = function()
			if selectedItem then
				Actions.fire("UseItem", { id = selectedItem })
			end
		end,
	})

	local slotRefs = {}
	local function paintSelection()
		for id, ref in slotRefs do
			if ref.stroke then
				if id == selectedItem then
					ref.stroke.Color = Color3.new(1, 1, 1)
					ref.stroke.Thickness = 5
				else
					ref.stroke.Color = ref.baseColor
					ref.stroke.Thickness = ref.baseThickness
				end
			end
		end
	end

	local function showDetail(popIcon)
		if not selectedItem or not Config.Items[selectedItem] then
			content.Visible = false
			detailHint.Visible = true
			return
		end
		local def = Config.Items[selectedItem]
		local n = State.get("inventory")[selectedItem] or 0
		if n <= 0 then
			selectedItem = nil
			content.Visible = false
			detailHint.Visible = true
			return
		end
		detailHint.Visible = false
		content.Visible = true
		for _, c in dIconHolder:GetChildren() do
			if not c:IsA("UIScale") then
				c:Destroy()
			end
		end
		Icons.new(def.icon, { Size = UDim2.fromScale(1, 1), Parent = dIconHolder })
		if popIcon then
			Util.pop(dIconScale, 1.25)
		end
		dName.Text = def.name
		dName.TextColor3 = Theme.Rarity[def.rarity]
		dRarity.Text = RARITY_NAMES[def.rarity]
		dRarity.TextColor3 = Theme.Rarity[def.rarity]
		dDesc.Text = def.desc
		dCount.Text = "Tienes: " .. n
		useBtn.Root.Visible = def.usable
		useBtn:SetText(def.cat == "accesorios" and "EQUIPAR" or "USAR")
	end

	local RARITY_ORDER = { legendaria = 4, epica = 3, rara = 2, comun = 1 }
	local RARITY_PAL = { comun = "green", rara = "blue", epica = "hudPurple", legendaria = "gold" }

	render = function(animate)
		for _, c in scroll:GetChildren() do
			if c:IsA("Frame") then
				c:Destroy()
			end
		end
		slotRefs = {}
		local inv = State.get("inventory")
		local ids = {}
		local total = 0
		for id, n in inv do
			total += n
			local def = Config.Items[id]
			if def and def.cat == selectedCat and n > 0 then
				table.insert(ids, id)
			end
		end
		-- primero lo más raro, luego por nombre
		table.sort(ids, function(a, b)
			local ra, rb = RARITY_ORDER[Config.Items[a].rarity], RARITY_ORDER[Config.Items[b].rarity]
			if ra ~= rb then
				return ra > rb
			end
			return Config.Items[a].name < Config.Items[b].name
		end)
		emptyText.Visible = #ids == 0
		emptyIcon.Visible = #ids == 0
		capacity.Text = "Objetos: " .. total .. " / " .. Config.InventorySize
		for i, id in ids do
			local def = Config.Items[id]
			local slot = Surface.new({ Color = RARITY_PAL[def.rarity] or "green", Radius = 14, Lip = 4, LayoutOrder = i, Parent = scroll })
			local icon = Icons.new(def.icon, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.45), Size = UDim2.fromOffset(54, 54), ZIndex = 3, Parent = slot.Face })
			if animate then
				local iconScale = Util.New("UIScale", { Scale = 0.4, Parent = icon })
				task.delay(i * 0.025, function()
					if icon.Parent then
						Util.tween(iconScale, Theme.Tween.Pop, { Scale = 1 })
					end
				end)
			end
			Util.label({ Text = "x" .. inv[id], TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, Position = UDim2.new(0, 0, 1, -24), Size = UDim2.new(1, -8, 0, 20), ZIndex = 4, Parent = slot.Face }, 3)
			local stroke = slot.Face:FindFirstChildOfClass("UIStroke")
			slotRefs[id] = { stroke = stroke, baseColor = stroke and stroke.Color, baseThickness = stroke and stroke.Thickness }
			local hover = Util.New("UIScale", { Parent = slot.Root })
			local hit = Util.New("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 10, Parent = slot.Root })
			hit.MouseEnter:Connect(function()
				Util.tween(hover, Theme.Tween.Fast, { Scale = 1.07 })
			end)
			hit.MouseLeave:Connect(function()
				Util.tween(hover, Theme.Tween.Fast, { Scale = 1 })
			end)
			hit.Activated:Connect(function()
				Sound.play("click", 0.35)
				selectedItem = id
				paintSelection()
				showDetail(true)
			end)
		end
		paintSelection()
		showDetail(false)
	end

	local function orient(isPortrait)
		if isPortrait then
			list.Root.Size = UDim2.new(1, 0, 0.55, -6)
			list.Root.Position = UDim2.new()
			detail.Root.Size = UDim2.new(1, 0, 0.45, -6)
			detail.Root.AnchorPoint = Vector2.new(0, 1)
			detail.Root.Position = UDim2.fromScale(0, 1)
		else
			list.Root.Size = UDim2.new(0.62, -6, 1, 0)
			list.Root.Position = UDim2.new()
			detail.Root.Size = UDim2.new(0.38, -6, 1, 0)
			detail.Root.AnchorPoint = Vector2.new(1, 0)
			detail.Root.Position = UDim2.fromScale(1, 0)
		end
	end
	win.OrientationChanged:Connect(orient)
	orient(win:IsPortrait())

	State.Changed:Connect(function(key)
		if key == "inventory" then
			render(false)
		end
	end)
	win.Opened:Connect(function(data)
		if data and data.category and data.category ~= selectedCat then
			tabs:Select(data.category)
		else
			render(true)
		end
	end)
	tabs:Select(selectedCat)
	return win
end

return Inventory
]===] },
	{ "UI/Screens/Modes", [===[
--!nonstrict
-- Modalidades: Oleadas (supervivencia) y Jefes.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Actions = require(script.Parent.Parent.Actions)
local UIManager = require(script.Parent.Parent.UIManager)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Modes = { Id = "Modes" }

local function modeCard(parent, order, color, title, iconName)
	local card = Surface.new({ Color = color, Radius = 22, Lip = 6, LayoutOrder = order, Parent = parent })
	local t = Util.label({ Text = title, TextScaled = true, Size = UDim2.new(1, -20, 0, 48), Position = UDim2.fromOffset(10, 12), Parent = card.Face }, 4)
	Util.New("UITextSizeConstraint", { MaxTextSize = 44, MinTextSize = 12, Parent = t })

	local circle = Util.New("Frame", {
		BackgroundColor3 = Color3.fromRGB(34, 22, 40),
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 68),
		Size = UDim2.fromOffset(118, 118),
		Parent = card.Face,
	}, { Util.corner(59), Util.stroke(4, Color3.new(1, 1, 1)) })
	Icons.new(iconName, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(78, 78), Parent = circle })

	return card
end

function Modes.Build()
	local win = Window.new({
		Id = Modes.Id,
		OpenCue = "modes_open",
		CloseCue = "modes_close",
		Title = "MODALIDADES",
		Color = "crimson",
		Landscape = Vector2.new(960, 620),
		Portrait = Vector2.new(620, 1080),
	})
	local grid = Kit.grid(win.Body, 1, 470, 18)

	-- OLEADAS
	local waves = modeCard(grid.Frame, 1, "green", "OLEADAS", "waves")
	local wDesc = Util.label({
		Text = "Resiste 20 oleadas de enemigos cada vez más fuertes.",
		FontFace = Theme.Fonts.Bold,
		TextScaled = true,
		Position = UDim2.fromOffset(16, 204),
		Size = UDim2.new(1, -32, 0, 84),
		Parent = waves.Face,
	}, 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 8, Parent = wDesc })
	Util.label({ Text = "Hasta 4 jugadores · sin requisito", TextSize = 16, TextColor3 = Theme.Gold, TextScaled = true, Position = UDim2.fromOffset(16, 298), Size = UDim2.new(1, -32, 0, 22), Parent = waves.Face }, 2.5)
	Button.new({
		Text = "IR A OLEADAS",
		Color = "green",
		Shine = true,
		TextSize = 26,
		Size = UDim2.new(1, -40, 0, 58),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -22),
		Parent = waves.Face,
		OnClick = function()
			Actions.fire("EnterMode", { mode = "waves" })
			UIManager.closeAll()
		end,
	})

	-- JEFES
	local bosses = modeCard(grid.Frame, 2, "red", "JEFES", "boss")
	local bossLines = Util.label({
		FontFace = Theme.Fonts.Bold,
		TextScaled = true,
		Position = UDim2.fromOffset(16, 204),
		Size = UDim2.new(1, -32, 0, 84),
		RichText = true,
		Parent = bosses.Face,
	}, 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 8, Parent = bossLines })
	local bossCount = Util.label({ TextSize = 16, TextColor3 = Theme.Gold, TextScaled = true, Position = UDim2.fromOffset(16, 298), Size = UDim2.new(1, -32, 0, 22), Parent = bosses.Face }, 2.5)
	local bossBtn = Button.new({
		Text = "IR A JEFES",
		Color = "red",
		Shine = true,
		TextSize = 26,
		Size = UDim2.new(1, -40, 0, 58),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -22),
		Parent = bosses.Face,
		OnClick = function()
			Actions.fire("EnterMode", { mode = "bosses" })
			UIManager.closeAll()
		end,
	})

	local function refresh()
		local lvl = State.get("level")
		local lines, available = {}, 0
		for _, boss in Config.Bosses do
			local open = lvl >= boss.level
			if open then
				available += 1
			end
			table.insert(lines, boss.name .. " • " .. (open and "<font color='rgb(120,255,120)'>disponible</font>" or "bloqueado") .. " • nivel " .. boss.level)
		end
		bossLines.Text = table.concat(lines, "\n")
		bossCount.Text = available .. "/" .. #Config.Bosses .. " DISPONIBLES • NIVEL " .. lvl
	end
	State.Changed:Connect(function(key)
		if key == "level" then
			refresh()
		end
	end)
	win.Opened:Connect(function()
		refresh()
		Kit.cascade(grid.Frame, 0.1, 0.1)
	end)
	win.OrientationChanged:Connect(function(isPortrait)
		if isPortrait then
			grid.set(1, 470)
		else
			grid.set(2, 470)
		end
	end)
	refresh()
	return win
end

return Modes
]===] },
	{ "UI/Screens/Ranks", [===[
--!nonstrict
-- Rangos: escalera de 10 rangos con emblema propio. Toca un rango para ver sus bonificaciones
-- y requisitos; el botón sube al siguiente cuando cumples todo.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Perks = require(script.Parent.Parent.Perks)
local Actions = require(script.Parent.Parent.Actions)
local Sound = require(script.Parent.Parent.Sound)
local Fx = require(script.Parent.Parent.Fx)
local UIManager = require(script.Parent.Parent.UIManager)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Ranks = { Id = "Ranks" }

local OK = "rgb(110,255,90)"
local BAD = "rgb(255,90,100)"

local function req(text, ok)
	return "<font color='" .. (ok and OK or BAD) .. "'>" .. text .. "</font>"
end

local function chip(parent, order, color, text)
	local c = Surface.new({ Color = color, Size = UDim2.new(1 / 3, -7, 1, 0), Radius = 12, Lip = 4, Stroke = 3, LayoutOrder = order, Parent = parent })
	local l = Util.label({ Text = text, TextScaled = true, Size = UDim2.new(1, -10, 1, -10), Position = UDim2.fromOffset(5, 3), Parent = c.Face }, 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 7, Parent = l })
	return l
end

function Ranks.Build()
	local win = Window.new({
		Id = Ranks.Id,
		OpenCue = "rank_open",
		CloseCue = "rank_close",
		Title = "RANGOS",
		Color = "hudPurple",
		Landscape = Vector2.new(940, 680),
		Portrait = Vector2.new(620, 940),
	})
	local body = win.Body
	Util.list(12, Enum.FillDirection.Vertical, Enum.HorizontalAlignment.Center).Parent = body

	local selected = nil
	local popIdx = nil -- medalla que acaba de conseguirse (rebota al refrescar)

	------------------------------------------------------------ escalera
	local ladder = Util.New("ScrollingFrame", {
		Name = "Ladder",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, 104),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.X,
		ScrollingDirection = Enum.ScrollingDirection.X,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = Color3.fromRGB(70, 44, 140),
		LayoutOrder = 1,
		Parent = body,
	}, { Util.list(8, Enum.FillDirection.Horizontal), Util.padding(0, 4, 4, 4, 10) })

	------------------------------------------------------------ panel de información
	local info = Surface.new({ Color = "dark", Size = UDim2.new(1, 0, 0, 236), Radius = 20, Lip = 6, LayoutOrder = 2, Parent = body })

	local stage = Util.New("Frame", {
		Name = "Stage",
		BackgroundColor3 = Color3.new(1, 1, 1),
		Position = UDim2.fromOffset(18, 18),
		Size = UDim2.fromOffset(180, 180),
		ZIndex = 2,
		Parent = info.Face,
	}, { Util.corner(90), Util.stroke(5), Util.gradient(Theme.Palettes.gray.top, Theme.Palettes.gray.bottom, 90) })
	local stageGrad = stage:FindFirstChildOfClass("UIGradient")
	local emblemHolder = Util.New("Frame", {
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(136, 136),
		ZIndex = 3,
		Parent = stage,
	})
	local emblemScale = Util.New("UIScale", { Parent = emblemHolder })

	local nameL = Util.label({ TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(216, 14), Size = UDim2.new(1, -234, 0, 52), ZIndex = 3, Parent = info.Face }, 4.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 46, MinTextSize = 12, Parent = nameL })
	local epithet = Util.label({ FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Theme.Muted, Position = UDim2.fromOffset(216, 68), Size = UDim2.new(1, -234, 0, 24), ZIndex = 3, Parent = info.Face }, 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 8, Parent = epithet })

	local chips = Util.New("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(216, 102), Size = UDim2.new(1, -234, 0, 42), ZIndex = 3, Parent = info.Face }, { Util.list(10, Enum.FillDirection.Horizontal) })
	local goldChip = chip(chips, 1, "gold", "")
	local gemChip = chip(chips, 2, "green", "")
	local luckChip = chip(chips, 3, "hudBlue", "")

	local reqL = Util.label({ RichText = true, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(216, 154), Size = UDim2.new(1, -234, 0, 34), ZIndex = 3, Parent = info.Face }, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 8, Parent = reqL })
	local statusL = Util.label({ TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Theme.Gold, Position = UDim2.fromOffset(216, 194), Size = UDim2.new(1, -234, 0, 26), ZIndex = 3, Parent = info.Face }, 2.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 20, MinTextSize = 8, Parent = statusL })

	------------------------------------------------------------ progreso y botón
	local progress = Kit.progress(body, { Size = UDim2.new(1, -20, 0, 44), Color = "blue", LayoutOrder = 3 })

	local row = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 64), LayoutOrder = 4, Parent = body },
		{ Util.list(14, Enum.FillDirection.Horizontal, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center) })
	local action = Button.new({
		Text = "SUBIR DE RANGO",
		Color = "green",
		Shine = true,
		Pulse = true,
		TextSize = 28,
		Size = UDim2.fromOffset(380, 60),
		LayoutOrder = 1,
		Parent = row,
		OnClick = function()
			Actions.fire("UpgradeRank")
		end,
	})
	Button.new({
		Text = "Cerrar",
		Color = "purple",
		TextSize = 24,
		Size = UDim2.fromOffset(170, 60),
		LayoutOrder = 2,
		Parent = row,
		OnClick = function()
			UIManager.close(Ranks.Id)
		end,
	})

	------------------------------------------------------------ refresco
	local function refresh()
		local curIdx = Perks.rankIndex(State.get("rank"))
		local nextIdx = math.min(curIdx + 1, #Config.Ranks)
		if not selected then
			selected = nextIdx
		end
		selected = math.clamp(selected, 1, #Config.Ranks)

		-- escalera
		for _, child in ladder:GetChildren() do
			if child:IsA("Frame") then
				child:Destroy()
			end
		end
		for i, rank in Config.Ranks do
			local reached = i <= curIdx
			local cell = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(84, 92), LayoutOrder = i, Parent = ladder })
			local medal = Surface.new({
				Color = reached and rank.color or "gray",
				Size = UDim2.fromOffset(72, 72),
				Position = UDim2.fromOffset(6, i == selected and 0 or 6),
				Radius = 36,
				Lip = 5,
				Parent = cell,
			})
			if popIdx == i then
				local medalScale = Util.New("UIScale", { Parent = medal.Root })
				Util.pop(medalScale, 1.5)
				Fx.flash(medal.Face, 36)
			end
			local emblem = Icons.new("rank_" .. rank.id, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(52, 52), ZIndex = 3, Parent = medal.Face })
			if not reached then
				Util.New("Frame", { BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.45, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = medal.Face }, { Util.corner(36) })
				Icons.new("lock", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(26, 26), ZIndex = 6, Parent = medal.Face })
			end
			local stroke = medal.Face:FindFirstChildOfClass("UIStroke")
			if i == curIdx then
				stroke.Color = Theme.Gold
				stroke.Thickness = 6
			elseif i == selected then
				stroke.Color = Color3.new(1, 1, 1)
				stroke.Thickness = 5
			end
			local lbl = Util.label({ Text = rank.name, TextScaled = true, Position = UDim2.fromOffset(0, 74), Size = UDim2.new(1, 0, 0, 18), Parent = cell }, 2.5)
			Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 7, Parent = lbl })
			local hit = Util.New("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = cell })
			hit.Activated:Connect(function()
				Sound.play("click", 0.4)
				selected = i
				refresh()
			end)
		end
		popIdx = nil
		ladder.CanvasPosition = Vector2.new(math.max(0, (selected - 1) * 92 - 260), 0)

		-- panel de información del rango elegido
		local rank = Config.Ranks[selected]
		local pal = Theme.palette(rank.color)
		stageGrad.Color = ColorSequence.new(pal.top, pal.bottom)
		for _, c in emblemHolder:GetChildren() do
			c:Destroy()
		end
		Icons.new("rank_" .. rank.id, { Size = UDim2.fromScale(1, 1), Parent = emblemHolder })
		Util.pop(emblemScale, 1.2)
		nameL.Text = string.upper(rank.name)
		nameL.TextColor3 = Color3.new(1, 1, 1)
		epithet.Text = rank.epithet
		goldChip.Text = "ORO x" .. Perks.mult(rank.goldMult)
		gemChip.Text = "GEMAS x" .. Perks.mult(rank.gemMult)
		luckChip.Text = "SUERTE +" .. rank.luck .. "%"

		local gold, gems = Perks.rankCost(rank)
		local lvlOk = State.get("level") >= rank.level
		local goldOk = State.get("gold") >= gold
		local gemsOk = State.get("gems") >= gems
		if selected <= curIdx then
			reqL.Text = "Requisitos: nivel " .. rank.level .. " · " .. Util.format(rank.gold) .. " oro · " .. rank.gems .. " gemas"
			statusL.Text = selected == curIdx and "★ TU RANGO ACTUAL" or "✔ Rango superado"
		else
			reqL.Text = req("Nivel " .. rank.level, lvlOk) .. " · " .. req(Util.format(gold) .. " oro", goldOk) .. " · " .. req(gems .. " gemas", gemsOk)
			if selected == curIdx + 1 then
				statusL.Text = (lvlOk and goldOk and gemsOk) and "¡Listo para subir!" or "Aún no cumples los requisitos"
			else
				statusL.Text = "Primero debes llegar a " .. Config.Ranks[curIdx + 1].name
			end
		end

		-- progreso y botón
		local isNext = selected == curIdx + 1
		progress.Root.Visible = isNext
		action.Root.Visible = true
		if isNext then
			progress:Set(State.get("level") / rank.level, "Nivel " .. math.min(State.get("level"), rank.level) .. " / " .. rank.level)
			action:SetText("SUBIR DE RANGO")
			action:SetEnabled(lvlOk and goldOk and gemsOk)
		elseif selected == curIdx then
			action:SetText("RANGO ACTUAL")
			action:SetEnabled(false)
		elseif selected < curIdx then
			action:SetText("¡SUPERADO!")
			action:SetEnabled(false)
		else
			action:SetText("BLOQUEADO")
			action:SetEnabled(false)
		end
	end

	win.Opened:Connect(function()
		selected = nil
		refresh()
	end)
	local lastRank = State.get("rank")
	State.Changed:Connect(function(key)
		if key == "rank" then
			-- al subir de rango: ver el nuevo con confeti
			selected = Perks.rankIndex(State.get("rank"))
			local promoted = win.IsOpen and lastRank ~= State.get("rank")
			popIdx = promoted and selected or nil
			refresh()
			if promoted then
				-- emblema grande con dos ondas de luz y confeti
				Util.pop(emblemScale, 1.5)
				Fx.ring(stage, Theme.Gold, nil, 330, 0)
				Fx.ring(stage, Color3.new(1, 1, 1), nil, 280, 0.15)
				Fx.confetti(info.Root, 40)
				Sound.play("rankup", 0.6)
			end
			lastRank = State.get("rank")
		elseif win.IsOpen and (key == "gold" or key == "gems" or key == "level" or key == "upgrades") then
			refresh()
		end
	end)
	refresh()
	return win
end

return Ranks
]===] },
	{ "UI/Screens/Rewards", [===[
--!nonstrict
-- Premios: regalo diario de 7 días y recompensas por tiempo jugado.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Actions = require(script.Parent.Parent.Actions)
local Fx = require(script.Parent.Parent.Fx)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Rewards = { Id = "Rewards" }

local function rewardText(r)
	if r.kind == "gold" then
		return "+" .. Util.format(r.amount) .. " oro"
	end
	return "+" .. r.amount .. " gemas"
end

function Rewards.Build()
	local win = Window.new({
		Id = Rewards.Id,
		OpenCue = "reward_open",
		CloseCue = "reward_close",
		Title = "PREMIOS",
		TitleColor = Theme.Gold,
		Color = "pink",
		Landscape = Vector2.new(1000, 680),
		Portrait = Vector2.new(620, 940),
	})
	local body = win.Body

	local daily = Util.New("Frame", { Name = "Daily", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 62), Size = UDim2.new(1, 0, 1, -62), Parent = body })
	local timed = Util.New("Frame", { Name = "Timed", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 62), Size = UDim2.new(1, 0, 1, -62), Visible = false, Parent = body })

	local tabs = Kit.tabs(body, {
		{ id = "daily", text = "DIARIO", color = "gold" },
		{ id = "timed", text = "TIEMPO", color = "blue" },
	}, function(id)
		daily.Visible = id == "daily"
		timed.Visible = id == "timed"
	end, 0, 50)
	tabs.Root.Size = UDim2.new(0.6, 0, 0, 50)
	tabs.Root.Position = UDim2.fromScale(0.2, 0)

	------------------------------------------------------------ DIARIO
	local streakLabel = Util.label({ TextSize = 28, Size = UDim2.new(1, 0, 0, 36), Parent = daily }, 4)
	local grid = Kit.grid(daily, 1, 210, 10)
	grid.Frame.Position = UDim2.fromOffset(0, 46)
	grid.set(7, 210)
	local cards = {}
	for i, r in Config.Daily do
		local card = Surface.new({ Color = r.color, Radius = 16, Lip = 5, LayoutOrder = i, Parent = grid.Frame })
		Util.label({ Text = "DÍA " .. r.day, TextSize = 20, Size = UDim2.new(1, 0, 0, 30), Position = UDim2.fromOffset(0, 8), Parent = card.Face }, 3)
		local amount = r.kind == "item" and "ÍTEM" or tostring(r.amount)
		local big = Util.label({ Text = amount, TextScaled = true, Size = UDim2.new(1, -10, 0, 50), Position = UDim2.fromOffset(5, 52), Parent = card.Face }, 3.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 44, MinTextSize = 12, Parent = big })
		local unit = r.kind == "item" and "" or (r.kind == "gold" and "ORO" or "GEMAS")
		Util.label({ Text = unit, TextSize = 18, Size = UDim2.new(1, 0, 0, 22), Position = UDim2.fromOffset(0, 104), Parent = card.Face }, 2.5)
		if r.kind == "item" or r.item then
			local d = Util.label({ Text = r.label, FontFace = Theme.Fonts.Bold, TextScaled = true, Size = UDim2.new(1, -10, 0, 52), Position = UDim2.new(0, 5, 1, -66), Parent = card.Face }, 2)
			Util.New("UITextSizeConstraint", { MaxTextSize = 14, MinTextSize = 7, Parent = d })
		end
		local done = Util.New("Frame", { BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.45, Size = UDim2.fromScale(1, 1), ZIndex = 10, Visible = false, Parent = card.Face }, { Util.corner(16) })
		Icons.new("check", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(56, 56), ZIndex = 11, Parent = done })
		local todayTag = Kit.tag(card.Face, "HOY", "green", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -8), Size = UDim2.fromOffset(70, 26) })
		todayTag.Root.Visible = false
		cards[i] = { card = card, done = done, today = todayTag }
	end

	local claim = Button.new({
		Text = "RECLAMAR EL REGALO DE HOY",
		Color = "green",
		Shine = true,
		Pulse = true,
		TextSize = 26,
		Size = UDim2.fromOffset(520, 62),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -6),
		Parent = daily,
		OnClick = function()
			local day = (State.get("streak") % 7) + 1
			local wasClaimed = State.get("dailyClaimedToday")
			Actions.fire("ClaimDaily")
			if not wasClaimed and State.get("dailyClaimedToday") then
				local r = Config.Daily[day]
				local text = r.kind == "item" and (r.label or "¡Regalo!") or rewardText(r)
				Fx.unlock(cards[day].card, text, day == 7 and 50 or 28, 0, true)
				if day == 7 then
					Fx.ring(cards[day].card.Face, Theme.Gold, nil, 360, 0.1)
				end
			end
		end,
	})

	-- la tarjeta de hoy da un saltito cada poco para llamar la atención
	local todayIdx = 0
	task.spawn(function()
		while true do
			task.wait(1.4)
			local c = cards[todayIdx]
			if c and win.IsOpen and daily.Visible and not Util.Flags.ReduceMotion then
				local sc = Fx.scaleOf(c.card.Root)
				Util.pop(sc, 1.07)
			end
		end
	end)

	local function refreshDaily()
		local streak = State.get("streak")
		local claimed = State.get("dailyClaimedToday")
		streakLabel.Text = "Racha actual: " .. streak .. (streak == 1 and " día" or " días")
		local doneDays = streak % 7
		if claimed and streak > 0 and streak % 7 == 0 then
			doneDays = 7
		end
		local today = (not claimed) and (streak % 7) + 1 or 0
		todayIdx = today
		for i, c in cards do
			c.done.Visible = i <= doneDays
			c.today.Root.Visible = i == today
		end
		if claimed then
			claim:SetText("VUELVE MAÑANA")
			claim:SetEnabled(false)
		else
			claim:SetText("RECLAMAR EL REGALO DE HOY")
			claim:SetEnabled(true)
		end
	end

	------------------------------------------------------------ TIEMPO
	local timedScroll = Kit.scroll(timed, 12)
	local rows = {}
	for i, r in Config.TimeRewards do
		local row = Surface.new({ Color = "dark", Size = UDim2.new(1, 0, 0, 92), Radius = 18, Lip = 5, LayoutOrder = i, Parent = timedScroll })
		Icons.new("timer", { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, -2), Size = UDim2.fromOffset(52, 52), ZIndex = 3, Parent = row.Face })
		local t = Util.label({ Text = "Juega " .. r.minutes .. " min seguidos", TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(80, 10), Size = UDim2.new(0.5, -80, 0, 28), Parent = row.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 26, MinTextSize = 9, Parent = t })
		Util.label({ Text = rewardText(r), TextSize = 20, TextColor3 = Theme.Gold, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(80, 42), Size = UDim2.new(0.5, -80, 0, 24), Parent = row.Face }, 2.5)
		local bar = Kit.progress(row.Face, { Size = UDim2.new(0.5, -170, 0, 30), Height = 30, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -160, 0.5, -2), Color = "blue" })
		local btn = Button.new({
			Text = "RECLAMAR",
			Color = "green",
			Pulse = true,
			TextSize = 20,
			Size = UDim2.fromOffset(136, 52),
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, -14, 0.5, -2),
			Parent = row.Face,
			OnClick = function()
				Actions.fire("ClaimTime", { index = i })
			end,
		})
		rows[i] = { bar = bar, btn = btn, r = r }
	end

	local function refreshTimed()
		local mins = State.minutesPlayed()
		local claimed = State.get("timeClaimed")
		for i, row in rows do
			local frac = math.min(mins / row.r.minutes, 1)
			row.bar:Set(frac, string.format("%d / %d min", math.min(math.floor(mins), row.r.minutes), row.r.minutes))
			if claimed[i] then
				row.btn:SetText("✔ HECHO")
				row.btn:SetEnabled(false)
			elseif frac >= 1 then
				row.btn:SetText("RECLAMAR")
				row.btn:SetEnabled(true)
			else
				row.btn:SetText("EN CURSO")
				row.btn:SetEnabled(false)
			end
		end
	end

	win.Opened:Connect(function()
		refreshDaily()
		refreshTimed()
		Kit.cascade(grid.Frame, 0.05, 0.15)
		task.spawn(function()
			while win.IsOpen do
				refreshTimed()
				task.wait(5)
			end
		end)
	end)
	State.Changed:Connect(function(key)
		if key == "streak" or key == "dailyClaimedToday" then
			refreshDaily()
		elseif key == "timeClaimed" then
			refreshTimed()
		end
	end)
	win.OrientationChanged:Connect(function(isPortrait)
		if isPortrait then
			grid.set(4, 190)
			claim.Root.Size = UDim2.fromOffset(440, 62)
		else
			grid.set(7, 210)
			claim.Root.Size = UDim2.fromOffset(520, 62)
		end
	end)
	tabs:Select("daily")
	refreshDaily()
	refreshTimed()
	return win
end

return Rewards
]===] },
	{ "UI/Screens/Settings", [===[
--!nonstrict
-- Ajustes del UI (solo esta sesión): animaciones, desenfoque, sonidos y tamaño.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Responsive = require(script.Parent.Parent.Responsive)
local UIManager = require(script.Parent.Parent.UIManager)
local Sound = require(script.Parent.Parent.Sound)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)

local Settings = { Id = "Settings" }

local function row(parent, order, title, desc)
	local r = Surface.new({ Color = "dark", Size = UDim2.new(1, 0, 0, 100), Radius = 18, Lip = 5, LayoutOrder = order, Parent = parent })
	local t = Util.label({ Text = title, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(18, 12), Size = UDim2.new(0.58, 0, 0, 30), Parent = r.Face }, 3)
	Util.New("UITextSizeConstraint", { MaxTextSize = 26, MinTextSize = 9, Parent = t })
	local d = Util.label({ Text = desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(18, 46), Size = UDim2.new(0.58, 0, 0, 44), Parent = r.Face }, 2)
	Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 7, Parent = d })
	return r
end

-- Interruptor deslizante (verde = activado). Se ve y se entiende de un vistazo.
local ON_COLOR = Color3.fromRGB(70, 200, 80)
local OFF_COLOR = Color3.fromRGB(96, 90, 128)

local function toggle(parent, initial, onChange)
	local value = initial
	local track = Util.New("TextButton", {
		Name = "Switch",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = value and ON_COLOR or OFF_COLOR,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -18, 0.5, -3),
		Size = UDim2.fromOffset(112, 50),
		ZIndex = 3,
		Parent = parent,
	}, { Util.corner(25), Util.stroke(3) })
	local pop = Util.New("UIScale", { Parent = track })
	local word = Util.label({ Text = value and "SÍ" or "NO", TextSize = 18, Size = UDim2.new(0, 56, 1, 0), Position = value and UDim2.fromOffset(8, 0) or UDim2.new(1, -64, 0, 0), ZIndex = 4, Parent = track }, 2)
	local knob = Util.New("Frame", {
		BackgroundColor3 = Color3.new(1, 1, 1),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(value and 1 or 0, value and -25 or 25, 0.5, 0),
		Size = UDim2.fromOffset(40, 40),
		ZIndex = 5,
		Parent = track,
	}, { Util.corner(20), Util.stroke(2.5) })
	local function paint(animate)
		local info = animate and Theme.Tween.Pop or TweenInfo.new(0)
		Util.tween(track, Theme.Tween.Fade, { BackgroundColor3 = value and ON_COLOR or OFF_COLOR })
		Util.tween(knob, info, { Position = UDim2.new(value and 1 or 0, value and -25 or 25, 0.5, 0) })
		word.Text = value and "SÍ" or "NO"
		word.Position = value and UDim2.fromOffset(8, 0) or UDim2.new(1, -64, 0, 0)
	end
	track.Activated:Connect(function()
		value = not value
		Sound.play(value and "toggle_on" or "toggle_off", 0.5)
		Util.pop(pop, 1.08)
		paint(true)
		onChange(value)
	end)
	return track
end

function Settings.Build()
	local win = Window.new({
		Id = Settings.Id,
		OpenCue = "settings_open",
		CloseCue = "settings_close",
		Title = "AJUSTES",
		Color = "purple",
		Landscape = Vector2.new(760, 740),
		Portrait = Vector2.new(620, 940),
	})
	local body = win.Body
	Util.list(12).Parent = body

	local r1 = row(body, 1, "REDUCIR ANIMACIONES", "Desactiva rebotes, giros y movimientos decorativos.")
	toggle(r1.Face, Util.Flags.ReduceMotion, function(v)
		Util.Flags.ReduceMotion = v
	end)

	local r2 = row(body, 2, "DESENFOQUE DE FONDO", "Suaviza el fondo al abrir ventanas. Puedes desactivarlo.")
	toggle(r2.Face, UIManager.BlurEnabled, function(v)
		UIManager.BlurEnabled = v
		UIManager.refreshBlur()
	end)

	local r3 = row(body, 3, "SONIDOS DE LA INTERFAZ", "Clics, avisos y recompensas.")
	toggle(r3.Face, Util.Flags.SoundOn, function(v)
		Util.Flags.SoundOn = v
	end)

	-- Tamaño de la interfaz: P / M / G
	local r4 = row(body, 4, "TAMAÑO DEL HUD", "Hazlo más pequeño o más grande según tu pantalla.")
	local sizes = { { "P", 0.85 }, { "M", 1 }, { "G", 1.2 } }
	local holder = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -18, 0.5, -3), Size = UDim2.fromOffset(190, 58), Parent = r4.Face },
		{ Util.list(8, Enum.FillDirection.Horizontal) })
	local buttons = {}
	local function paintSizes()
		for _, def in sizes do
			buttons[def[1]]:SetColor(Util.Flags.UIScaleMul == def[2] and "green" or "gray")
		end
	end
	for i, def in sizes do
		buttons[def[1]] = Button.new({
			Text = def[1],
			Color = "gray",
			TextSize = 28,
			Size = UDim2.new(1 / 3, -6, 1, 0),
			LayoutOrder = i,
			Parent = holder,
			OnClick = function()
				Util.Flags.UIScaleMul = def[2]
				paintSizes()
				Responsive.Changed:Fire()
			end,
		})
	end
	paintSizes()

	-- Volumen: BAJO / MEDIO / ALTO
	local r5 = row(body, 5, "VOLUMEN", "Sube o baja todos los sonidos del juego.")
	local vols = { { "BAJO", 0.5 }, { "MEDIO", 1 }, { "ALTO", 1.6 } }
	local vholder = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -18, 0.5, -3), Size = UDim2.fromOffset(300, 58), Parent = r5.Face },
		{ Util.list(8, Enum.FillDirection.Horizontal) })
	local vbuttons = {}
	local function paintVolume()
		for _, def in vols do
			vbuttons[def[1]]:SetColor(Util.Flags.SoundVolume == def[2] and "green" or "gray")
		end
	end
	for i, def in vols do
		vbuttons[def[1]] = Button.new({
			Text = def[1],
			Color = "gray",
			TextSize = 20,
			Size = UDim2.new(1 / 3, -6, 1, 0),
			LayoutOrder = i,
			Parent = vholder,
			OnClick = function()
				Util.Flags.SoundVolume = def[2]
				paintVolume()
			end,
		})
	end
	paintVolume()

	Util.label({
		Text = "Estos ajustes se aplican a esta sesión de juego.",
		FontFace = Theme.Fonts.Bold,
		TextScaled = true,
		Size = UDim2.new(1, 0, 0, 24),
		LayoutOrder = 6,
		Parent = body,
	}, 2.5)
	return win
end

return Settings
]===] },
	{ "UI/Screens/Shop", [===[
--!nonstrict
-- Tienda: cuatro pestañas simples — OFERTAS · PASES · POCIONES · CAMBIO.
-- Cada pestaña es una sola página con tarjetas claras: icono, nombre, qué da y un botón.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Actions = require(script.Parent.Parent.Actions)
local Offers = require(script.Parent.Parent.Offers)
local Sound = require(script.Parent.Parent.Sound)
local Fx = require(script.Parent.Parent.Fx)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Shop = { Id = "Shop" }

local SOFT = Color3.fromRGB(236, 228, 255)

local function robux(n)
	return "R$ " .. tostring(n)
end

local function fmtTime(s)
	s = math.max(math.floor(s), 0)
	return string.format("%02d:%02d:%02d", s // 3600, (s % 3600) // 60, s % 60)
end

-- Etiqueta pequeña (p. ej. "-33%") en una esquina.
local function pill(parent, text, color, width, position)
	local p = Surface.new({ Color = color, Size = UDim2.fromOffset(width, 26), Position = position, Radius = 13, Lip = 3, Studs = false, Stroke = 2, ZIndex = 6, Parent = parent })
	Util.label({ Text = text, FontFace = Theme.Fonts.Bold, TextScaled = true, Size = UDim2.new(1, -10, 1, -6), Position = UDim2.fromOffset(5, 1), ZIndex = 7, Parent = p.Face }, 2)
	return p
end

function Shop.Build()
	local win = Window.new({
		Id = Shop.Id,
		OpenCue = "shop_open",
		CloseCue = "shop_close",
		Title = "TIENDA",
		Color = "hudShop",
		Landscape = Vector2.new(1000, 680),
		Portrait = Vector2.new(620, 940),
	})
	Util.list(10).Parent = win.Body

	Kit.currencyBar(win.Body, 0)
	local holder = Util.New("Frame", { Name = "Pages", BackgroundTransparency = 1, LayoutOrder = 2, Size = UDim2.new(1, 0, 1, -124), Parent = win.Body })

	------------------------------------------------------------ páginas
	local pages, onShow = {}, {}
	local function newPage(id)
		local frame = Util.New("Frame", { Name = id, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = holder })
		pages[id] = frame
		return Kit.scroll(frame, 14)
	end
	local function showPage(id)
		for pid, frame in pages do
			frame.Visible = pid == id
		end
		if onShow[id] then
			onShow[id]()
		end
	end

	local passButtons, passCards = {}, {}
	local function owned(id)
		return State.get("passes")[id] == true
	end

	------------------------------------------------------------ OFERTAS
	local offersScroll = newPage("offers")
	local timerRow = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 0, Parent = offersScroll })
	local offersTimer = Util.label({ FontFace = Theme.Fonts.Bold, TextSize = 18, TextColor3 = Theme.Gold, TextXAlignment = Enum.TextXAlignment.Left, Size = UDim2.fromScale(1, 1), Parent = timerRow }, 2)
	local offersGrid = Kit.grid(offersScroll, 1, 270, 14)
	local offerCards, offerSig, justBought = {}, "", {}

	local function buildOffer(offer, order)
		local card = Surface.new({ Name = "Offer_" .. offer.id, Color = offer.color, Radius = 20, Lip = 6, LayoutOrder = order, Parent = offersGrid.Frame })
		Icons.new(Offers.icon(offer), { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 22), Size = UDim2.fromOffset(84, 84), ZIndex = 3, Parent = card.Face })
		pill(card.Face, "-" .. Offers.discount(offer) .. "%", "red", 62, UDim2.fromOffset(10, 10))
		if offer.period == "flash" then
			pill(card.Face, "RELÁMPAGO", "purple", 104, UDim2.new(1, -114, 0, 10))
		end

		local nm = Util.label({ Text = offer.name, TextScaled = true, Position = UDim2.fromOffset(12, 112), Size = UDim2.new(1, -24, 0, 28), ZIndex = 3, Parent = card.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 9, Parent = nm })
		local lines = Util.label({ Text = table.concat(Offers.giveLines(offer), "\n"), FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(12, 142), Size = UDim2.new(1, -24, 0, 50), ZIndex = 3, Parent = card.Face }, 1.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 17, MinTextSize = 8, Parent = lines })
		local stock = Util.label({ FontFace = Theme.Fonts.Bold, TextSize = 14, TextColor3 = SOFT, Position = UDim2.fromOffset(12, 194), Size = UDim2.new(1, -24, 0, 16), ZIndex = 3, Parent = card.Face }, 1.5)

		local buy = Button.new({
			Text = Offers.priceText(offer),
			Icon = Offers.currencyIcon(offer),
			Color = "green",
			Shine = true,
			TextSize = 24,
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -12),
			Size = UDim2.new(1, -24, 0, 46),
			Parent = card.Face,
			OnClick = function()
				justBought[offer.id] = true
				Actions.buyOffer(offer)
			end,
		})
		buy.Root.ZIndex = 5

		local sold = Util.New("Frame", { BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.35, Size = UDim2.fromScale(1, 1), ZIndex = 30, Visible = false, Parent = card.Face }, { Util.corner(20) })
		Util.label({ Text = "AGOTADO", TextSize = 32, Size = UDim2.fromScale(1, 1), ZIndex = 31, Parent = sold }, 3)
		offerCards[offer.id] = { card = card, buy = buy, stock = stock, sold = sold, offer = offer, prev = nil }
	end

	local function refreshOffers(forceRebuild)
		local list, ids = {}, {}
		for _, o in Offers.active() do
			if o.period ~= "once" or Offers.remaining(o) > 0 or justBought[o.id] then
				table.insert(list, o)
				table.insert(ids, o.id)
			end
		end
		local sig = table.concat(ids, ",")
		if forceRebuild or sig ~= offerSig then
			offerSig = sig
			for _, c in offersGrid.Frame:GetChildren() do
				if c:IsA("GuiObject") then
					c:Destroy()
				end
			end
			offerCards = {}
			for i, o in list do
				buildOffer(o, i)
			end
			Kit.cascade(offersGrid.Frame, 0.06, 0.05)
		end
		local nextEnd = nil
		for _, c in offerCards do
			local o = c.offer
			local left = Offers.remaining(o)
			local bought = Offers.bought(o)
			local endsAt = Offers.endsAt(o)
			if left <= 0 then
				c.stock.Text = ""
			elseif (o.limit or 1) > 1 then
				c.stock.Text = "Quedan " .. left
			else
				c.stock.Text = o.period == "once" and "Solo una vez" or ""
			end
			c.sold.Visible = left <= 0
			c.buy:SetColor((o.currency == "robux" or State.get(o.currency) >= o.price) and "green" or "red")
			c.buy:SetEnabled(left > 0)
			if c.prev ~= nil and bought > c.prev and not State.isQuiet() then
				Fx.unlock(c.card, "¡COMPRADO!", 22, 0, true)
				Sound.play("buy", 0.6)
			end
			c.prev = bought
			if endsAt then
				nextEnd = nextEnd and math.min(nextEnd, endsAt) or endsAt
			end
		end
		offersTimer.Text = nextEnd and ("Las ofertas cambian en " .. fmtTime(nextEnd - os.time())) or ""
	end
	refreshOffers(true)
	onShow.offers = function()
		Kit.cascade(offersGrid.Frame, 0.06, 0.05)
	end

	------------------------------------------------------------ PASES
	local passScroll = newPage("passes")
	local pack = Surface.new({ Name = "Pack", Color = "gold", Size = UDim2.new(1, 0, 0, 190), Radius = 20, Lip = 6, LayoutOrder = 1, Parent = passScroll })
	local info = Util.New("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(20, 14), Size = UDim2.new(0.55, 0, 1, -28), Parent = pack.Face })
	local packName = Util.label({ Text = Config.Pack.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Size = UDim2.new(1, 0, 0, 34), Parent = info }, 3.5)
	Util.New("UITextSizeConstraint", { MaxTextSize = 32, MinTextSize = 12, Parent = packName })
	for i, line in Config.Pack.lines do
		local l = Util.label({ Text = line, FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(0, 38 + (i - 1) * 24), Size = UDim2.new(1, 0, 0, 22), Parent = info }, 2)
		Util.New("UITextSizeConstraint", { MaxTextSize = 19, MinTextSize = 9, Parent = l })
	end
	local packBuy = Button.new({
		Text = robux(Config.Pack.price) .. "  (antes " .. Config.Pack.was .. ")",
		Color = "green",
		Shine = true,
		Pulse = true,
		TextSize = 24,
		Size = UDim2.new(1, 0, 0, 50),
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 0, 1, -2),
		Parent = info,
		OnClick = function()
			if not owned("pack_capitan") then
				Actions.buyRobux({ id = "pack_capitan", productId = Config.Pack.productId })
			end
		end,
	})
	local packIcons = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -20, 0.5, 8), Size = UDim2.new(0.38, 0, 0, 60), Parent = pack.Face },
		{ Util.list(10, Enum.FillDirection.Horizontal, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center) })
	for i, name in Config.Pack.icons do
		local cell = Util.New("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(52, 52), LayoutOrder = i, Parent = packIcons })
		Icons.new(name, { Size = UDim2.fromScale(1, 1), Parent = cell })
	end
	pill(pack.Face, "-" .. Config.Pack.discount .. "%", "red", 66, UDim2.new(1, -86, 0, 12))

	local passGrid = Kit.grid(passScroll, 2, 170, 14)
	for i, pass in Config.Passes do
		local card = Surface.new({ Name = pass.id, Color = pass.color, Radius = 20, Lip = 6, LayoutOrder = i, Parent = passGrid.Frame })
		Icons.new(pass.icon, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, -20), Size = UDim2.fromOffset(72, 72), ZIndex = 3, Parent = card.Face })
		local nm = Util.label({ Text = pass.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(98, 36), Size = UDim2.new(1, -112, 0, 28), ZIndex = 3, Parent = card.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 26, MinTextSize = 10, Parent = nm })
		local ds = Util.label({ Text = pass.desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(98, 66), Size = UDim2.new(1, -112, 0, 34), ZIndex = 3, Parent = card.Face }, 1.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 8, Parent = ds })
		if pass.badge then
			pill(card.Face, pass.badge, "red", pass.badge == "MÁS VENDIDO" and 118 or 76, UDim2.fromOffset(98, 8))
		end
		passCards[pass.id] = card
		passButtons[pass.id] = Button.new({
			Name = "Buy_" .. pass.id,
			Text = robux(pass.price),
			Color = "green",
			TextSize = 24,
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -12),
			Size = UDim2.new(1, -28, 0, 44),
			Parent = card.Face,
			OnClick = function()
				if not owned(pass.id) then
					Actions.buyRobux(pass)
				end
			end,
		})
	end
	onShow.passes = function()
		Kit.cascade(passGrid.Frame, 0.05, 0.05)
	end

	------------------------------------------------------------ POCIONES
	local potionScroll = newPage("potions")
	local potionGrid = Kit.grid(potionScroll, 1, 130, 14)
	for i, potion in Config.Potions do
		local card = Surface.new({ Name = potion.id, Color = potion.color, Radius = 20, Lip = 6, LayoutOrder = i, Parent = potionGrid.Frame })
		Icons.new(potion.icon, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, -4), Size = UDim2.fromOffset(72, 72), ZIndex = 3, Parent = card.Face })
		local nm = Util.label({ Text = potion.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(98, 12), Size = UDim2.new(1, -112, 0, 28), ZIndex = 3, Parent = card.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 10, Parent = nm })
		local ds = Util.label({ Text = potion.desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(98, 42), Size = UDim2.new(1, -112, 0, 30), ZIndex = 3, Parent = card.Face }, 1.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 8, Parent = ds })
		Button.new({
			Text = potion.gems .. " gemas",
			Icon = "gems",
			IconSize = 24,
			Color = "green",
			TextSize = 22,
			AnchorPoint = Vector2.new(1, 1),
			Position = UDim2.new(1, -14, 1, -12),
			Size = UDim2.new(1, -112, 0, 40),
			Parent = card.Face,
			OnClick = function()
				Actions.fire("BuyPotion", { id = potion.id })
			end,
		})
	end
	onShow.potions = function()
		Kit.cascade(potionGrid.Frame, 0.06, 0.05)
	end

	------------------------------------------------------------ CAMBIO
	local exchangeScroll = newPage("exchange")
	local function exchangeRow(order, color, icon, title, sub, action)
		local row = Surface.new({ Name = "Exchange_" .. action, Color = color, Size = UDim2.new(1, 0, 0, 96), Radius = 20, Lip = 6, LayoutOrder = order, Parent = exchangeScroll })
		Icons.new(icon, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, -3), Size = UDim2.fromOffset(56, 56), ZIndex = 3, Parent = row.Face })
		local t = Util.label({ Text = title, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.new(0, 82, 0, 16), Size = UDim2.new(0.34, 0, 0, 30), ZIndex = 3, Parent = row.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 28, MinTextSize = 10, Parent = t })
		local s = Util.label({ Text = sub, FontFace = Theme.Fonts.Bold, TextScaled = true, TextColor3 = SOFT, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.new(0, 82, 0, 50), Size = UDim2.new(0.34, 0, 0, 20), ZIndex = 3, Parent = row.Face }, 1.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 8, Parent = s })
		local btns = Util.New("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -14, 0.5, -3), Size = UDim2.new(0.5, 0, 0, 56), ZIndex = 3, Parent = row.Face }, { Util.list(10, Enum.FillDirection.Horizontal) })
		for i, def in { { "x1", "x1" }, { "x10", "x10" }, { "max", "MÁX" } } do
			Button.new({
				Text = def[2],
				Color = "green",
				TextSize = 24,
				Size = UDim2.new(1 / 3, -7, 1, 0),
				LayoutOrder = i,
				Parent = btns,
				OnClick = function()
					Actions.fire(action, { mode = def[1] })
				end,
			})
		end
	end
	exchangeRow(1, "gold", "gems", "Oro a gemas", Config.GoldPerGem .. " oro = 1 gema", "ExchangeGold")
	exchangeRow(2, "green", "gold", "Gemas a oro", "1 gema = " .. Config.GoldPerGem .. " oro", "ExchangeGems")

	------------------------------------------------------------ pestañas
	local tabs = Kit.tabs(win.Body, {
		{ id = "offers", text = "OFERTAS", color = "red" },
		{ id = "passes", text = "PASES", color = "purple" },
		{ id = "potions", text = "POCIONES", color = "blue" },
		{ id = "exchange", text = "CAMBIO", color = "gold" },
	}, showPage, 1, 50)
	tabs:Select("offers")

	------------------------------------------------------------ estado de los pases
	-- El estado inicial solo coloca los sellos; los cambios nuevos sí se celebran.
	local knownOwned = {}
	local function refreshOwned(announce)
		local order = 0
		local any = false
		for _, pass in Config.Passes do
			local b = passButtons[pass.id]
			if owned(pass.id) then
				b:SetText("¡TUYO!")
				b:SetEnabled(false)
				if not knownOwned[pass.id] then
					knownOwned[pass.id] = true
					if announce then
						any = true
						Fx.unlock(passCards[pass.id], "¡TUYO!", 14, order * 0.1)
						order += 1
					else
						Fx.stamp(passCards[pass.id].Root, false)
					end
				end
			end
		end
		if owned("pack_capitan") then
			packBuy:SetText("¡COMPRADO!")
			packBuy:SetEnabled(false)
			if not knownOwned.pack_capitan then
				knownOwned.pack_capitan = true
				if announce then
					any = true
					Fx.unlock(pack, "¡PACK DESBLOQUEADO!", 40, 0)
				else
					Fx.stamp(pack.Root, false)
				end
			end
		end
		if any then
			Sound.play("unlock", 0.6)
		end
	end
	refreshOwned(false)
	State.Changed:Connect(function(key)
		if key == "passes" then
			refreshOwned(not State.isQuiet())
		elseif key == "offers" or key == "gold" or key == "gems" then
			refreshOffers(false)
		end
	end)
	task.spawn(function()
		while true do
			task.wait(1)
			if win.IsOpen then
				refreshOffers(false)
			end
		end
	end)

	win.Opened:Connect(function()
		justBought = {}
		refreshOffers(true)
		if onShow[tabs.Current] then
			onShow[tabs.Current]()
		end
	end)

	local function orient(isPortrait)
		offersGrid.set(isPortrait and 1 or 3, 270)
		passGrid.set(isPortrait and 1 or 2, 170)
		potionGrid.set(isPortrait and 1 or 2, 130)
		pack.Root.Size = UDim2.new(1, 0, 0, isPortrait and 250 or 190)
		info.Size = isPortrait and UDim2.new(1, -40, 0, 150) or UDim2.new(0.55, 0, 1, -28)
		packIcons.AnchorPoint = isPortrait and Vector2.new(0.5, 1) or Vector2.new(1, 0.5)
		packIcons.Position = isPortrait and UDim2.new(0.5, 0, 1, -14) or UDim2.new(1, -20, 0.5, 8)
		packIcons.Size = isPortrait and UDim2.new(1, -40, 0, 60) or UDim2.new(0.38, 0, 0, 60)
	end
	win.OrientationChanged:Connect(orient)
	orient(win:IsPortrait())

	return win
end

return Shop
]===] },
	{ "UI/Screens/Upgrades", [===[
--!nonstrict
-- Mejoras: 6 mejoras permanentes que se compran por niveles con oro o gemas.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local Perks = require(script.Parent.Parent.Perks)
local Actions = require(script.Parent.Parent.Actions)
local Fx = require(script.Parent.Parent.Fx)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Upgrades = { Id = "Upgrades" }

local function effectText(def, level)
	local percent = math.floor(def.perLevel * level * 100 + 0.5)
	local sign = def.field == "rankDiscount" and "-" or "+"
	return sign .. percent .. " % " .. def.label
end

function Upgrades.Build()
	local win = Window.new({
		Id = Upgrades.Id,
		OpenCue = "upgrade_open",
		CloseCue = "upgrade_close",
		Title = "MEJORAS",
		Color = "green",
		Landscape = Vector2.new(1000, 700),
		Portrait = Vector2.new(620, 960),
	})
	local body = win.Body

	Kit.currencyBar(body, 0)

	local holder = Util.New("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 66), Size = UDim2.new(1, 0, 1, -66), Parent = body })
	local scroll = Kit.scroll(holder, 14)
	local grid = Kit.grid(scroll, 1, 190, 16)

	local cards = {}
	for i, def in Config.Upgrades do
		local card = Surface.new({ Name = def.id, Color = def.color, Radius = 20, Lip = 6, LayoutOrder = i, Parent = grid.Frame })

		local iconBox = Util.New("Frame", {
			BackgroundColor3 = Color3.fromRGB(0, 0, 0),
			BackgroundTransparency = 0.7,
			Position = UDim2.fromOffset(14, 14),
			Size = UDim2.fromOffset(80, 80),
			ZIndex = 3,
			Parent = card.Face,
		}, { Util.corner(18) })
		Icons.new(def.icon, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(58, 58), ZIndex = 4, Parent = iconBox })

		local nameL = Util.label({ Text = def.name, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(108, 12), Size = UDim2.new(1, -122, 0, 32), ZIndex = 3, Parent = card.Face }, 3.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 28, MinTextSize = 10, Parent = nameL })
		local descL = Util.label({ Text = def.desc, FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(108, 46), Size = UDim2.new(1, -122, 0, 34), ZIndex = 3, Parent = card.Face }, 2)
		Util.New("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 7, Parent = descL })

		-- casillas de nivel
		local pips = Util.New("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(108, 84), Size = UDim2.new(1, -122, 0, 14), ZIndex = 3, Parent = card.Face },
			{ Util.list(4, Enum.FillDirection.Horizontal) })
		local pipFrames = {}
		for n = 1, def.maxLevel do
			pipFrames[n] = Util.New("Frame", { BackgroundColor3 = Color3.fromRGB(30, 20, 50), Size = UDim2.fromOffset(16, 14), LayoutOrder = n, ZIndex = 3, Parent = pips }, { Util.corner(4), Util.stroke(2) })
		end
		local effectL = Util.label({ RichText = true, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(108, 104), Size = UDim2.new(1, -122, 0, 22), ZIndex = 3, Parent = card.Face }, 2.5)
		Util.New("UITextSizeConstraint", { MaxTextSize = 18, MinTextSize = 7, Parent = effectL })

		local currencyIcon = def.currency == "gold" and "gold" or "gems"
		local buy = Button.new({
			Text = "",
			Icon = currencyIcon,
			IconSize = 30,
			Color = "green",
			TextSize = 26,
			Size = UDim2.new(1, -28, 0, 48),
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -16),
			Parent = card.Face,
			OnClick = function()
				Actions.fire("BuyUpgrade", { id = def.id })
			end,
		})
		cards[def.id] = { def = def, card = card, pips = pipFrames, effect = effectL, buy = buy, lastLevel = nil }
	end

	local function refresh()

		for _, c in cards do
			local def = c.def
			local level = Perks.upgradeLevel(def.id)
			for n, pip in c.pips do
				pip.BackgroundColor3 = n <= level and Theme.Gold or Color3.fromRGB(30, 20, 50)
			end
			if level >= def.maxLevel then
				c.effect.Text = "<font color='rgb(255,230,80)'>" .. effectText(def, level) .. "</font>"
				c.buy:SetText("NIVEL MÁXIMO")
				c.buy:SetEnabled(false)
			else
				local cost = Perks.upgradeCost(def, level)
				c.effect.Text = effectText(def, level) .. "  <font color='rgb(160,255,120)'>→ " .. effectText(def, level + 1) .. "</font>"
				c.buy:SetText(Util.format(cost))
				c.buy:SetEnabled(true)
				c.buy:SetColor(State.get(def.currency) >= cost and "green" or "red")
			end
			if c.lastLevel and level > c.lastLevel and not State.isQuiet() then
				local pip = c.pips[level]
				if pip then
					local ps = pip:FindFirstChildOfClass("UIScale") or Util.New("UIScale", { Parent = pip })
					Util.pop(ps, 1.9)
				end
				Fx.ring(c.card.Face, Theme.Gold, UDim2.fromOffset(54, 54), 200, 0)
				Fx.confetti(c.card.Root, 16)
				Fx.flash(c.card.Face, 20)
			end
			c.lastLevel = level
		end
	end

	State.Changed:Connect(function(key)
		if key == "upgrades" or key == "gold" or key == "gems" or key == "rank" or key == "passes" then
			refresh()
		end
	end)
	win.Opened:Connect(function()
		refresh()
		Kit.cascade(grid.Frame, 0.05, 0.1)
	end)
	win.OrientationChanged:Connect(function(isPortrait)
		if isPortrait then
			grid.set(1, 190)
		else
			grid.set(2, 190)
		end
	end)
	refresh()
	return win
end

return Upgrades
]===] },
	{ "UI/Screens/Welcome", [===[
--!nonstrict
-- Bienvenida: 4 consejos y botón "A JUGAR". Se abre sola la primera vez.

local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.Theme)
local Config = require(script.Parent.Parent.Config)
local State = require(script.Parent.Parent.State)
local Icons = require(script.Parent.Parent.Icons)
local UIManager = require(script.Parent.Parent.UIManager)
local Window = require(script.Parent.Parent.Components.Window)
local Surface = require(script.Parent.Parent.Components.Surface)
local Button = require(script.Parent.Parent.Components.Button)
local Kit = require(script.Parent.Parent.Components.Kit)

local Welcome = { Id = "Welcome" }

local TITLE_COLORS = {
	purple = Color3.fromRGB(210, 90, 255),
	green = Color3.fromRGB(140, 255, 60),
	blue = Color3.fromRGB(70, 214, 255),
	gold = Color3.fromRGB(255, 214, 0),
}

function Welcome.Build()
	local pink, purple = Theme.Palettes.pink, Theme.Palettes.purple
	local win = Window.new({
		Id = Welcome.Id,
		OpenCue = "welcome_open",
		CloseCue = "close",
		Title = "BIENVENIDO",
		Color = { top = pink.top, bottom = purple.bottom, lip = purple.lip },
		Landscape = Vector2.new(820, 580),
		Portrait = Vector2.new(620, 900),
	})

	local grid = Kit.grid(win.Body, 1, 150, 14)
	for i, tip in Config.Tips do
		local c = Surface.new({ Color = "dark", Radius = 20, Lip = 5, LayoutOrder = i, Parent = grid.Frame })
		Icons.new(tip.icon, { AnchorPoint = Vector2.new(0, 0), Position = UDim2.fromOffset(14, 14), Size = UDim2.fromOffset(52, 52), ZIndex = 3, Parent = c.Face })
		local t = Util.label({ Text = tip.title, TextColor3 = TITLE_COLORS[tip.color] or Theme.Gold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(76, 22), Size = UDim2.new(1, -90, 0, 34), Parent = c.Face }, 3)
		Util.New("UITextSizeConstraint", { MaxTextSize = 28, MinTextSize = 10, Parent = t })
		local d = Util.label({ Text = tip.text, FontFace = Theme.Fonts.Bold, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(16, 76), Size = UDim2.new(1, -32, 1, -88), Parent = c.Face }, 2)
		Util.New("UITextSizeConstraint", { MaxTextSize = 19, MinTextSize = 8, Parent = d })
	end
	grid.set(2, 150)

	Button.new({
		Text = "A JUGAR",
		Color = "green",
		Shine = true,
		TextSize = 34,
		Size = UDim2.fromOffset(300, 66),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, 0),
		Parent = win.Body,
		OnClick = function()
			UIManager.close(Welcome.Id)
		end,
	})

	win.Closed:Connect(function()
		State.set("seenWelcome", true)
	end)
	win.OrientationChanged:Connect(function(isPortrait)
		if isPortrait then
			grid.set(1, 150)
		else
			grid.set(2, 150)
		end
	end)
	return win
end

return Welcome
]===] },
	{ "UI/Sound", [===[
--!nonstrict
-- Sound: sonidos de UI. Todo se construye con los sonidos que ya trae el cliente de Roblox
-- (un "ping", un "tic" y un "golpe") tocados a distintas alturas y en secuencia, así cada
-- apartado tiene su propio sonido de entrar/salir, y las recompensas suenan a fanfarria.
--
-- Para usar tus propios sonidos: Sound.Custom["shop_open"] = "rbxassetid://123" (reemplaza
-- la secuencia entera por ese sonido). Un id vacío "" silencia ese sonido.

local SoundService = game:GetService("SoundService")

local Util = require(script.Parent.Util)

local Sound = {}

Sound.Base = {
	ping = "rbxasset://sounds/electronicpingshort.wav",
	tick = "rbxasset://sounds/switch.wav",
	thud = "rbxasset://sounds/uuhhh.mp3",
}

Sound.Custom = {} -- [nombreDelSonido] = "rbxassetid://..."

-- Cada nota: { sonido base, velocidad (altura), retraso en segundos, volumen }
local function arp(base, pitches, step, volume)
	local notes = {}
	for i, p in pitches do
		table.insert(notes, { base, p, (i - 1) * step, volume })
	end
	return notes
end

local function join(...)
	local out = {}
	for _, list in { ... } do
		for _, n in list do
			table.insert(out, n)
		end
	end
	return out
end

Sound.Cues = {
	-- genéricos
	click = { { "tick", 1.0, 0, 0.45 } },
	tab = { { "tick", 1.7, 0, 0.28 } },
	hover = { { "tick", 2.3, 0, 0.07 } },
	pop = { { "ping", 2.2, 0, 0.15 } },
	whoosh = { { "tick", 0.55, 0, 0.22 }, { "tick", 0.8, 0.05, 0.14 } },
	open = { { "tick", 1.35, 0, 0.35 }, { "ping", 1.5, 0.05, 0.12 } },
	close = { { "tick", 0.85, 0, 0.3 }, { "ping", 1.0, 0.04, 0.1 } },
	toggle_on = { { "ping", 1.8, 0, 0.25 }, { "ping", 2.4, 0.06, 0.2 } },
	toggle_off = { { "ping", 1.4, 0, 0.22 }, { "ping", 1.0, 0.06, 0.18 } },
	error = { { "thud", 1.0, 0, 0.3 }, { "tick", 0.5, 0, 0.45 } },

	-- dinero
	coin = { { "ping", 2.0, 0, 0.25 } },
	gem = { { "ping", 2.6, 0, 0.25 }, { "ping", 3.2, 0.05, 0.2 } },
	buy = { { "ping", 1.5, 0, 0.35 }, { "ping", 2.0, 0.07, 0.35 }, { "ping", 3.0, 0.14, 0.3 } },

	-- recompensas
	reward = arp("ping", { 1.0, 1.26, 1.5, 2.0 }, 0.08, 0.3),
	unlock = { { "ping", 1.5, 0, 0.3 }, { "ping", 2.0, 0.06, 0.3 }, { "ping", 3.0, 0.12, 0.3 }, { "tick", 1.6, 0, 0.3 } },
	levelup = join(arp("ping", { 1.0, 1.26, 1.5, 2.0, 2.52, 3.0 }, 0.075, 0.3), { { "ping", 2.0, 0.55, 0.3 }, { "ping", 3.0, 0.55, 0.3 } }),
	rankup = join(
		arp("ping", { 0.75, 1.0, 1.26, 1.5 }, 0.11, 0.35),
		{ { "ping", 1.0, 0.55, 0.35 }, { "ping", 1.5, 0.55, 0.35 }, { "ping", 2.0, 0.55, 0.35 }, { "ping", 2.52, 0.7, 0.3 }, { "ping", 3.0, 0.85, 0.28 } }
	),

	-- entrar / salir de cada apartado
	shop_open = { { "tick", 1.2, 0, 0.3 }, { "ping", 2.0, 0.03, 0.25 }, { "ping", 2.52, 0.1, 0.2 }, { "ping", 3.0, 0.17, 0.18 } },
	shop_close = { { "ping", 1.5, 0, 0.2 }, { "ping", 1.0, 0.07, 0.15 }, { "tick", 0.8, 0.02, 0.25 } },
	rank_open = { { "tick", 0.9, 0, 0.3 }, { "ping", 1.0, 0.04, 0.3 }, { "ping", 1.5, 0.13, 0.25 }, { "ping", 2.0, 0.22, 0.25 } },
	rank_close = { { "ping", 1.5, 0, 0.2 }, { "ping", 1.0, 0.08, 0.2 } },
	upgrade_open = arp("ping", { 1.26, 1.5, 1.89, 2.52 }, 0.06, 0.24),
	upgrade_close = { { "ping", 1.89, 0, 0.18 }, { "ping", 1.26, 0.06, 0.15 } },
	bag_open = { { "tick", 0.7, 0, 0.45 }, { "tick", 0.9, 0.07, 0.3 }, { "tick", 0.6, 0.14, 0.25 } },
	bag_close = { { "tick", 0.8, 0, 0.35 }, { "tick", 0.6, 0.06, 0.3 } },
	modes_open = { { "thud", 0.7, 0, 0.18 }, { "ping", 0.6, 0.02, 0.4 }, { "ping", 0.8, 0.12, 0.35 }, { "tick", 0.6, 0.12, 0.35 } },
	modes_close = { { "ping", 0.8, 0, 0.3 }, { "ping", 0.6, 0.08, 0.3 } },
	reward_open = { { "ping", 2.4, 0, 0.2 }, { "ping", 3.0, 0.06, 0.18 }, { "ping", 2.8, 0.12, 0.16 }, { "ping", 3.5, 0.18, 0.14 } },
	reward_close = { { "ping", 2.4, 0, 0.15 }, { "ping", 1.8, 0.06, 0.12 } },
	index_open = { { "tick", 0.95, 0, 0.35 }, { "tick", 1.15, 0.07, 0.25 }, { "ping", 1.7, 0.12, 0.15 } },
	index_close = { { "tick", 1.0, 0, 0.3 }, { "tick", 0.8, 0.06, 0.25 } },
	settings_open = { { "tick", 1.0, 0, 0.35 }, { "tick", 1.4, 0.05, 0.3 } },
	settings_close = { { "tick", 1.4, 0, 0.3 }, { "tick", 1.0, 0.05, 0.25 } },
	welcome_open = arp("ping", { 1.0, 1.5, 2.0, 3.0 }, 0.09, 0.28),
}

local function playNote(base, speed, volume)
	local id = Sound.Base[base]
	if not id or id == "" then
		return
	end
	local s = Instance.new("Sound")
	s.SoundId = id
	s.Volume = math.clamp(volume * (Util.Flags.SoundVolume or 1), 0, 2)
	s.PlaybackSpeed = speed
	s.Parent = SoundService
	s.Ended:Once(function()
		s:Destroy()
	end)
	s:Play()
	task.delay(4, function()
		if s.Parent then
			s:Destroy()
		end
	end)
end

local function playId(id, volume, speed)
	if id == "" then
		return
	end
	local s = Instance.new("Sound")
	s.SoundId = id
	s.Volume = math.clamp(volume * (Util.Flags.SoundVolume or 1), 0, 2)
	s.PlaybackSpeed = speed or 1
	s.Parent = SoundService
	s.Ended:Once(function()
		s:Destroy()
	end)
	s:Play()
	task.delay(6, function()
		if s.Parent then
			s:Destroy()
		end
	end)
end

-- Toca un sonido de la tabla Cues. "mul" sube o baja su volumen (1 = normal).
function Sound.cue(name, mul)
	if not Util.Flags.SoundOn then
		return
	end
	mul = mul or 1
	local custom = Sound.Custom[name]
	if custom ~= nil then
		playId(custom, 0.5 * mul, 1)
		return
	end
	local notes = Sound.Cues[name]
	if not notes then
		return
	end
	for _, n in notes do
		if n[3] <= 0 then
			playNote(n[1], n[2], n[4] * mul)
		else
			task.delay(n[3], function()
				if Util.Flags.SoundOn then
					playNote(n[1], n[2], n[4] * mul)
				end
			end)
		end
	end
end

-- Compatibilidad: Sound.play("nombre", volumen). El volumen 0.5 es el normal.
function Sound.play(name, volume)
	Sound.cue(name, (volume or 0.5) / 0.5)
end

return Sound
]===] },
	{ "UI/State", [===[
--!nonstrict
-- State: lo que el UI MUESTRA. El UI no calcula el juego: el servidor manda el estado
-- (State.patch) y el UI lo dibuja. En modo demo se rellena con datos de ejemplo.

local Util = require(script.Parent.Util)

local State = {}

-- Se dispara con (clave, valorNuevo, valorAnterior).
State.Changed = Util.Signal()
-- Eventos puntuales: (slot, segundos)
State.AbilityCooldown = Util.Signal()

State.Data = {
	gold = 0,
	gems = 0,
	level = 1,
	xp = 0,
	xpMax = 100,
	rank = "novato",
	xpBoost = nil, -- { mult = 2, endsAt = os.time() + n }
	objective = { title = "Ve a Arabasta", sub = "Nivel recomendado 1" },
	inventory = {}, -- { [itemId] = cantidad }
	passes = {}, -- { [passId] = true }
	offers = {}, -- { [offerId] = { n = compras, p = periodo } }
	upgrades = {}, -- { [upgradeId] = nivel }
	streak = 0, -- días seguidos
	dailyClaimedToday = false,
	timeClaimed = {}, -- { [índice] = true }
	seenWelcome = false,
	sessionStart = os.clock(),
}

function State.get(key)
	return State.Data[key]
end

function State.set(key, value)
	local old = State.Data[key]
	State.Data[key] = value
	State.Changed:Fire(key, value, old)
end

-- El servidor puede llamar a esto con una tabla parcial: { gold = 120, level = 8 }
-- Mientras llega la primera sincronización (y un par de segundos después) el UI no celebra
-- nada: así no salen "¡NIVEL 12!" ni confeti solo por entrar al juego.
local firstPatchAt = nil
function State.isQuiet()
	return firstPatchAt == nil or (os.clock() - firstPatchAt) < 2
end

function State.patch(tbl)
	if firstPatchAt == nil then
		firstPatchAt = os.clock()
	end
	for key, value in tbl do
		State.set(key, value)
	end
end

function State.addItem(id, amount)
	local inv = table.clone(State.Data.inventory)
	inv[id] = (inv[id] or 0) + amount
	if inv[id] <= 0 then
		inv[id] = nil
	end
	State.set("inventory", inv)
end

function State.minutesPlayed()
	return (os.clock() - State.Data.sessionStart) / 60
end

-- Datos de ejemplo para ver el UI vivo en Studio sin servidor.
function State.loadDemo()
	State.patch({
		gold = 12480,
		gems = 85,
		level = 7,
		xp = 340,
		xpMax = 600,
		rank = "novato",
		inventory = { xp10 = 2, llave_dorada = 1, fruta_brasa = 1, anillo_brasa = 1, hierro = 24, escama = 3 },
		streak = 0,
		dailyClaimedToday = false,
	})
end

return State
]===] },
	{ "UI/Theme", [===[
--!strict
-- Theme: paleta, fuentes y "vocabulario" de animaciones. Todo el UI sale de aquí,
-- así cambiar el estilo de TODO el juego es tocar este archivo.

local Theme = {}

export type Palette = { top: Color3, bottom: Color3, lip: Color3 }

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local function pal(a: Color3, b: Color3, c: Color3): any
	-- campos con nombre para el sistema de componentes y [1][2][3] para los iconos vectoriales
	return { top = a, bottom = b, lip = c, a, b, c }
end

Theme.Palettes = {
	green  = pal(rgb(126, 240, 70), rgb(40, 196, 64), rgb(16, 132, 46)),
	gold   = pal(rgb(255, 226, 70), rgb(255, 162, 24), rgb(182, 100, 0)),
	orange = pal(rgb(255, 172, 56), rgb(240, 112, 22), rgb(150, 70, 10)),
	purple = pal(rgb(192, 104, 255), rgb(132, 62, 232), rgb(86, 38, 172)),
	blue   = pal(rgb(72, 192, 255), rgb(38, 112, 242), rgb(20, 68, 172)),
	red    = pal(rgb(255, 96, 100), rgb(226, 44, 58), rgb(152, 20, 36)),
	pink   = pal(rgb(255, 116, 212), rgb(204, 64, 236), rgb(122, 32, 172)),
	crimson = pal(rgb(244, 70, 112), rgb(198, 30, 82), rgb(124, 14, 52)),
	amber  = pal(rgb(255, 216, 60), rgb(255, 160, 20), rgb(184, 108, 0)),
	hudShop   = pal(rgb(255, 210, 64), rgb(255, 150, 26), rgb(162, 88, 18)),
	hudPurple = pal(rgb(198, 100, 255), rgb(142, 54, 232), rgb(90, 32, 172)),
	hudBlue   = pal(rgb(84, 210, 255), rgb(30, 152, 242), rgb(16, 98, 172)),
	white  = pal(rgb(255, 255, 255), rgb(238, 242, 252), rgb(168, 176, 200)),
	dark   = pal(rgb(70, 48, 142), rgb(48, 30, 102), rgb(26, 16, 62)),
	slate  = pal(rgb(104, 94, 160), rgb(74, 66, 124), rgb(42, 34, 82)),
	night  = pal(rgb(44, 44, 54), rgb(30, 30, 38), rgb(14, 14, 20)),
	gray   = pal(rgb(176, 180, 196), rgb(124, 128, 146), rgb(82, 86, 102)),
} :: { [string]: Palette }

function Theme.palette(nameOrPalette: any): Palette
	if type(nameOrPalette) == "table" then
		return nameOrPalette :: Palette
	end
	return Theme.Palettes[nameOrPalette :: string] or Theme.Palettes.green
end

Theme.Ink = Color3.new(0, 0, 0)
Theme.White = Color3.new(1, 1, 1)
Theme.Gold = rgb(255, 214, 0)
Theme.Lime = rgb(150, 255, 40)
Theme.Cyan = rgb(60, 210, 255)
Theme.Danger = rgb(255, 70, 80)
Theme.Muted = rgb(190, 184, 220)

Theme.Rarity = {
	comun = rgb(190, 194, 210),
	rara = rgb(60, 170, 255),
	epica = rgb(190, 70, 255),
	legendaria = rgb(255, 190, 20),
} :: { [string]: Color3 }

Theme.Fonts = {
	Title = Font.new("rbxasset://fonts/families/Montserrat.json", Enum.FontWeight.Heavy),
	Bold = Font.new("rbxasset://fonts/families/Montserrat.json", Enum.FontWeight.Bold),
	Medium = Font.new("rbxasset://fonts/families/Montserrat.json", Enum.FontWeight.SemiBold),
}

Theme.Tween = {
	Fast = TweenInfo.new(0.12, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
	Pop = TweenInfo.new(0.28, Enum.EasingStyle.Back, Enum.EasingDirection.Out),
	Open = TweenInfo.new(0.34, Enum.EasingStyle.Back, Enum.EasingDirection.Out),
	Fade = TweenInfo.new(0.22, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
	Close = TweenInfo.new(0.16, Enum.EasingStyle.Quad, Enum.EasingDirection.In),
	Smooth = TweenInfo.new(0.45, Enum.EasingStyle.Quart, Enum.EasingDirection.Out),
	Bar = TweenInfo.new(0.6, Enum.EasingStyle.Quint, Enum.EasingDirection.Out),
}

-- Textura de "tacos" (studs) que llevan botones, tarjetas y ventanas. Vacío = sin patrón.
Theme.Assets = {
	StudTile = "rbxassetid://3014551673", -- decal público de tacos (2x2 studs por imagen)
}

return Theme
]===] },
	{ "UI/Toast", [===[
--!nonstrict
-- Toast: avisos cortos arriba al centro ("+2 gemas", "No tienes suficiente oro"...).

local Util = require(script.Parent.Util)
local Theme = require(script.Parent.Theme)
local Sound = require(script.Parent.Sound)
local Responsive = require(script.Parent.Responsive)
local Surface = require(script.Parent.Components.Surface)

local Toast = {}

local layer = nil
local layerScale = nil
local live = {}
local counter = 0

local COLORS = { ok = "green", error = "red", info = "blue", reward = "gold" }
local GLYPHS = { ok = "✔", error = "!", info = "i", reward = "★" }
local SOUNDS = { ok = "coin", error = "error", info = "click", reward = "reward" }

function Toast.init(parentLayer)
	layer = Util.New("Frame", {
		Name = "Toasts",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 64),
		Size = UDim2.fromOffset(460, 400),
		ZIndex = 50,
		Parent = parentLayer,
	}, { Util.list(8, Enum.FillDirection.Vertical, Enum.HorizontalAlignment.Center) })
	layerScale = Util.New("UIScale", { Scale = Responsive.hudScale(), Parent = layer })
	Responsive.Changed:Connect(function()
		layerScale.Scale = Responsive.hudScale()
	end)
end

function Toast.show(text, kind)
	if not layer then
		return
	end
	kind = kind or "info"
	Sound.play(SOUNDS[kind] or "click", 0.4)

	counter += 1
	local slot = Util.New("Frame", {
		Name = "ToastSlot",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, 54),
		LayoutOrder = counter,
		Parent = layer,
	})
	local mover = Util.New("Frame", {
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, -90),
		Size = UDim2.new(1, -20, 1, 0),
		Parent = slot,
	})
	local pill = Surface.new({ Color = COLORS[kind] or "blue", Radius = 16, Lip = 5, Parent = mover })
	Util.label({
		Text = text,
		TextScaled = true,
		Size = UDim2.new(1, -66, 1, -10),
		Position = UDim2.fromOffset(52, 3),
		Parent = pill.Face,
	}, 2.5)
	local icon = Util.New("Frame", {
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.68,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 10, 0.5, -1),
		Size = UDim2.fromOffset(30, 30),
		ZIndex = 3,
		Parent = pill.Face,
	}, { Util.corner(15) })
	Util.label({ Text = GLYPHS[kind] or "i", TextSize = 18, Size = UDim2.fromScale(1, 1), ZIndex = 4, Parent = icon }, 0)
	local iconScale = Util.New("UIScale", { Parent = icon })
	task.delay(0.25, function()
		if icon.Parent then
			Util.pop(iconScale, 1.5)
		end
	end)
	Util.New("UITextSizeConstraint", { MaxTextSize = 24, MinTextSize = 10, Parent = pill.Face:FindFirstChildOfClass("TextLabel") })

	table.insert(live, slot)
	if #live > 4 then
		local oldest = table.remove(live, 1)
		if oldest then
			oldest:Destroy()
		end
	end

	Util.tween(mover, Theme.Tween.Pop, { Position = UDim2.new(0.5, 0, 0, 0) })
	task.delay(2.6, function()
		if not slot.Parent then
			return
		end
		Util.tween(mover, Theme.Tween.Close, { Position = UDim2.new(0.5, 0, 0, -90) }, function()
			local idx = table.find(live, slot)
			if idx then
				table.remove(live, idx)
			end
			slot:Destroy()
		end)
	end)
end

return Toast
]===] },
	{ "UI/UIManager", [===[
--!nonstrict
-- UIManager: crea el ScreenGui, las capas (HUD, fondo oscuro, ventanas, avisos, efectos)
-- y controla qué ventana está abierta. Solo hay UNA ventana abierta a la vez.

local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local Workspace = game:GetService("Workspace")
local ContextActionService = game:GetService("ContextActionService")

local Util = require(script.Parent.Util)
local Theme = require(script.Parent.Theme)
local Toast = require(script.Parent.Toast)
local Responsive = require(script.Parent.Responsive)

local UIManager = {}
UIManager.Layers = {}
UIManager.OpenChanged = Util.Signal() -- (idAbierto | nil)

local windows = {}
local current = nil
local gui = nil
local dim = nil
local blur = nil

-- Ajuste "Desenfoque de fondo" (lo cambia la pantalla Ajustes).
UIManager.BlurEnabled = true

local function updateBackdrop()
	if not dim then
		return
	end
	local open = current ~= nil
	if open then
		dim.Visible = true
		Util.tween(dim, Theme.Tween.Fade, { BackgroundTransparency = 0.45 })
	else
		Util.tween(dim, Theme.Tween.Fade, { BackgroundTransparency = 1 }, function()
			if not current then
				dim.Visible = false
			end
		end)
	end
	if blur then
		local target = 0
		if open and UIManager.BlurEnabled then
			target = 16
		end
		Util.tween(blur, Theme.Tween.Fade, { Size = target })
	end
end

function UIManager.refreshBlur()
	updateBackdrop()
end

function UIManager.init()
	local player = Players.LocalPlayer
	local playerGui = player:WaitForChild("PlayerGui")

	local old = playerGui:FindFirstChild("FolkUI")
	if old then
		old:Destroy()
	end

	gui = Util.New("ScreenGui", {
		Name = "FolkUI",
		ResetOnSpawn = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		DisplayOrder = 10,
	})
	-- Márgenes seguros: se dejan los de Roblox por defecto (no tocar ScreenInsets aquí;
	-- forzarlo hacía que Studio calculara un área de pantalla minúscula).

	local function layer(name, z)
		local f = Util.New("Frame", {
			Name = name,
			BackgroundTransparency = 1,
			Size = UDim2.fromScale(1, 1),
			ZIndex = z,
			Parent = gui,
		})
		UIManager.Layers[name] = f
		return f
	end

	layer("HUD", 1)

	dim = Util.New("TextButton", {
		Name = "Dim",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 5,
		Visible = false,
		Parent = gui,
	})
	dim.Activated:Connect(function()
		UIManager.closeAll()
	end)

	layer("Windows", 10)
	layer("Fx", 60)
	local toastLayer = layer("Toasts", 70)
	Toast.init(toastLayer)

	blur = Lighting:FindFirstChild("FolkUIBlur")
	if not blur then
		blur = Util.New("BlurEffect", { Name = "FolkUIBlur", Size = 0, Parent = Lighting })
	end

	-- Mando: B cierra la ventana abierta.
	ContextActionService:BindAction("FolkUIClose", function(_, state)
		if state == Enum.UserInputState.Begin and current then
			UIManager.closeAll()
			return Enum.ContextActionResult.Sink
		end
		return Enum.ContextActionResult.Pass
	end, false, Enum.KeyCode.ButtonB)

	gui.Parent = playerGui
	Responsive.setGui(gui)

	-- Red de seguridad: si el área del ScreenGui sale absurdamente pequeña
	-- (pasa con ciertos márgenes seguros en Studio), se quitan los márgenes.
	task.defer(function()
		task.wait(0.2)
		local cam = Workspace.CurrentCamera
		if cam and gui.AbsoluteSize.Y < cam.ViewportSize.Y * 0.6 then
			warn("[UI] Área del ScreenGui demasiado pequeña (" .. tostring(gui.AbsoluteSize) .. "): se quitan los márgenes seguros.")
			pcall(function()
				gui.ScreenInsets = Enum.ScreenInsets.None
			end)
			gui.IgnoreGuiInset = true
			Responsive.Changed:Fire()
		end
	end)
	return gui
end

function UIManager.register(id, window)
	windows[id] = window
	window.Holder.Parent = UIManager.Layers.Windows
end

-- Construcción perezosa: el arranque solo crea el HUD; cada ventana se construye en segundo
-- plano (o en el momento de abrirla, si el jugador llega antes). Así no hay un pico de 5.000
-- instancias al entrar.
local builders = {}
function UIManager.registerLazy(id, builder)
	builders[id] = builder
end

function UIManager.build(id)
	if windows[id] then
		return windows[id]
	end
	local builder = builders[id]
	if not builder then
		return nil
	end
	builders[id] = nil
	local ok, result = pcall(builder)
	if not ok then
		warn("[UI] Error construyendo " .. tostring(id) .. ": " .. tostring(result))
		return nil
	end
	UIManager.register(id, result)
	return result
end

function UIManager.open(id, data)
	local w = windows[id] or UIManager.build(id)
	if not w then
		warn("[UI] Ventana no registrada: " .. tostring(id))
		return
	end
	if current and current ~= id then
		windows[current]:Close()
	end
	current = id
	updateBackdrop()
	w:Open(data)
	UIManager.OpenChanged:Fire(id)
end

function UIManager.close(id)
	local w = windows[id]
	if not w then
		return
	end
	w:Close()
	if current == id then
		current = nil
		updateBackdrop()
		UIManager.OpenChanged:Fire(nil)
	end
end

function UIManager.closeAll()
	if current then
		UIManager.close(current)
	end
end

function UIManager.toggle(id)
	if current == id then
		UIManager.close(id)
	else
		UIManager.open(id)
	end
end

function UIManager.current()
	return current
end

function UIManager.count()
	local n = 0
	for _ in windows do
		n += 1
	end
	return n
end

return UIManager
]===] },
	{ "UI/Util", [===[
--!nonstrict
-- Util: creación de instancias, tweens cancelables, señales y números.

local TweenService = game:GetService("TweenService")

local Util = {}

-- Ajustes globales que lee todo el UI (los cambia la pantalla de Ajustes).
Util.Flags = {
	ReduceMotion = false,
	SoundOn = true,
	SoundVolume = 1,
	UIScaleMul = 1,
}

------------------------------------------------------------------ Señales
local Signal = {}
Signal.__index = Signal

function Util.Signal()
	return setmetatable({ _handlers = {} }, Signal)
end

function Signal:Connect(fn)
	local conn = { fn = fn, connected = true }
	table.insert(self._handlers, conn)
	return {
		Disconnect = function()
			conn.connected = false
		end,
	}
end

function Signal:Fire(...)
	local list = self._handlers
	for i = #list, 1, -1 do
		if not list[i].connected then
			table.remove(list, i)
		end
	end
	for _, conn in table.clone(list) do
		if conn.connected then
			task.spawn(conn.fn, ...)
		end
	end
end

------------------------------------------------------------------ Instancias
function Util.New(className, props, children)
	local inst = Instance.new(className)
	if inst:IsA("GuiObject") then
		inst.BorderSizePixel = 0
		if not inst:IsA("Frame") and not inst:IsA("ScrollingFrame") and not inst:IsA("CanvasGroup") then
			inst.BackgroundTransparency = 1
		end
	end
	local parent = nil
	if props then
		for key, value in props do
			if key == "Parent" then
				parent = value
			else
				inst[key] = value
			end
		end
	end
	if children then
		for _, child in children do
			child.Parent = inst
		end
	end
	if parent then
		inst.Parent = parent
	end
	return inst
end

function Util.corner(radius)
	return Util.New("UICorner", { CornerRadius = UDim.new(0, radius) })
end

function Util.stroke(thickness, color)
	return Util.New("UIStroke", {
		Thickness = thickness or 3,
		Color = color or Color3.new(0, 0, 0),
		LineJoinMode = Enum.LineJoinMode.Round,
	})
end

function Util.gradient(top, bottom, rotation)
	return Util.New("UIGradient", {
		Color = ColorSequence.new(top, bottom),
		Rotation = rotation or 90,
	})
end

function Util.padding(all, left, top, right, bottom)
	return Util.New("UIPadding", {
		PaddingLeft = UDim.new(0, left or all),
		PaddingTop = UDim.new(0, top or all),
		PaddingRight = UDim.new(0, right or all),
		PaddingBottom = UDim.new(0, bottom or all),
	})
end

function Util.list(padding, direction, hAlign, vAlign)
	return Util.New("UIListLayout", {
		Padding = UDim.new(0, padding or 8),
		FillDirection = direction or Enum.FillDirection.Vertical,
		HorizontalAlignment = hAlign or Enum.HorizontalAlignment.Left,
		VerticalAlignment = vAlign or Enum.VerticalAlignment.Top,
		SortOrder = Enum.SortOrder.LayoutOrder,
	})
end

-- Texto con borde negro grueso (el look de las capturas).
function Util.label(props, strokeThickness)
	local Theme = require(script.Parent.Theme)
	local merged = {
		FontFace = Theme.Fonts.Title,
		TextColor3 = Color3.new(1, 1, 1),
		TextSize = 20,
		TextWrapped = true,
		RichText = false,
	}
	for k, v in props do
		merged[k] = v
	end
	local lbl = Util.New("TextLabel", merged)
	if strokeThickness ~= 0 then
		local st = Util.stroke(strokeThickness or 2.5)
		st.LineJoinMode = Enum.LineJoinMode.Bevel
		st.Parent = lbl
	end
	return lbl
end

------------------------------------------------------------------ Animación
local active = setmetatable({}, { __mode = "k" })

-- Tween que cancela el anterior sobre la misma propiedad. Respeta "Reducir animaciones".
function Util.tween(inst, info, goal, onDone)
	if Util.Flags.ReduceMotion then
		for key, value in goal do
			inst[key] = value
		end
		if onDone then
			task.defer(onDone)
		end
		return nil
	end
	local perInst = active[inst]
	if not perInst then
		perInst = {}
		active[inst] = perInst
	end
	for key in goal do
		local old = perInst[key]
		if old then
			old:Cancel()
		end
	end
	local tw = TweenService:Create(inst, info, goal)
	for key in goal do
		perInst[key] = tw
	end
	if onDone then
		tw.Completed:Once(function(state)
			if state == Enum.PlaybackState.Completed then
				onDone()
			end
		end)
	end
	tw:Play()
	return tw
end

-- Escala "pop": sube un poco y vuelve (feedback de pulsación / recompensa).
function Util.pop(uiScale, amount)
	if Util.Flags.ReduceMotion then
		return
	end
	uiScale.Scale = amount or 1.14
	Util.tween(uiScale, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 })
end

-- ¿Está el GuiObject realmente visible en pantalla (toda la cadena de padres)?
function Util.isShown(gui)
	local cur = gui
	while cur do
		if cur:IsA("GuiObject") and not cur.Visible then
			return false
		end
		if cur:IsA("LayerCollector") then
			return cur.Enabled
		end
		cur = cur.Parent
	end
	return false
end

------------------------------------------------------------------ Números
function Util.format(n)
	local s = tostring(math.floor(n + 0.5))
	local reversed = s:reverse()
	local spaced = reversed:gsub("(%d%d%d)", "%1.")
	local out = spaced:reverse()
	if out:sub(1, 1) == "." then
		out = out:sub(2)
	end
	return out
end

function Util.compact(n)
	if n >= 1e9 then
		return string.format("%.1fB", n / 1e9)
	elseif n >= 1e7 then
		return string.format("%.1fM", n / 1e6)
	end
	return Util.format(n)
end

function Util.clock(seconds)
	seconds = math.max(0, math.floor(seconds))
	return string.format("%02d:%02d", seconds // 60, seconds % 60)
end

local counters = setmetatable({}, { __mode = "k" })

-- Cuenta animada de un número en un TextLabel.
function Util.countUp(label, from, to, duration, fmt)
	local f = fmt or Util.format
	local prev = counters[label]
	if prev then
		prev.conn:Disconnect()
		prev.tween:Cancel()
		prev.value:Destroy()
		counters[label] = nil
	end
	if Util.Flags.ReduceMotion or from == to then
		label.Text = f(to)
		return
	end
	local value = Instance.new("NumberValue")
	value.Value = from
	local conn = value.Changed:Connect(function(v)
		label.Text = f(v)
	end)
	local tw = TweenService:Create(
		value,
		TweenInfo.new(duration or 0.6, Enum.EasingStyle.Quart, Enum.EasingDirection.Out),
		{ Value = to }
	)
	counters[label] = { conn = conn, tween = tw, value = value }
	tw.Completed:Once(function()
		if counters[label] and counters[label].value == value then
			counters[label] = nil
		end
		conn:Disconnect()
		label.Text = f(to)
		value:Destroy()
	end)
	tw:Play()
end

return Util
]===] },
}

for _, entry in modules do
	local path, source = entry[1], entry[2]
	local parts = string.split(path, "/")
	local parent = root
	for i = 1, #parts - 1 do
		parent = ensureFolder(parent, parts[i])
	end
	local m = Instance.new("ModuleScript")
	m.Name = parts[#parts]
	m.Source = source
	m.Parent = parent
end

root.Parent = scripts
ChangeHistoryService:SetWaypoint("Instalar Folk UI")
print("[Folk UI] Instalado: StarterPlayerScripts > FolkClient (" .. #modules .. " módulos). Pulsa Play para verlo.")
