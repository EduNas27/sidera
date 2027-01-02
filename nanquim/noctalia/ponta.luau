--!nonstrict
-- A ponta inclinada que começa o bloco claro da direita.
local forma = require("./forma.luau")
local feito = ""

local function desenhar()
  local inclinada = noctalia.getConfig("inclinada") ~= false
  local lado = noctalia.getConfig("lado") or "top"
  local em_pe = lado == "left" or lado == "right"
  local arq = forma("fim-" .. lado, "secondary")
  if `{inclinada}{arq}` == feito then return end
  feito = `{inclinada}{arq}`
  barWidget.setVisible(inclinada)
  if not inclinada then return end
  if em_pe then barWidget.render(ui.image({ key = "ponta", path = arq, width = 42, height = 18, fit = "stretch", translateY = 1 }))
  else barWidget.render(ui.image({ key = "ponta", path = arq, width = 18, height = 42, fit = "stretch", translateX = 1 })) end
end

function update() desenhar() end
function onConfigChanged() desenhar() end
noctalia.setUpdateInterval(1000)
desenhar()
