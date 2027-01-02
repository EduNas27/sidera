--!nonstrict
-- Formas que o Noctalia não desenha: um SVG por cor, feito na hora com a cor da paleta em uso.
local DESENHOS = {
  esquerda = { "0 -1 18 42", 18, 42, "M0-2H18.8L1.2 42H0Z" },
  direita = { "0 -1 18 42", 18, 42, "M16.8-2H18V42H-.8Z" },
  estrela = { "-32 -32 64 64", 32, 32, "M0-32Q4-4 32 0 4 4 0 32-4 4-32 0-4-4 0-32" },
}
local prontos = {}

return function(nome: string, papel: string): string
  local cor = string.gsub(noctalia.getColor(papel) or "#FFFFFF", "#", "")
  cor = string.sub(cor, 1, 6)
  local arq = `{noctalia.pluginDataDir()}/{nome}-{cor}.svg`
  if not prontos[arq] then
    if not noctalia.fileExists(arq) then
      local d = DESENHOS[nome]
      noctalia.writeFile(arq, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="{d[1]}" width="{d[2] * 4}" height="{d[3] * 4}"><path d="{d[4]}" fill="#{cor}"/></svg>`)
    end
    prontos[arq] = true
  end
  return arq
end
