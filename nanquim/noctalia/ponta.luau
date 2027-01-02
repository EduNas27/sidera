--!nonstrict
-- A ponta inclinada que começa o bloco claro da direita.
local forma = require("./forma.luau")
local feito = ""

local function desenhar()
  local inclinada = noctalia.getConfig("inclinada") ~= false
  local arq = forma("direita", "secondary")
  if `{inclinada}{arq}` == feito then return end
  feito = `{inclinada}{arq}`
  barWidget.setVisible(inclinada)
  if inclinada then barWidget.render(ui.image({ key = "ponta", path = arq, width = 18, height = 42, fit = "stretch", translateX = 1 })) end
end

function update() desenhar() end
function onConfigChanged() desenhar() end
noctalia.setUpdateInterval(1000)
desenhar()
