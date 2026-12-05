"""Crea un lugar de Studio (.rbxlx) con Baseplate y la UI como LocalScript.

Uso: python3 tools/make_rbxlx.py dist/FolkStud_UI_completa.luau dist/FolkStud_UI_Baseplate.rbxlx
"""
import sys
import xml.dom.minidom

src_path, out_path = sys.argv[1], sys.argv[2]
src = open(src_path, encoding="utf-8").read()
assert "]]>" not in src, "el código contiene ]]> y rompería el CDATA"

TEMPLATE = """<?xml version="1.0" encoding="utf-8"?>
<roblox version="4">
  <Item class="Workspace" referent="RBX0001">
    <Properties><string name="Name">Workspace</string></Properties>
    <Item class="Part" referent="RBX0002">
      <Properties>
        <string name="Name">Baseplate</string>
        <bool name="Anchored">true</bool>
        <bool name="CanCollide">true</bool>
        <Vector3 name="Size"><X>512</X><Y>20</Y><Z>512</Z></Vector3>
        <CoordinateFrame name="CFrame"><X>0</X><Y>-10</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame>
        <Color3uint8 name="Color3uint8">4283782485</Color3uint8>
      </Properties>
    </Item>
    <Item class="SpawnLocation" referent="RBX0003">
      <Properties>
        <string name="Name">SpawnLocation</string>
        <bool name="Anchored">true</bool>
        <bool name="CanCollide">false</bool>
        <Vector3 name="Size"><X>12</X><Y>1</Y><Z>12</Z></Vector3>
        <CoordinateFrame name="CFrame"><X>0</X><Y>0.5</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame>
        <bool name="Neutral">true</bool>
        <Color3uint8 name="Color3uint8">4288585374</Color3uint8>
      </Properties>
    </Item>
  </Item>
  <Item class="StarterPlayer" referent="RBX0010">
    <Properties><string name="Name">StarterPlayer</string></Properties>
    <Item class="StarterPlayerScripts" referent="RBX0011">
      <Properties><string name="Name">StarterPlayerScripts</string></Properties>
      <Item class="LocalScript" referent="RBX0012">
        <Properties>
          <string name="Name">FolkHUD</string>
          <bool name="Disabled">false</bool>
          <ProtectedString name="Source"><![CDATA[@@SRC@@]]></ProtectedString>
        </Properties>
      </Item>
    </Item>
  </Item>
  <Item class="ReplicatedStorage" referent="RBX0020">
    <Properties><string name="Name">ReplicatedStorage</string></Properties>
  </Item>
</roblox>
"""
xml_text = TEMPLATE.replace("@@SRC@@", src)
xml.dom.minidom.parseString(xml_text.encode("utf-8"))  # valida el XML
open(out_path, "w", encoding="utf-8").write(xml_text)
print("escrito", out_path)
