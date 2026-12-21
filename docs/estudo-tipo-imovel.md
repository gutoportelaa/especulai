# Tipo do imóvel no modelo

Estudo de 21/12/2026 sobre os modelos publicados (`final_venda`, `final_aluguel`). Tudo fora da
amostra por CV agrupada (`ID_Grupo`, 5 dobras) em treino+validação; o teste não foi lido.
Reprodução: `uv run python -m ml.experiments.tipo_imovel` (~1 min).

## Resumo

1. **O P23 não vale para o modelo atual.** O tipo entra como one-hot de 7 categorias e muda o
   preço. Na venda, tirar o tipo piora o erro mediano em 1,3 pp (IC 95% de 0,7 a 1,8), sobretudo
   em casa (+2,0 pp) e casa de condomínio (+2,4 pp). No aluguel o tipo não melhora o erro geral
   (−0,7 pp sem ele, IC de −1,5 a +0,5), mas corrige o viés de flat e kitnet, que sem ele passa
   de ±20%.
2. **Codificações alternativas não ganham da atual.** Agrupar os tipos raros ou trocar o one-hot
   por atributos (casa, condomínio, compacto, cobertura) fica empatado ou pior, nos dois negócios.
   Manter o one-hot.
3. **A deduplicação não junta o mesmo imóvel anunciado com tipos diferentes.** O bloco do
   `unificar` exige o mesmo tipo. Pelo mesmo critério de duplicata, sem essa exigência, há 177
   pares na venda e 35 no aluguel; 78 e 26 deles caíram em splits diferentes. É vazamento entre
   treino, validação e teste.
4. **O intervalo de 80% cobre mal as casas** (74% na venda, 72% no aluguel) e cobre demais as
   casas de condomínio (88%). Calibrar a largura por família (casa × apartamento) melhora pouco
   (77% e 76%).
5. **Os tipos raros não têm amostra para efeito confiável.** Kitnet na venda tem 6 anúncios e o
   modelo aprendeu −42% contra apartamento; sobrado e cobertura no aluguel têm 6 e 8.

## Dados

| Tipo | Venda: anúncios (imóveis) | Aluguel: anúncios (imóveis) |
|---|---|---|
| Apartamento | 2755 (1813) | 1183 (884) |
| Casa | 1574 (1416) | 292 (254) |
| Casa de Condomínio | 585 (446) | 89 (66) |
| Sobrado | 88 (84) | 6 (6) |
| Cobertura | 36 (32) | 8 (8) |
| Flat | 14 (12) | 18 (16) |
| Kitnet | 6 (6) | 26 (24) |

O rótulo vem dos portais. As duas fontes usam a mesma lista, exceto sobrado, que só o VivaReal
usa (o `unificar` já traduz "Casa Em Condominio").

## Efeito do tipo no modelo publicado

Mesmo anúncio, trocando só o tipo, mediana da razão contra apartamento:

| Tipo | Venda | Venda, área > 150 m² | Aluguel |
|---|---|---|---|
| Casa | −4,4% | −31,9% | −2,0% |
| Casa de Condomínio | +9,7% | +2,4% | −0,5% |
| Cobertura | +21,0% | +15,5% | 0,0% |
| Flat | +6,1% | +4,7% | +19,4% |
| Kitnet | −41,8% | −42,1% | −11,8% |
| Sobrado | 0,0% | −1,7% | −3,3% |

Os sinais fazem sentido para casa, condomínio e cobertura. O de kitnet na venda vem de 6
anúncios. Sobrado sai igual a apartamento porque, com 88 anúncios e o mesmo perfil de casa
grande, o modelo quase não usa a coluna.

## Erro por tipo

MdAPE (erro relativo mediano) e viés mediano, modelo atual, fora da amostra:

| Tipo | Venda: MdAPE | viés | Aluguel: MdAPE | viés |
|---|---|---|---|---|
| Todos | 19,8% | −0,1% | 24,5% | +0,8% |
| Apartamento | 19,4% | −0,2% | 23,1% | +1,3% |
| Casa | 23,1% | +1,7% | 31,9% | −2,2% |
| Casa de Condomínio | 16,4% | −2,5% | 25,1% | −1,9% |

Casa é o tipo mais difícil nos dois negócios: muito mais heterogênea (terreno, padrão,
reforma) do que o anúncio descreve. Os tipos raros ficam de fora porque, com tão poucos
imóveis, o IC 95% do erro deles passa de ±10 pp.

## Codificações testadas

Diferença de MdAPE contra a atual, em pp, com IC 95% por bootstrap pareado de imóveis (negativo é
melhor):

| Codificação | Venda | Aluguel |
|---|---|---|
| Sem tipo | +1,3 [+0,7, +1,8] | −0,7 [−1,5, +0,5] |
| Raros agrupados (sobrado → casa; kitnet + flat → compacto) | +0,4 [−0,1, +0,9] | −0,5 [−1,2, +0,6] |
| Atributos (casa, condomínio, compacto, cobertura) | +0,6 [+0,1, +1,1] | −0,2 [−1,1, +0,8] |

Agrupar sobrado com casa piora o sobrado na venda (viés de −21%): ele é vendido acima da casa
térrea com o mesmo perfil, e a coluna própria guarda isso.

## Intervalo de 80% por tipo

Calibrado numa metade dos imóveis e medido na outra:

| Tipo | Venda: por faixa | por faixa × família | Aluguel: por faixa | por faixa × família |
|---|---|---|---|---|
| Apartamento | 82% | 79% | 81% | 80% |
| Casa | 74% | 77% | 70% | 76% |
| Casa de Condomínio | 88% | 89% | 87% | 92% |

A família junta casa com casa de condomínio, que erram de formas opostas, por isso ganha pouco.
Calibrar por tipo (apartamento, casa, casa de condomínio, com os raros indo para a família) é o
próximo teste, se a cobertura por tipo virar requisito.

## Duplicatas entre tipos

Pares que o critério do `unificar` (mesmo bairro, quartos e banheiros iguais, rua parecida e área
e preço próximos) aceitaria se o tipo pudesse diferir:

- Venda: 177 pares, a maioria casa / casa de condomínio (64), condomínio / sobrado (36) e
  apartamento / condomínio (28). 78 em splits diferentes.
- Aluguel: 35 pares, quase todos apartamento / kitnet (18) e apartamento / flat (10). 26 em
  splits diferentes.

Parte disso é o mesmo imóvel com rótulos diferentes em cada portal; parte pode ser unidades
irmãs do mesmo prédio, que o critério também já junta dentro de um tipo.

Juntando esses pares aos grupos existentes, a venda passa de 4482 para 4395 imóveis e o aluguel
de 1481 para 1469. Nenhum anúncio sai do corpus: duplicatas são agrupadas, não apagadas. Os
grupos que cruzam partes do split são 33 na venda e 5 no aluguel; mover cada um para a parte
onde já tem mais anúncios mudaria 38 e 6 anúncios de parte, e o teste trocaria 18 e 4.

## Recomendações

1. Manter o one-hot de 7 tipos.
2. Duplicatas entre tipos: **feito.** O `unificar` passou a comparar por negócio + bairro. O
   split versionado ficou congelado (redividir agora mexeria em 18 anúncios do teste já aberto,
   na venda, e 4 no aluguel); os 33 e 5 grupos que cruzam partes somem no próximo
   `unificar --refazer-split`, com coleta nova.
3. ~~Rebaixar a confiança para tipos com poucos anúncios no negócio pedido.~~ Feito de forma mais
   estrita em 21/12/2026: kitnet e flat na venda e sobrado e cobertura no aluguel saem do
   formulário, e o Worker recusa esses pares. Voltam quando uma coleta der amostra a eles.
4. Se a cobertura por tipo importar no site, testar intervalo calibrado por tipo.
