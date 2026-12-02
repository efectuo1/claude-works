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
local Progression = require(ReplicatedStorage.Shared.Util.Progression)
local Rewards = require(ReplicatedStorage.Shared.Util.Rewards)
local Shop = require(ReplicatedStorage.Shared.Definitions.Shop)
local Potions = require(ReplicatedStorage.Shared.Definitions.Potions)
local Abilities = require(ReplicatedStorage.Shared.Definitions.Abilities)
local Types = require(ReplicatedStorage.Shared.Types)
local MarketplaceService = game:GetService("MarketplaceService")
-- Si el módulo de imágenes no está, el HUD sigue funcionando con sus iconos de respaldo.
local okAssets, UiAssets = pcall(function()
	return require(ReplicatedStorage.Shared.Definitions.UiAssets)
end)
if not okAssets then
	warn("[FolkHud] no encontré UiAssets; uso los iconos de respaldo")
	UiAssets = { get = function(_: string): string? return nil end }
end
local M = require(ReplicatedStorage:WaitForChild("FolkStudUI"))
local H = M.helpers
local Label = require(ReplicatedStorage.Ui.Label)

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
	skip = "Cerrar",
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
		setLabel(rankStage, "Warn", `Coste: {compact(nxt.cost.gold)} oro · {nxt.cost.gems} gemas · nivel {nxt.minLevel}`)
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
		M.show(rankGui, false)
	end,
})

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
			table.insert(passOffers, { id = item.id, title = item.title, desc = item.desc, price = item.price, glyph = item.glyph, art = UiAssets.get(PASS_ART[item.id] or ""), color = palette(item.color), tag = item.tag })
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

	local potionOffers: { any } = {}
	for index, potionId in { "xp_potion_10", "xp_potion_15" } do
		local def = Potions[potionId]
		if def ~= nil then
			local minutes = math.floor(def.durationSeconds / 60)
			table.insert(potionOffers, {
				id = potionId,
				title = `XP x{def.multiplier} · {minutes} MIN`,
				desc = `Multiplica tu XP x{def.multiplier} durante {minutes} minutos`,
				priceText = `{def.gemPrice} gemas`,
				action = "buyPotion",
				glyph = "potion",
				art = UiAssets.get("pocion_xp"),
				color = if index == 1 then M.COLOR.purple else M.COLOR.blue,
			})
		end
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
	demasiadas_peticiones = "Espera un momento y vuelve a probar",
	payload_invalido = "La petición no es válida",
	profile_not_loaded = "Tu progreso todavía se está cargando",
	stack_full = "No cabe más de ese objeto",
	item_insuficiente = "Ya no te queda ese objeto",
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

local InventoryWindow = require(ReplicatedStorage.Ui.InventoryWindow)
local RewardsWindow = require(ReplicatedStorage.Ui.RewardsWindow)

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

-- Panel de mejoras: solo muestra datos reales del sistema de rangos y pociones ya existente.
local function buildImprovementsWindow(): ScreenGui
	local W, HEIGHT = 820, 600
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
	Label.box(stage, "Sub", "Consulta tus bonificaciones y el potenciador de experiencia activo.", 44, 80, W - 88, 42, 20, 6, WHITE)

	local currentCard = H.rect(stage, "CurrentRank", 28, 140, 360, 190, 14, 3, Color3.fromRGB(28, 12, 58))
	H.ink(currentCard, 3)
	H.text(currentCard, "Heading", "RANGO ACTUAL", 180, 28, 23, 6, M.COLOR.amber[1])
	local currentRankLabel = H.text(currentCard, "Rank", "", 180, 76, 36, 6, WHITE)
	local currentStatsLabel = Label.box(currentCard, "Stats", "", 18, 116, 324, 58, 18, 6, WHITE)

	local nextCard = H.rect(stage, "NextRank", 432, 140, 360, 190, 14, 3, Color3.fromRGB(28, 12, 58))
	H.ink(nextCard, 3)
	H.text(nextCard, "Heading", "SIGUIENTE RANGO", 180, 28, 23, 6, M.COLOR.lime[1])
	local nextRankLabel = H.text(nextCard, "Rank", "", 180, 76, 34, 6, WHITE)
	local nextCostLabel = Label.box(nextCard, "Cost", "", 18, 116, 324, 58, 18, 6, WHITE)

	local boostCard = H.rect(stage, "Boost", 28, 350, 764, 104, 14, 3, Color3.fromRGB(28, 12, 58))
	H.ink(boostCard, 3)
	H.text(boostCard, "Heading", "POTENCIADOR DE XP", 382, 24, 22, 6, M.COLOR.gold[1])
	local boostValue = H.text(boostCard, "Value", "SIN POTENCIADOR ACTIVO", 382, 58, 28, 6, WHITE)
	local boostDetails = Label.box(boostCard, "Details", "Puedes conseguir pociones de experiencia en la tienda.", 16, 76, 732, 24, 15, 6, WHITE)

	local ranksButton = H.button(stage, "ViewRanks", 100, 486, 270, 62, 15, M.COLOR.purple, 6, { action = "openRanks", lip = 5 })
	H.text(ranksButton, "Label", "VER RANGOS", 135, 31, 26, 8)
	local shopButton = H.button(stage, "OpenShop", 450, 486, 270, 62, 15, M.COLOR.lime, 6, { action = "openShop", lip = 5 })
	H.text(shopButton, "Label", "ABRIR TIENDA", 135, 31, 26, 8)

	local function refreshRankCards()
		local rank = currentRank()
		local next = Rewards.nextRank(rank.id)
		currentRankLabel.Text = string.upper(rank.name)
		currentStatsLabel.Text = string.format("SUERTE +%d%%  ·  ORO x%s  ·  GEMAS x%s", math.floor(rank.luck * 100), tostring(rank.goldMult), tostring(rank.gemMult))
		if next ~= nil then
			nextRankLabel.Text = string.upper(next.name)
			nextCostLabel.Text = string.format("REQUISITOS\nNivel %d  ·  %s oro  ·  %s gemas", next.minLevel, compact(next.cost.gold), compact(next.cost.gems))
		else
			nextRankLabel.Text = "RANGO MÁXIMO"
			nextCostLabel.Text = "Ya has desbloqueado todos los rangos disponibles."
		end
	end

	local function refreshBoost()
		local mult = attributeNumber("XpBoostMult")
		local left = attributeNumber("XpBoostEnd") - workspace:GetServerTimeNow()
		local queued = attributeNumber("XpBoostQueue")
		if mult > 1 and left > 0 then
			boostValue.Text = string.format("XP x%s  ·  %d:%02d", tostring(mult), math.floor(left / 60), math.floor(left % 60))
			boostDetails.Text = if queued > 0 then string.format("%d poción(es) más en cola.", queued) else "El potenciador está activo."
		else
			boostValue.Text = "SIN POTENCIADOR ACTIVO"
			boostDetails.Text = "Puedes conseguir pociones de experiencia en la tienda."
		end
	end

	M.live(gui, {
		openRanks = function()
			M.show(gui, false)
			M.show(rankGui, true)
		end,
		openShop = function()
			M.show(gui, false)
			M.show(shopGui, true)
		end,
	})
	refreshRankCards()
	refreshBoost()
	player:GetAttributeChangedSignal("Level"):Connect(refreshRankCards)
	player:GetAttributeChangedSignal("Rank"):Connect(refreshRankCards)
	player:GetAttributeChangedSignal("XpBoostMult"):Connect(refreshBoost)
	player:GetAttributeChangedSignal("XpBoostEnd"):Connect(refreshBoost)
	player:GetAttributeChangedSignal("XpBoostQueue"):Connect(refreshBoost)
	task.spawn(function()
		while gui.Parent ~= nil do
			if gui.Enabled then refreshBoost() end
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
-- El servidor publica XpBoostMult, XpBoostEnd y XpBoostQueue como atributos del jugador.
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

task.spawn(function()
	local peak = 0 -- el mayor tiempo restante visto: la barra se vacía respecto a él
	local shown = false
	while true do
		local mult = attributeNumber("XpBoostMult")
		local left = attributeNumber("XpBoostEnd") - workspace:GetServerTimeNow()
		local active = mult > 1 and left > 0
		if active then
			peak = math.max(peak, left)
			boostTitle.Text = `XP x{mult}`
			boostTime.Text = string.format("%d:%02d", math.floor(left / 60), math.floor(left % 60))
			boostFill.Size = UDim2.fromOffset(math.floor(math.clamp(left / peak, 0, 1) * 228), 18)
			local queued = attributeNumber("XpBoostQueue")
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
local function grouped(n: number): string
	local text = tostring(math.floor(n))
	local reversed = text:reverse():gsub("(%d%d%d)", "%1."):reverse()
	return (reversed:gsub("^%.", ""))
end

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
		{ label = "RANGO", target = "FolkRango", icon = M.ART.rebirth, color = M.COLOR.hudPurple },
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
