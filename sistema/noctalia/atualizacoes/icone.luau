--!nonstrict
-- Mostra o número que o Sidera deixa pronto em ~/.cache/sidera/atualizacoes-barra.json. Não procura nada sozinho.
local base = noctalia.getenv("XDG_CACHE_HOME")
if not base or base == "" then base = noctalia.expandPath("~/.cache") end
local arquivo = `{base}/sidera/atualizacoes-barra.json`
local feito = ""

barWidget.setVisible(false)
noctalia.setUpdateInterval(3000)

function update()
  noctalia.readFileAsync(arquivo, function(texto)
    texto = texto or ""
    if texto == feito then return end
    feito = texto
    local d: any = noctalia.json.decode(texto)
    local n = if type(d) == "table" then tonumber(d.n) or 0 else 0
    if n > 0 then
      barWidget.setGlyph("download")
      barWidget.setText(tostring(math.floor(n)))
      barWidget.setTooltip(d.dica or "")
    end
    barWidget.setVisible(n > 0)
  end)
end
