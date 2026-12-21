"""Agrupamento de duplicatas do `unificar`: o tipo do portal não separa o mesmo imóvel (P28)."""

import pandas as pd

from ml.pipeline.unificar import agrupar_duplicatas


def _anuncio(id_: str, tipo: str, **extra: object) -> dict[str, object]:
    base: dict[str, object] = {
        "ID_Imovel": id_,
        "Tipo_Negocio": "venda",
        "Tipo_Imovel": tipo,
        "Bairro": "Fátima",
        "Quartos": 3,
        "Banheiros": 2,
        "Area_m2": 150.0,
        "Valor_Anuncio": 600_000.0,
        "Endereco_Completo": "Rua Exemplo, 100",
    }
    return base | extra


def test_mesmo_imovel_com_tipos_diferentes_fica_no_mesmo_grupo() -> None:
    df = pd.DataFrame([_anuncio("a", "Casa"), _anuncio("b", "Casa de Condomínio")])
    grupos, pares = agrupar_duplicatas(df)
    assert grupos["ID_Grupo"].nunique() == 1
    assert pares["nivel"].tolist() == ["certo"]


def test_tipo_diferente_nao_basta_para_juntar() -> None:
    df = pd.DataFrame([_anuncio("a", "Casa"), _anuncio("b", "Casa de Condomínio", Quartos=4)])
    grupos, _ = agrupar_duplicatas(df)
    assert grupos["ID_Grupo"].nunique() == 2


def test_negocio_e_bairro_continuam_separando() -> None:
    df = pd.DataFrame(
        [
            _anuncio("a", "Casa"),
            _anuncio("b", "Casa", Bairro="Centro"),
            _anuncio("c", "Casa", Tipo_Negocio="aluguel"),
        ]
    )
    grupos, _ = agrupar_duplicatas(df)
    assert grupos["ID_Grupo"].nunique() == 3
