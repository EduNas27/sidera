--!nonstrict
-- Bloco claro com a estrela. Clique: launcher. Botão direito: app Sidera.
local forma = require("./forma.luau")
local ALTURA = 40
local feito = ""

local saindo = false

local function lado(): string return noctalia.getConfig("lado") or "top" end

-- A linha de 3 px acompanha o lado da barra. Repetir não custa nada, e vale também depois de o Noctalia recarregar.
local function linha()
  if saindo then return end
  local l = lado()
  local em_pe = l == "left" or l == "right"
  noctalia.layer.configure("linha", {
    anchors = if em_pe then { l, "top", "bottom" } else { l, "left", "right" },
    width = if em_pe then 3 else 0, height = if em_pe then 0 else 3, margins = { [l] = ALTURA },
  })
  noctalia.layer.show("linha")                         
end

local function programa(nome: string): string
  local rpm = "/usr/libexec/sidera/" .. nome
  return if noctalia.fileExists(rpm) then rpm else noctalia.expandPath("~/.local/bin/" .. nome)
end

local function desenhar()
  local inclinada = noctalia.getConfig("inclinada") ~= false
  local estrela, ponta = forma("estrela", "on_secondary"), forma("inicio-" .. lado(), "secondary")
  local chave = `{inclinada}{estrela}{ponta}`
  if chave == feito then return end
  feito = chave
  if lado() == "left" or lado() == "right" then
    local pe = { ui.column({ key = "bloco", width = ALTURA, paddingV = 14, align = "center", fill = "secondary" }, {
      ui.image({ key = "estrela", path = estrela, width = 18, height = 18 }),
    }) }
    if inclinada then table.insert(pe, ui.image({ key = "ponta", path = ponta, width = ALTURA + 2, height = 18, fit = "stretch", translateY = -1 })) end
    barWidget.render(ui.column({ key = "marca", width = ALTURA, gap = 0, align = "center" }, pe))
    return
  end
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

function update() desenhar(); linha() end                       -- a paleta pode ter mudado
function onClick() noctalia.runAsync({ programa("sidera-launcher") }) end
function onRightClick() noctalia.runAsync({ programa("sidera-app") }) end
-- O Sidera avisa antes de trocar de estilo: sem isto, a linha às vezes sobrava na tela.
function onIpc(evento)
  if evento == "sair" then saindo = true; noctalia.layer.hide("linha") end
  if evento == "voltar" then saindo = false; linha() end
end
function onConfigChanged() desenhar(); linha() end

barWidget.setTooltip("Abrir aplicativos. Botão direito: app Sidera")
noctalia.setUpdateInterval(1000)
desenhar()
linha()
