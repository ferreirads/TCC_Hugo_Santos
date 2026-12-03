"""Depois de `python -m scripts.reproduzir`: o indicadores.csv regerado bate com o do artigo.
Sem a saída gerada, o teste é pulado."""
import pandas as pd
import pytest

from modelo import caminhos
from scripts import comparar_com_artigo


@pytest.mark.skipif(not caminhos.INDICADORES.exists(), reason="rode antes: python -m scripts.reproduzir")
def test_indicadores_regerados_batem_com_o_artigo():
    res = comparar_com_artigo.comparar(pd.read_csv(caminhos.INDICADORES),
                                       pd.read_csv(caminhos.REFERENCIA_ARTIGO))
    assert (res.max_dif_abs == 0).all(), res[res.max_dif_abs > 0]
