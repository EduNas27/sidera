--!nonstrict
-- Bloco claro com a estrela. Clique: launcher. Botão direito: app Sidera.
local forma = require("./forma.luau")
local ALTURA = 40
local feito = ""

local function programa(nome: string): string
  local rpm = "/usr/libexec/sidera/" .. nome
  return if noctalia.fileExists(rpm) then rpm else noctalia.expandPath("~/.local/bin/" .. nome)
end

local function desenhar()
  local inclinada = noctalia.getConfig("inclinada") ~= false
  local estrela, ponta = forma("estrela", "on_secondary"), forma("esquerda", "secondary")
  local chave = `{inclinada}{estrela}{ponta}`
  if chave == feito then return end
  feito = chave
  local itens = {
    ui.row({ key = "bloco", height = ALTURA, paddingH = 16, gap = 10, align = "center", fill = "secondary" }, {
      ui.image({ key = "estrela", path = estrela, width = 16, height = 16 }),
      ui.label({ key = "nome", text = "Sidera", fontSize = 14, fontWeight = "semibold", color = "on_secondary" }),
    }),
  }
  if inclinada then
    table.insert(itens, ui.image({ key = "ponta", path = ponta, width = 18, height = ALTURA + 2, fit = "stretch", translateX = -1 }))
  end
  barWidget.render(ui.row({ key = "marca", height = ALTURA, gap = 0, align = "center" }, itens))
end

function update() desenhar() end                       -- a paleta pode ter mudado
function onClick() noctalia.runAsync({ programa("sidera-launcher") }) end
function onRightClick() noctalia.runAsync({ programa("sidera-app") }) end
function onConfigChanged() desenhar() end

barWidget.setTooltip("Abrir aplicativos. Botão direito: app Sidera")
noctalia.setUpdateInterval(1000)
desenhar()
