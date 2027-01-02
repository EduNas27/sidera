--!nonstrict
-- Hora forte e data por extenso. Clique: calendário.
local feito = ""

local function desenhar()
  local hora = noctalia.formatTime(noctalia.timeFormat())
  local data = noctalia.formatTime("{:%A, %e de %B}")
  data = string.gsub(data, "%s+", " ")
  if hora .. data == feito then return end
  feito = hora .. data
  barWidget.render(ui.row({ key = "hora", height = 40, gap = 12, align = "center" }, {
    ui.label({ key = "h", text = hora, fontSize = 17, fontWeight = "bold", color = "on_surface" }),
    ui.label({ key = "d", text = data, fontSize = 14, fontWeight = "medium", color = "on_surface" }),
  }))
end

function update() desenhar() end
function onClick() noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center", "calendar" }) end
function onRightClick() noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center" }) end

noctalia.setUpdateInterval(1000)
desenhar()
