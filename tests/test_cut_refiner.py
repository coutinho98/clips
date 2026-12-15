from conftest import seg
from modules import cut_refiner as cr


def _segmentos_continuos(n, dur=3.0, texto="frase qualquer."):
    return [seg(i * dur, (i + 1) * dur, texto) for i in range(n)]


class TestFimDeSentenca:
    def test_none_nao_quebra(self):
        assert cr._fim_de_sentenca(None) is False
        assert cr._fim_de_sentenca(None, []) is False

    def test_pontuacao_final(self):
        assert cr._fim_de_sentenca(seg(0, 1, "acabou."))
        assert cr._fim_de_sentenca(seg(0, 1, "sério?"))
        assert cr._fim_de_sentenca(seg(0, 1, "nossa…"))

    def test_sem_pontuacao_sem_contexto(self):
        assert not cr._fim_de_sentenca(seg(0, 1, "e aí ele falou"))

    def test_pausa_longa_depois_conta_como_fim(self):
        segs = [seg(0, 2, "e aí ele falou"), seg(4, 6, "outra coisa")]
        assert cr._fim_de_sentenca(segs[0], segs)

    def test_proximo_comeca_com_conectivo(self):
        segs = [seg(0, 2, "foi isso"), seg(2.2, 4, "então a gente foi")]
        assert cr._fim_de_sentenca(segs[0], segs)

    def test_conectivo_precisa_ser_palavra_inteira(self):
        # "meudeus" / "mas" dentro de "massa" não podem contar como conectivo
        segs = [seg(0, 2, "foi isso"), seg(2.2, 4, "massa demais")]
        assert not cr._fim_de_sentenca(segs[0], segs)

    def test_ultimo_segmento_e_fim(self):
        segs = [seg(0, 2, "foi isso")]
        assert cr._fim_de_sentenca(segs[0], segs)


class TestRefinarCortes:
    def test_respeita_duracao_maxima(self):
        segs = _segmentos_continuos(40)  # 120s
        cortes = [{"inicio_seg": 0, "fim_seg": 100, "score_viral": 8}]
        out = cr.refinar_cortes(cortes, {"segmentos": segs}, duracao_min=20, duracao_max=45)
        assert len(out) == 1
        assert out[0]["fim_seg"] - out[0]["inicio_seg"] <= 45

    def test_reducao_preserva_mais_o_inicio(self):
        # O excesso sai 70% do fim e 30% do começo: o setup inicial fica.
        segs = _segmentos_continuos(40)
        cortes = [{"inicio_seg": 30, "fim_seg": 90}]
        out = cr.refinar_cortes(cortes, {"segmentos": segs}, duracao_min=20, duracao_max=45)
        corte = out[0]
        cortado_inicio = corte["inicio_seg"] - 30
        cortado_fim = 90 - corte["fim_seg"]
        assert cortado_inicio < cortado_fim

    def test_expande_corte_curto(self):
        segs = _segmentos_continuos(40)
        cortes = [{"inicio_seg": 30, "fim_seg": 36}]
        out = cr.refinar_cortes(cortes, {"segmentos": segs}, duracao_min=20, duracao_max=45)
        assert out[0]["fim_seg"] - out[0]["inicio_seg"] >= 20

    def test_limites_caem_em_segmentos(self):
        segs = _segmentos_continuos(40)
        bordas_ini = {s["inicio"] for s in segs}
        bordas_fim = {s["fim"] for s in segs}
        out = cr.refinar_cortes([{"inicio_seg": 31.3, "fim_seg": 62.7}], {"segmentos": segs},
                                duracao_min=20, duracao_max=45)
        assert out[0]["inicio_seg"] in bordas_ini
        assert out[0]["fim_seg"] in bordas_fim

    def test_sem_segmentos_devolve_igual(self):
        cortes = [{"inicio_seg": 0, "fim_seg": 30}]
        assert cr.refinar_cortes(cortes, {"segmentos": []}) == cortes


class TestReduzirCorte:
    def test_segmento_gigante_usa_fallback_com_corte_duro(self):
        segs = [seg(0, 80, "um monólogo enorme sem pausa")]
        ini, fim = cr._reduzir_corte(0, 80, segs, 45)
        assert fim - ini <= 50
        assert fim > ini


class TestLimitesDaIA:
    def test_mantem_limites_e_adiciona_reacao_sem_invadir_proxima_fala(self):
        segs = [seg(0, 10, "começo."), seg(10.2, 50, "meio longo."), seg(50.5, 60, "fim."), seg(65, 70, "outro assunto.")]
        out = cr.refinar_cortes([{"inicio_seg": 0.0, "fim_seg": 60.0, "limites_ia": True}],
                                {"segmentos": segs}, duracao_min=20, duracao_max=45)
        assert out[0]["inicio_seg"] == 0.0
        # não foi cortado para 45s; ganhou respiro de reação até antes da próxima fala
        assert 60.0 < out[0]["fim_seg"] <= 61.2

    def test_reacao_para_antes_da_proxima_fala(self):
        segs = [seg(0, 30, "a."), seg(30.4, 40, "b.")]
        out = cr.refinar_cortes([{"inicio_seg": 0.0, "fim_seg": 30.0, "limites_ia": True}], {"segmentos": segs})
        assert out[0]["fim_seg"] <= 30.4

    def test_respeita_teto_da_ia(self):
        segs = _segmentos_continuos(60, dur=3.0)
        out = cr.refinar_cortes([{"inicio_seg": 0.0, "fim_seg": 150.0, "limites_ia": True}],
                                {"segmentos": segs}, duracao_max_ia=90)
        assert out[0]["fim_seg"] - out[0]["inicio_seg"] <= 90
