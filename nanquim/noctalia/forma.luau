--!nonstrict
-- Formas que o Noctalia não desenha: um SVG por cor, feito na hora com a cor da paleta em uso.
local DESENHOS = {
  -- a ponta que fecha o primeiro bloco (inicio) e a que abre o último (fim), por lado da tela: a parte larga fica na borda
  ["inicio-top"] = { "0 -1 18 42", 18, 42, "M0-2H18.8L1.2 42H0Z" },
  ["fim-top"] = { "0 -1 18 42", 18, 42, "M16.8-2H18V42H-.8Z" },
  ["inicio-bottom"] = { "0 -1 18 42", 18, 42, "M0-2H1.2L18.8 42H0Z" },
  ["fim-bottom"] = { "0 -1 18 42", 18, 42, "M-.8-2H18V42H16.8Z" },
  ["inicio-left"] = { "-1 0 42 18", 42, 18, "M-2 0V18.8L42 1.2V0Z" },
  ["fim-left"] = { "-1 0 42 18", 42, 18, "M-2 16.8V18H42V-.8Z" },
  ["inicio-right"] = { "-1 0 42 18", 42, 18, "M-2 0V1.2L42 18.8V0Z" },
  ["fim-right"] = { "-1 0 42 18", 42, 18, "M-2-.8V18H42V16.8Z" },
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
