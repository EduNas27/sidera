--!nonstrict
-- Áreas de trabalho: vazia = anel, com janelas = ponto, ativa = traço. Clique para ir; a roda do mouse passa de uma para outra.
local areas: any = {}
local feito = ""

local function daqui(): any
  local tela, r = barWidget.outputName(), {}
  for _, a in areas do
    if not tela or a.output == tela then table.insert(r, a) end
  end
  table.sort(r, function(a, b) return a.index < b.index end)
  return r
end

local function ir(a: any) noctalia.runAsync({ "umbriel", "msg", "workspace-switch", a.name }) end

local function desenhar()
  local destaque = noctalia.getConfig("destaque") or "primary"
  local itens, chave = {}, destaque
  for _, a in daqui() do
    local estado = if a.active then "ativa" elseif a.urgent then "chama" elseif a.occupied then "cheia" else "vazia"
    chave ..= a.id .. estado
    local cor = if estado == "chama" then "error" else "on_surface"
    table.insert(itens, ui.column({ key = a.id, width = if a.active then 38 else 19, height = 40, align = "center", justify = "center",
      tooltip = `Área {a.name}`, onClick = function() ir(a) end }, {
      if a.active then ui.box({ key = "t", width = 28, height = 8, radius = 4, fill = destaque })
      elseif estado == "vazia" then ui.box({ key = "t", width = 8, height = 8, radius = 4, fill = "surface", border = cor, borderWidth = 1.6 })
      else ui.box({ key = "t", width = 8, height = 8, radius = 4, fill = cor }),
    }))
  end
  if chave == feito then return end
  feito = chave
  barWidget.render(ui.row({ key = "areas", height = 40, paddingH = 10, gap = 0, align = "center" }, itens))
end

function onScroll(_eixo, passos)
  local l = daqui()
  for i, a in l do
    if a.active then
      local para = l[i + (if passos > 0 then 1 else -1)]
      if para then ir(para) end
      return
    end
  end
end

function onConfigChanged() desenhar() end

noctalia.compositor.subscribe({ events = { "workspaces" } }, function(evento, dados)
  if evento == "workspaces" then areas = dados; desenhar() end
end)
