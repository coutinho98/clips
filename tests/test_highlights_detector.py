import json

import pytest

from modules import highlights_detector as hd


def _candidatos(n):
    return [
        {"texto": f"trecho numero {i}", "inicio_seg": i * 60.0, "fim_seg": i * 60.0 + 40}
        for i in range(n)
    ]


class TestParserPreScreen:
    def test_formato_resultados(self):
        resp = '{"resultados": [{"id": 1, "score": 7}, {"id": 2, "score": 3}]}'
        assert hd._parsear_scores_pre_screen(resp, 2) == {0: 7.0, 1: 3.0}

    def test_com_markdown_e_texto_em_volta(self):
        resp = 'Aqui:\n```json\n{"resultados": [{"id": "2", "score": "9"}]}\n```'
        assert hd._parsear_scores_pre_screen(resp, 3) == {1: 9.0}

    def test_ids_fora_do_lote_e_lixo_ignorados(self):
        resp = '{"resultados": [{"id": 0, "score": 9}, {"id": 5, "score": 9}, {"id": "x"}, 4]}'
        assert hd._parsear_scores_pre_screen(resp, 3) == {}

    def test_json_truncado(self):
        assert hd._parsear_scores_pre_screen('{"resultados": [{"id": 1, "sco', 3) == {}

    def test_vazio(self):
        assert hd._parsear_scores_pre_screen("", 3) == {}
        assert hd._parsear_scores_pre_screen(None, 3) == {}


class TestPontuarEmLotes:
    def test_le_todos_e_acha_os_melhores_do_fim_da_live(self, monkeypatch):
        cands = _candidatos(30)
        bons = {25, 27, 29}

        def fake_ia(prompt, user_content, max_tokens=None):
            linhas = [l for l in user_content.split("\n\n") if l.strip()]
            res = [{"id": j + 1, "score": 9 if int(l.rsplit(" ", 1)[1]) in bons else 2} for j, l in enumerate(linhas)]
            return json.dumps({"resultados": res})

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        scores, ok = hd._pontuar_em_lotes(cands, tamanho_lote=12)
        assert ok == 3 and len(scores) == 30
        top = hd._selecionar_janelas(cands, scores, top_n=3)
        assert {int(c["texto"].split()[-1]) for c in top} == bons

    def test_divide_em_lotes_e_limita_tokens(self, monkeypatch):
        chamadas = []

        def fake_ia(prompt, user_content, max_tokens=None):
            chamadas.append((user_content.count("\n\n") + 1, max_tokens))
            return '{"resultados": []}'

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        hd._pontuar_em_lotes(_candidatos(30), tamanho_lote=12)
        assert [n for n, _ in chamadas] == [12, 12, 6]
        assert all(mt >= 20 * n for n, mt in chamadas)

    def test_lote_que_falha_fica_sem_nota(self, monkeypatch):
        estado = {"n": 0}

        def meio_quebrado(prompt, user_content, max_tokens=None):
            estado["n"] += 1
            if estado["n"] == 1:
                raise RuntimeError("timeout")
            return '{"resultados": [{"id": 1, "score": 7}]}'

        monkeypatch.setattr(hd, "_chamar_ia", meio_quebrado)
        scores, ok = hd._pontuar_em_lotes(_candidatos(24), tamanho_lote=12)
        assert ok == 1 and scores == {12: 7.0}


class TestHook:
    def test_hook_real(self):
        texto = "olha, ele foi covarde demais pra admitir que tava errado, sabe"
        assert hd._verificar_hook_na_transcricao("covarde demais pra admitir", texto)

    def test_hook_inventado(self):
        texto = "a gente tava falando de futebol ontem"
        assert not hd._verificar_hook_na_transcricao("revelação chocante do século", texto)

    def test_vazios(self):
        assert not hd._verificar_hook_na_transcricao("", "algo")
        assert not hd._verificar_hook_na_transcricao("algo", "")


class TestParserAvaliacao:
    def test_objeto_unico(self):
        r = hd._parsear_resposta_bruta('{"bom": true, "titulo": "X", "score_viral": 8}')
        assert r and r[0]["score_viral"] == 8

    def test_lista_cortes(self):
        r = hd._parsear_resposta_bruta('{"cortes": [{"titulo": "a"}, {"titulo": "b"}]}')
        assert [c["titulo"] for c in r] == ["a", "b"]


# ── Cobertura total + limites escolhidos pela IA ─────────────────────────────

def _live(n_segs, dur=2.0):
    from conftest import seg
    return [seg(i * dur, (i + 1) * dur - 0.2, f"frase numero {i} com algumas palavras aqui.") for i in range(n_segs)]


class TestJanelasCobertura:
    def test_cobre_a_live_inteira(self):
        segs = _live(300)  # 10 min
        janelas = hd._janelas_cobertura(segs, janela=60, passo=30)
        assert janelas[0]["inicio_seg"] == segs[0]["inicio"]
        assert janelas[-1]["fim_seg"] >= segs[-1]["fim"] - 60
        # sem buracos: cada janela começa antes do fim da anterior
        for a, b in zip(janelas, janelas[1:]):
            assert b["inicio_seg"] < a["fim_seg"]

    def test_janelas_alinhadas_a_frases_e_no_limite(self):
        segs = _live(100)
        inicios = {s["inicio"] for s in segs}
        fins = {s["fim"] for s in segs}
        for j in hd._janelas_cobertura(segs, janela=60, passo=30):
            assert j["inicio_seg"] in inicios and j["fim_seg"] in fins
            assert j["fim_seg"] - j["inicio_seg"] <= 60

    def test_frase_maior_que_a_janela_nao_trava(self):
        from conftest import seg
        segs = [seg(0, 200, "uma fala enorme sem pausa nenhuma por muito tempo mesmo"), seg(201, 203, "fim de tudo agora sim pessoal valeu")]
        assert len(hd._janelas_cobertura(segs, janela=60, passo=30)) >= 1

    def test_vazio(self):
        assert hd._janelas_cobertura([]) == []


class TestSelecionarJanelas:
    def test_prefere_score_e_evita_janelas_sobrepostas(self):
        js = [{"inicio_seg": i * 30.0, "fim_seg": i * 30.0 + 60} for i in range(6)]
        scores = {0: 3, 1: 9, 2: 8, 3: 2, 4: 7, 5: 1}
        top = hd._selecionar_janelas(js, scores, top_n=3)
        # 2 sobrepõe 1 em 30s -> pulado; 4 entra
        assert [j["inicio_seg"] for j in top][:2] == [30.0, 120.0]
        assert all(j["score_pre"] is not None for j in top)

    def test_sem_nota_do_ollama_nao_entra(self):
        js = [{"inicio_seg": i * 100.0, "fim_seg": i * 100.0 + 60} for i in range(3)]
        assert hd._selecionar_janelas(js, {}, top_n=2) == []
        assert [j["inicio_seg"] for j in hd._selecionar_janelas(js, {2: 4}, top_n=2)] == [200.0]


class TestLimitesPorIds:
    def test_converte_ids_em_segundos(self):
        segs = _live(40)  # frases de 2s
        assert hd._limites_por_ids({"inicio_id": 3, "fim_id": 20}, segs) == (segs[2]["inicio"], segs[19]["fim"])

    def test_curto_demais_estica_ate_o_minimo(self):
        segs = _live(40)
        ini, fim = hd._limites_por_ids({"inicio_id": 5, "fim_id": 6}, segs, dur_min=15)
        assert fim - ini >= 15 and ini == segs[4]["inicio"]

    def test_longo_demais_encolhe_sem_cortar_frase(self):
        segs = _live(80)
        ini, fim = hd._limites_por_ids({"inicio_id": 1, "fim_id": 80}, segs, dur_max=30)
        assert fim - ini <= 30 and fim in {s["fim"] for s in segs}

    @pytest.mark.parametrize("r", [{}, {"inicio_id": "x", "fim_id": 3}, {"inicio_id": 9, "fim_id": 2},
                                   {"inicio_id": 0, "fim_id": 5}, {"inicio_id": 1, "fim_id": 999}])
    def test_ids_invalidos(self, r):
        assert hd._limites_por_ids(r, _live(20)) is None


class TestDetectarHighlightsFluxo:
    def test_le_a_live_toda_e_usa_limites_da_ia(self, monkeypatch):
        segs = _live(600)  # 20 min
        chamadas = {"pre": 0, "aval": 0}

        def fake_ia(prompt, conteudo, max_tokens=None):
            if "pré-avaliador" in prompt:
                chamadas["pre"] += 1
                n = conteudo.count("\n\n") + 1
                return json.dumps({"resultados": [{"id": i + 1, "score": 6} for i in range(n)]})
            chamadas["aval"] += 1
            return json.dumps({"bom": True, "score_viral": 8, "titulo": "T", "hook_text": "frase numero",
                               "tema": f"tema {chamadas['aval']}", "inicio_id": 5, "fim_id": 20})

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        monkeypatch.setattr(hd, "_usar_ollama", lambda: True)
        monkeypatch.setattr(hd, "_descarregar_ollama", lambda: None)
        monkeypatch.setattr(hd, "_remover_temas_duplicados", lambda c: c)
        cortes = hd.detectar_highlights({"segmentos": segs}, max_cortes=3)

        n_janelas = len(hd._janelas_cobertura(segs))
        assert chamadas["pre"] == -(-n_janelas // hd.COBERTURA_LOTE)  # todos os trechos lidos
        assert 0 < len(cortes) <= 3
        for c in cortes:
            assert c["limites_ia"] is True
            assert 15 <= c["fim_seg"] - c["inicio_seg"] <= hd.DUR_MAX_IA


def test_ollama_nao_responde_aborta_sem_avaliar(monkeypatch):
    chamadas = []

    def falha(prompt, conteudo, max_tokens=None):
        chamadas.append(prompt)
        raise RuntimeError("connection refused")

    monkeypatch.setattr(hd, "_chamar_ia", falha)
    monkeypatch.setattr(hd, "_usar_ollama", lambda: True)
    with pytest.raises(hd.OllamaIndisponivel):
        hd.detectar_highlights({"segmentos": _live(300)}, max_cortes=3)
    assert chamadas and all("pré-avaliador" in p for p in chamadas)  # nenhuma avaliação detalhada


def test_sem_ollama_nao_tenta_nada(monkeypatch):
    monkeypatch.setattr(hd, "_usar_ollama", lambda: False)
    monkeypatch.setattr(hd, "_chamar_ia", lambda *a, **k: pytest.fail("não devia chamar"))
    with pytest.raises(hd.OllamaIndisponivel):
        hd.detectar_highlights({"segmentos": _live(300)}, max_cortes=3)


class TestPicosAudio:
    def test_aceita_momentos_do_pipeline(self):
        # formato de detectar_momentos_interessantes: janela larga + payoff_seg + score
        momentos = [{"inicio_seg": 100.0, "fim_seg": 160.0, "score": 3.0, "payoff_seg": 145.0}]
        assert hd._centros_picos(momentos) == [(145.0, 3.0)]

    def test_aceita_picos_crus(self):
        picos = [{"inicio_seg": 10.0, "fim_seg": 14.0, "energia_relacionada": 2.5}]
        assert hd._centros_picos(picos) == [(12.0, 2.5)]

    def test_marca_voz_alta_na_linha_certa(self):
        segs = _live(10)
        texto, _ = hd._linhas_numeradas(segs, 0, 20, centros=[(7.0, 3.0)])
        linhas = texto.split("\n")
        assert hd.MARCA_AUDIO in linhas[3]  # segmento 3 cobre 6.0-7.8s
        assert sum(hd.MARCA_AUDIO in l for l in linhas) == 1


class TestPerfis:
    def test_todas_as_tags_tem_perfil(self):
        assert set(hd.PERFIS_FOCO) == set(hd.TAGS_CONTEUDO) == set(hd.FOCUS_DESCRICOES)

    def test_perfil_so_tem_instrucoes_para_o_ollama(self):
        for perfil in hd.PERFIS_FOCO.values():
            assert set(perfil) == {"limites", "duracao"}


class TestTags:
    def test_viral_so_com_score_alto(self):
        assert "viral" not in hd._montar_tags(None, ["engraçado", "viral"], 6)
        assert "viral" in hd._montar_tags(None, ["engraçado"], 8)

    def test_foco_primeiro_e_ia_valida_sem_acento(self):
        tags = hd._montar_tags("drama", ["polemica", "inventada", "drama"], 5)
        assert tags[:2] == ["drama", "polêmica"]
        assert "inventada" not in tags

    def test_mantem_hashtags_de_plataforma(self):
        assert hd._montar_tags(None, None, 5) == hd.HASHTAGS_PLATAFORMA

    def test_foco_viral_nunca_some(self):
        assert hd._montar_tags("viral", [], 5)[0] == "viral"


class TestRanking:
    def test_aderencia_pesa_com_foco(self):
        forte_fora = {"score_viral": 9, "aderencia_foco": 6}
        bom_no_foco = {"score_viral": 7, "aderencia_foco": 10}
        assert hd._chave_ranking(bom_no_foco) > hd._chave_ranking(forte_fora)

    def test_sem_aderencia_usa_score(self):
        assert hd._chave_ranking({"score_viral": 7}) == (7, 0)


class TestFluxoComFoco:
    def _rodar(self, monkeypatch, aderencias, focus_tag="engraçado", picos=None):
        segs = _live(600)
        prompts, juizes = [], []
        n = {"aval": 0}

        def fake_ia(prompt, conteudo, max_tokens=None):
            if "pré-avaliador" in prompt:
                k = conteudo.count("\n\n") + 1
                return json.dumps({"resultados": [{"id": i + 1, "score": 6} for i in range(k)]})
            if "classifica clipes" in prompt:  # juiz às cegas
                ad = aderencias[(n["aval"] - 1) % len(aderencias)]
                juizes.append(prompt)
                if ad is None:
                    return "não sei"
                return json.dumps({"notas_tags": {"engraçado": ad, "drama": 2, "reflexão": 1}})
            prompts.append((prompt, conteudo))
            n["aval"] += 1
            return json.dumps({"bom": True, "score_viral": 7, "titulo": "T", "tema": f"t{n['aval']}",
                               "inicio_id": 5, "fim_id": 20})

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        monkeypatch.setattr(hd, "_usar_ollama", lambda: True)
        monkeypatch.setattr(hd, "_descarregar_ollama", lambda: None)
        monkeypatch.setattr(hd, "_remover_temas_duplicados", lambda c: c)
        cortes = hd.detectar_highlights({"segmentos": segs}, picos_audio=picos, max_cortes=3, focus_tag=focus_tag)
        self.juizes = juizes
        return cortes, prompts

    def test_descarta_fora_do_foco(self, monkeypatch):
        cortes, _ = self._rodar(monkeypatch, [3])
        assert cortes == []

    def test_descarta_sem_nota_de_aderencia(self, monkeypatch):
        cortes, _ = self._rodar(monkeypatch, [None])
        assert cortes == []

    def test_ordem_pela_media_de_score_e_aderencia(self, monkeypatch):
        cortes, _ = self._rodar(monkeypatch, [6, 10, 8])
        ads = [c["aderencia_foco"] for c in cortes]
        assert ads == sorted(ads, reverse=True)

    def test_prompt_traz_regras_da_tag_e_tags_reais(self, monkeypatch):
        cortes, prompts = self._rodar(monkeypatch, [9])
        assert cortes
        assert "PREPARAÇÃO da piada" in prompts[0][0]
        assert self.juizes and all("FOCO" not in j and "ENGRAÇADO" not in j for j in self.juizes)  # juiz não sabe o foco
        for c in cortes:
            assert c["tags"][0] == "engraçado"
            assert "viral" not in c["tags"]  # score 7
            assert c["fim_seg"] - c["inicio_seg"] <= hd.PERFIS_FOCO["engraçado"]["duracao"][1] + 15

    def test_marca_audio_chega_na_avaliacao(self, monkeypatch):
        picos = [{"inicio_seg": 0, "fim_seg": 60, "score": 4.0, "payoff_seg": float(t)} for t in range(30, 1200, 90)]
        _, prompts = self._rodar(monkeypatch, [9], picos=picos)
        assert any(hd.MARCA_AUDIO in conteudo for _, conteudo in prompts)


class TestOllamaCaiNoMeio:
    def test_reconecta_se_voltar(self, monkeypatch):
        import requests
        estado = {"n": 0}

        def instavel(*a, **k):
            estado["n"] += 1
            if estado["n"] < 3:
                raise requests.ConnectionError("refused")
            return "ok"

        monkeypatch.setattr(hd, "_chamar_ollama_uma_vez", instavel)
        monkeypatch.setattr(hd, "OLLAMA_ESPERA_SEG", 0)
        assert hd._chamar_ollama("s", "u") == "ok"

    def test_nao_entrega_resultado_pela_metade(self, monkeypatch):
        import requests
        segs = _live(600)
        n = {"aval": 0}

        def ollama(prompt, conteudo, num_predict=400):
            if "pré-avaliador" in prompt:
                k = conteudo.count("\n\n") + 1
                return json.dumps({"resultados": [{"id": i + 1, "score": 6} for i in range(k)]})
            n["aval"] += 1
            if n["aval"] > 2:
                raise requests.ConnectionError("oom-kill")
            return json.dumps({"bom": True, "score_viral": 8, "tema": f"t{n['aval']}", "inicio_id": 5, "fim_id": 20})

        monkeypatch.setattr(hd, "_chamar_ollama_uma_vez", ollama)
        monkeypatch.setattr(hd, "OLLAMA_ESPERA_SEG", 0)
        monkeypatch.setattr(hd, "_usar_ollama", lambda: True)
        monkeypatch.setattr(hd, "_descarregar_ollama", lambda: None)
        with pytest.raises(hd.OllamaIndisponivel):
            hd.detectar_highlights({"segmentos": segs}, max_cortes=3)


class TestAderenciaAoFoco:
    def test_tag_forte_passa(self):
        assert hd._aderencia_ao_foco("polêmica", {"polêmica": 8, "reflexão": 6}, 7) == (8, None)

    def test_tag_fraca_nao_passa(self):
        ad, motivo = hd._aderencia_ao_foco("polêmica", {"polêmica": 2, "reflexão": 8}, 9)
        assert motivo and "fora do foco" in motivo

    def test_outra_tag_muito_mais_forte_nao_passa(self):
        ad, motivo = hd._aderencia_ao_foco("polêmica", {"polêmica": 5, "emocional": 9}, 8)
        assert motivo and "emocional" in motivo

    def test_viral_usa_o_score(self):
        assert hd._aderencia_ao_foco("viral", {}, 8) == (8, None)
        assert hd._aderencia_ao_foco("viral", {}, 4)[1]

    def test_tags_pelas_notas(self):
        assert hd._tags_pelas_notas({"engraçado": 9, "drama": 6, "dica": 7, "reflexão": 2}) == ["engraçado", "dica"]

    def test_notas_aceitam_sem_acento_e_ignoram_lixo(self):
        r = {"notas_tags": {"polemica": "7", "Engraçado": 3, "inventada": 9, "drama": "x"}}
        assert hd._notas_tags(r) == {"polêmica": 7.0, "engraçado": 3.0}
