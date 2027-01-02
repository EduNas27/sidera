--!nonstrict
-- Hora forte e data por extenso. Clique: calendário.
local feito = ""

local function desenhar()
  local hora = noctalia.formatTime(noctalia.timeFormat())
  local data = noctalia.formatTime("{:%A, %e de %B}")
  data = string.gsub(data, "%s+", " ")
  local lado = noctalia.getConfig("lado") or "top"
  if hora .. data .. lado == feito then return end
  feito = hora .. data .. lado
  barWidget.setTooltip(if lado == "left" or lado == "right" then data else "")
  if lado == "left" or lado == "right" then             -- em pé: hora, minutos e o dia, um embaixo do outro
    local h, m, resto = string.match(hora, "^(%d+):(%d+)%s*(.*)$")
    local itens = {
      ui.label({ key = "h", text = h or hora, fontSize = 17, fontWeight = "bold", color = "on_surface" }),
      ui.label({ key = "m", text = m or "", fontSize = 17, fontWeight = "bold", color = "on_surface" }),
    }
    if resto and resto ~= "" then table.insert(itens, ui.label({ key = "r", text = resto, fontSize = 11, color = "on_surface" })) end
    table.insert(itens, ui.label({ key = "s", text = noctalia.formatTime("{:%a}"), fontSize = 12, fontWeight = "medium", color = "on_surface" }))
    table.insert(itens, ui.label({ key = "d", text = noctalia.formatTime("{:%d}"), fontSize = 12, fontWeight = "medium", color = "on_surface" }))
    barWidget.render(ui.column({ key = "hora", width = 40, gap = 0, align = "center" }, itens))
    return
  end
  barWidget.render(ui.row({ key = "hora", height = 40, gap = 12, align = "center" }, {
    ui.label({ key = "h", text = hora, fontSize = 17, fontWeight = "bold", color = "on_surface" }),
    ui.label({ key = "d", text = data, fontSize = 14, fontWeight = "medium", color = "on_surface" }),
  }))
end

function update() desenhar() end
function onConfigChanged() desenhar() end
function onClick() noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center", "calendar" }) end
function onRightClick() noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center" }) end

noctalia.setUpdateInterval(1000)
desenhar()
