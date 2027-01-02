--!nonstrict
-- O que está tocando. Clique: janela de música. Botão do meio: pausa. Some quando nada toca.
local feito = "?"

local function programa(nome: string): string
  local rpm = "/usr/libexec/sidera/" .. nome
  return if noctalia.fileExists(rpm) then rpm else noctalia.expandPath("~/.local/bin/" .. nome)
end

local function corte(s: string, n: number): string
  local i = utf8.offset(s, n + 1)
  return if i and i <= #s then string.sub(s, 1, i - 1) .. "…" else s
end

local function desenhar()
  local m: any = noctalia.mediaPlayer()
  local titulo = if m and m.status ~= "Stopped" then (if m.title ~= "" then m.title else m.identity) else ""
  local tocando = m ~= nil and m.status == "Playing"
  local chave = titulo .. tostring(tocando)
  if chave == feito then return end
  feito = chave
  barWidget.setVisible(titulo ~= "")
  if titulo == "" then return end
  barWidget.setTooltip(titulo .. (if #m.artists > 0 then " — " .. table.concat(m.artists, ", ") else ""))
  barWidget.render(ui.row({ key = "musica", height = 40, gap = 10, paddingH = 14, align = "center" }, {
    ui.glyph({ key = "g", name = if tocando then "player-pause" else "player-play", size = 16, color = "on_surface" }),
    ui.label({ key = "t", text = corte(titulo, 32), fontSize = 14, fontWeight = "medium", color = "on_surface", maxLines = 1 }),
  }))
end

function update() desenhar() end

function onClick()
  if noctalia.getConfig("janela") ~= false then noctalia.runAsync({ programa("sidera-nanquim"), "musica" })
  else noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center", "media" }) end
end

function onMiddleClick() noctalia.runAsync({ "noctalia", "msg", "media", "toggle" }) end
function onRightClick() noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "control-center", "media" }) end

noctalia.setUpdateInterval(1000)
desenhar()
