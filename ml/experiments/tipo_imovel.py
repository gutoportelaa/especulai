"""Tipo do imóvel no modelo: rótulo, efeito, erro por tipo e codificações alternativas.

Tudo fora da amostra por CV agrupada (`ID_Grupo`) em treino+validação, com a mesma matriz e o
mesmo GBR do `treino_final`. O `teste` não é lido.

Partes:
  1. duplicatas entre tipos: pares que o `unificar` agruparia se o bloco não exigisse o mesmo tipo;
  2. efeito do tipo no modelo publicado: trocar só o tipo, por terço de área;
  3. codificações: atual (one-hot de 7), sem tipo, raros agrupados, atributos (casa, condomínio,
     compacto, cobertura), com MdAPE, viés e cobertura do intervalo de 80% por tipo, e IC 95% da
     diferença contra a atual por bootstrap pareado de grupos;
  4. intervalo por família: largura por faixa de preço (atual) contra faixa × família (casa ou
     apartamento), calibrada numa metade dos imóveis e medida na outra.

Uso: uv run python -m ml.experiments.tipo_imovel
"""

from __future__ import annotations

from collections.abc import Callable

import joblib
import numpy as np
import pandas as pd

from config.paths import ARTIFACT_DIR
from ml.experiments.baseline_atributos import carregar
from ml.experiments.renda_ibge import X_com, com_ibge
from ml.pipeline.treino_final import calibrar, fora_da_amostra
from ml.pipeline.unificar import _nivel_par, _normaliza_rua, _numero_rua

SEED = 42
N_BOOT = 1000
PREFIXO = "Tipo_Imovel_"
TIPOS = ["Apartamento", "Casa", "Casa de Condomínio", "Sobrado", "Cobertura", "Flat", "Kitnet"]

RAROS = {"Sobrado": "Casa", "Kitnet": "Compacto", "Flat": "Compacto"}
ATRIBUTOS = {
    #                     casa  condomínio  compacto  cobertura
    "Apartamento": (0, 1, 0, 0),
    "Casa": (1, 0, 0, 0),
    "Casa de Condomínio": (1, 1, 0, 0),
    "Sobrado": (1, 0, 0, 0),
    "Cobertura": (0, 1, 0, 1),
    "Flat": (0, 1, 1, 0),
    "Kitnet": (0, 1, 1, 0),
}


def duplicatas_entre_tipos(df: pd.DataFrame) -> pd.DataFrame:
    """Pares do mesmo bairro, tipos diferentes, que passariam no critério de duplicata."""
    d = df.reset_index(drop=True).copy()
    d["_rua"] = d["Endereco_Completo"].map(_normaliza_rua)
    d["_num"] = d["Endereco_Completo"].map(_numero_rua)
    pares = []
    for _, idx in d.groupby("Bairro", sort=False).indices.items():
        for p, i in enumerate(idx):
            for j in idx[p + 1 :]:
                a, b = d.loc[i], d.loc[j]
                if a["Tipo_Imovel"] == b["Tipo_Imovel"]:
                    continue
                nivel = _nivel_par(a, b)
                if nivel:
                    pares.append(
                        {
                            "nivel": nivel,
                            "tipos": " / ".join(sorted((a["Tipo_Imovel"], b["Tipo_Imovel"]))),
                            "mesmo_split": a["split"] == b["split"],
                        }
                    )
    return pd.DataFrame(pares, columns=["nivel", "tipos", "mesmo_split"])


def sem_tipo(X: pd.DataFrame, _: pd.Series) -> pd.DataFrame:
    return X.drop(columns=[c for c in X.columns if c.startswith(PREFIXO)])


def raros_agrupados(X: pd.DataFrame, tipo: pd.Series) -> pd.DataFrame:
    novo = tipo.replace(RAROS)
    return pd.concat(
        [
            sem_tipo(X, tipo),
            pd.get_dummies(novo, prefix=PREFIXO[:-1], dtype=int).set_index(X.index),
        ],
        axis=1,
    )


def por_atributos(X: pd.DataFrame, tipo: pd.Series) -> pd.DataFrame:
    attr = pd.DataFrame(
        [ATRIBUTOS[t] for t in tipo],
        columns=["Tipo_casa", "Tipo_condominio", "Tipo_compacto", "Tipo_cobertura"],
        index=X.index,
    )
    return pd.concat([sem_tipo(X, tipo), attr], axis=1)


CODIFICACOES: dict[str, Callable[[pd.DataFrame, pd.Series], pd.DataFrame]] = {
    "atual (one-hot 7)": lambda X, _: X,
    "sem tipo": sem_tipo,
    "raros agrupados": raros_agrupados,
    "atributos": por_atributos,
}


def mdape(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.median(np.abs(p / y - 1)) * 100)


def ic_diferenca(
    p_a: np.ndarray, p_b: np.ndarray, y: np.ndarray, grupos: pd.Series, mask: np.ndarray
) -> tuple[float, float, float]:
    """MdAPE(b) − MdAPE(a) em pp, com IC 95% por bootstrap pareado de imóveis (grupos)."""
    rng = np.random.default_rng(SEED)
    g = grupos.to_numpy()[mask]
    ea, eb = np.abs(p_a[mask] / y[mask] - 1), np.abs(p_b[mask] / y[mask] - 1)
    unicos, inv = np.unique(g, return_inverse=True)
    linhas = [np.flatnonzero(inv == k) for k in range(len(unicos))]
    difs = []
    for _ in range(N_BOOT):
        idx = np.concatenate([linhas[k] for k in rng.integers(0, len(unicos), len(unicos))])
        difs.append(np.median(eb[idx]) - np.median(ea[idx]))
    base = np.median(eb) - np.median(ea)
    lo, hi = np.quantile(difs, [0.025, 0.975])
    return 100 * base, 100 * lo, 100 * hi


def efeito_do_tipo(negocio: str, pool: pd.DataFrame) -> None:
    art = joblib.load(ARTIFACT_DIR / f"final_{negocio}.joblib")
    modelo, cols = art["model"], art["columns"]
    tipos = [c for c in cols if c.startswith(PREFIXO)]
    X = X_com(pool, cols, True)
    terco = pd.qcut(pool["Area_m2"], 3, labels=["área baixa", "área média", "área alta"])
    ref = X.copy()
    ref[tipos] = 0
    ref[PREFIXO + "Apartamento"] = 1
    p_ref = modelo.predict(ref)
    linhas = []
    for t in tipos:
        Z = X.copy()
        Z[tipos] = 0
        Z[t] = 1
        r = np.exp(modelo.predict(Z) - p_ref) - 1
        linha = {"tipo": t[len(PREFIXO) :], "todos": np.median(r)}
        for nome in terco.cat.categories:
            linha[nome] = np.median(r[(terco == nome).to_numpy()])
        linhas.append(linha)
    limites = pool["Area_m2"].quantile([1 / 3, 2 / 3]).round().astype(int).tolist()
    print(
        f"\n-- efeito de trocar só o tipo (vs Apartamento), modelo publicado; cortes de área {limites} m²"
    )
    print((pd.DataFrame(linhas).set_index("tipo") * 100).round(1).to_string())


def comparar(negocio: str, pool: pd.DataFrame) -> None:
    cols = joblib.load(ARTIFACT_DIR / f"final_{negocio}.joblib")["columns"]
    X = X_com(pool, cols, True)
    y = pool["Valor_Anuncio"].to_numpy()
    yl, grupos, tipo = np.log(y), pool["ID_Grupo"], pool["Tipo_Imovel"]

    oof: dict[str, np.ndarray] = {}
    cobre: dict[str, np.ndarray] = {}
    for nome, f in CODIFICACOES.items():
        o = fora_da_amostra(f(X, tipo), yl, grupos)
        iv = calibrar(yl, o)
        lo, hi = iv.limites(np.exp(o))
        oof[nome], cobre[nome] = np.exp(o), (y >= lo) & (y <= hi)

    ordem = ["(todos)"] + [t for t in TIPOS if (tipo == t).any()]
    print("\n-- MdAPE % | viés mediano % | cobertura do intervalo de 80 %, fora da amostra")
    linhas = []
    for t in ordem:
        mask = np.ones(len(y), bool) if t == "(todos)" else (tipo == t).to_numpy()
        linha = {"tipo": t, "n": int(mask.sum()), "imóveis": int(grupos[mask].nunique())}
        for nome in CODIFICACOES:
            p = oof[nome][mask]
            linha[f"{nome} | MdAPE"] = round(mdape(p, y[mask]), 1)
            linha[f"{nome} | viés"] = round(float(np.median(p / y[mask] - 1)) * 100, 1)
            linha[f"{nome} | cob"] = round(float(cobre[nome][mask].mean()) * 100)
        linhas.append(linha)
    tab = pd.DataFrame(linhas).set_index("tipo")
    for nome in CODIFICACOES:
        sub = tab[["n", "imóveis"] + [c for c in tab.columns if c.startswith(nome)]]
        print(f"\n[{nome}]")
        print(sub.rename(columns=lambda c: c.split(" | ")[-1]).to_string())

    print(
        "\n-- diferença de MdAPE contra a atual, em pp (IC 95% por bootstrap de imóveis); < 0 é melhor"
    )
    for t in ordem:
        mask = np.ones(len(y), bool) if t == "(todos)" else (tipo == t).to_numpy()
        partes = []
        for nome in list(CODIFICACOES)[1:]:
            d, lo, hi = ic_diferenca(oof["atual (one-hot 7)"], oof[nome], y, grupos, mask)
            partes.append(f"{nome}: {d:+5.1f} [{lo:+5.1f}, {hi:+5.1f}]")
        print(f"{t:20} " + " | ".join(partes))


CASAS = {"Casa", "Casa de Condomínio", "Sobrado"}


def intervalo_por_familia(negocio: str, pool: pd.DataFrame) -> None:
    cols = joblib.load(ARTIFACT_DIR / f"final_{negocio}.joblib")["columns"]
    y = pool["Valor_Anuncio"].to_numpy()
    yl, grupos, tipo = np.log(y), pool["ID_Grupo"], pool["Tipo_Imovel"]
    o = fora_da_amostra(X_com(pool, cols, True), yl, grupos)
    familia = tipo.isin(CASAS).to_numpy()
    rng = np.random.default_rng(SEED)
    metade = dict(zip(grupos.unique(), rng.integers(0, 2, grupos.nunique()), strict=True))
    lado = grupos.map(metade).to_numpy()

    resultado = {"faixa": np.zeros(len(y), bool), "faixa × família": np.zeros(len(y), bool)}
    largura = {k: np.zeros(len(y)) for k in resultado}
    for h in (0, 1):
        cal, med = lado != h, lado == h
        iv = calibrar(yl[cal], o[cal])
        w = np.asarray(iv.meia_largura)[iv.faixa(np.exp(o[med]))]
        largura["faixa"][med] = w
        resultado["faixa"][med] = np.abs(yl[med] - o[med]) <= w
        for f in (False, True):
            ivf = calibrar(yl[cal & (familia == f)], o[cal & (familia == f)])
            alvo = med & (familia == f)
            wf = np.asarray(ivf.meia_largura)[ivf.faixa(np.exp(o[alvo]))]
            largura["faixa × família"][alvo] = wf
            resultado["faixa × família"][alvo] = np.abs(yl[alvo] - o[alvo]) <= wf

    print("\n-- intervalo de 80 %: cobertura % e largura mediana (± %), calibrado na outra metade")
    ordem = ["(todos)"] + [t for t in TIPOS if (tipo == t).any()]
    linhas = []
    for t in ordem:
        mask = np.ones(len(y), bool) if t == "(todos)" else (tipo == t).to_numpy()
        linha: dict[str, object] = {"tipo": t, "n": int(mask.sum())}
        for k in resultado:
            linha[f"{k}: cob"] = round(float(resultado[k][mask].mean()) * 100)
            linha[f"{k}: ±%"] = round(float(np.median(np.exp(largura[k][mask]) - 1)) * 100)
        linhas.append(linha)
    print(pd.DataFrame(linhas).set_index("tipo").to_string())


def main() -> None:
    pd.set_option("display.width", 200)
    for negocio in ("venda", "aluguel"):
        bruto = carregar(negocio)
        pool = com_ibge(bruto[bruto["split"] != "teste"]).reset_index(drop=True)
        print(f"\n{'=' * 30} {negocio}: {len(pool)} anúncios, {pool['ID_Grupo'].nunique()} imóveis")
        dup = duplicatas_entre_tipos(bruto)
        print(f"\n-- pares de duplicata entre tipos diferentes (corpus inteiro): {len(dup)}")
        if len(dup):
            print(dup.groupby(["tipos", "nivel"]).size().to_string())
            print(f"em splits diferentes: {int((~dup['mesmo_split']).sum())}")
        efeito_do_tipo(negocio, pool)
        comparar(negocio, pool)
        intervalo_por_familia(negocio, pool)


if __name__ == "__main__":
    main()
