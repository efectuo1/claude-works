"""Genera UN solo LocalScript Luau con el HUD y todas sus ventanas (sin mapa).

Uso: python3 build_bundle.py RUTA_src SALIDA.luau
"""
import os
import re
import sys

SRC, OUT = sys.argv[1], sys.argv[2]
RS = os.path.join(SRC, "ReplicatedStorage")
ENTRY = os.path.join(SRC, "StarterPlayer", "StarterPlayerScripts", "FolkHud.client.luau")

modules = {}   # nombre -> ruta
order = []

def path_for(name):
    return os.path.join(RS, *name.split(".")) + ".luau"

def resolve_script_expr(mod_name, expr):
    """script.Parent.Parent.X -> nombre lógico del módulo (relativo a mod_name)."""
    parts = mod_name.split(".")  # script = el propio módulo; script.Parent = su carpeta
    tokens = expr.split(".")
    assert tokens[0] == "script"
    for t in tokens[1:]:
        if t == "Parent":
            parts = parts[:-1]
        else:
            parts = parts + [t]
    return ".".join(parts)

REQ_RS = re.compile(r'require\(\s*ReplicatedStorage(?::WaitForChild\("([A-Za-z0-9_]+)"\)|((?:\.[A-Za-z0-9_]+)+))\s*\)')
REQ_SCRIPT = re.compile(r'require\(\s*(script(?:\.[A-Za-z0-9_]+)+)\s*\)')

def deps_of(mod_name, text):
    found = []
    for m in REQ_RS.finditer(text):
        name = m.group(1) if m.group(1) else m.group(2)[1:].replace(".", ".")
        found.append(name)
    for m in REQ_SCRIPT.finditer(text):
        found.append(resolve_script_expr(mod_name, m.group(1)))
    return found

def rewrite(mod_name, text):
    text = REQ_RS.sub(lambda m: f'__req("{m.group(1) or m.group(2)[1:]}")', text)
    text = REQ_SCRIPT.sub(lambda m: f'__req("{resolve_script_expr(mod_name, m.group(1))}")', text)
    text = re.sub(r"^export type ", "type ", text, flags=re.M)
    return text

def visit(name, text_override=None):
    if name in modules:
        return
    p = path_for(name) if text_override is None else None
    text = open(p, encoding="utf-8").read() if text_override is None else text_override
    modules[name] = text
    order.append(name)
    for dep in deps_of(name, text):
        if dep == "FolkStudUI" or dep.startswith("Shared") or dep.startswith("Ui"):
            visit(dep)

entry_text = open(ENTRY, encoding="utf-8").read()
for dep in deps_of("__entry", entry_text):
    visit(dep)

# El HUD se incluye como cuerpo principal (texto reescrito).
out = []
out.append("--!strict\n-- UI completa de Folk Stud (pasada 3) en un solo LocalScript. Sin mapa.\n")
out.append("-- Generado con build_bundle.py. Los datos del servidor no existen aquí: el HUD arranca con valores a cero.\n")
out.append("local ReplicatedStorage = game:GetService(\"ReplicatedStorage\")\n")
out.append("""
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
""")
out.append("local __defs: { [string]: () -> any } = {}\nlocal __cache: { [string]: any } = {}\n")
out.append("local function __req(name: string): any\n\tlocal cached = __cache[name]\n\tif cached ~= nil then\n\t\treturn cached\n\tend\n\tlocal value = __defs[name]()\n\t__cache[name] = value\n\treturn value\nend\n")
for name in order:
    body = rewrite(name, modules[name])
    out.append(f"__defs[\"{name}\"] = function()\n{body}\nend\n")
# Cuerpo del HUD: sustituye su require de FolkStudUI y de módulos por __req.
entry_body = rewrite("__entry", entry_text)
entry_body = entry_body.replace("require(ReplicatedStorage:WaitForChild(\"FolkStudUI\"))", "__req(\"FolkStudUI\")")
out.append("-- ===== HUD =====\n" + entry_body)
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("".join(out))
print("modulos:", len(order), "->", OUT, os.path.getsize(OUT), "bytes")
