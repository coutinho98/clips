import json

import pytest

from modules import highlights_detector as hd


def _candidatos(n):
    return [
        {"texto": f"trecho numero {i}", "inicio_seg": i * 60.0, "fim_seg": i * 60.0 + 40, "peso": 0}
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


class TestPreScreenBatch:
    def test_nao_chama_ia_se_ja_cabe(self, monkeypatch):
        monkeypatch.setattr(hd, "_chamar_ia", lambda *a, **k: pytest.fail("não devia chamar IA"))
        cands = _candidatos(3)
        assert hd._pre_screen_batch(cands, True, 5) == cands

    def test_escolhe_os_melhores_de_toda_a_live(self, monkeypatch):
        # Os melhores estão no FIM da live: o bug antigo devolvia só os primeiros.
        cands = _candidatos(30)
        bons = {25, 27, 29}

        def fake_ia(prompt, user_content, usar_ollama, max_tokens=None):
            linhas = [l for l in user_content.split("\n\n") if l.strip()]
            res = []
            for j, linha in enumerate(linhas):
                idx = int(linha.rsplit(" ", 1)[1])
                res.append({"id": j + 1, "score": 9 if idx in bons else 2})
            return json.dumps({"resultados": res})

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        top = hd._pre_screen_batch(cands, True, 3)
        assert {int(c["texto"].split()[-1]) for c in top} == bons

    def test_divide_em_lotes_e_limita_tokens(self, monkeypatch):
        chamadas = []

        def fake_ia(prompt, user_content, usar_ollama, max_tokens=None):
            chamadas.append((user_content.count("\n\n") + 1, max_tokens))
            return '{"resultados": []}'

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        hd._pre_screen_batch(_candidatos(30), True, 5, tamanho_lote=12)
        assert [n for n, _ in chamadas] == [12, 12, 6]
        assert all(mt >= 20 * n for n, mt in chamadas)

    def test_falha_total_usa_peso_heuristico_e_mantem_ordem(self, monkeypatch):
        def boom(*a, **k):
            raise RuntimeError("ollama fora")

        monkeypatch.setattr(hd, "_chamar_ia", boom)
        cands = _candidatos(20)
        cands[15]["peso"] = 10
        cands[18]["peso"] = 8
        top = hd._pre_screen_batch(cands, True, 2)
        assert [c["texto"] for c in top] == ["trecho numero 15", "trecho numero 18"]

    def test_falha_parcial_prioriza_pontuados(self, monkeypatch):
        estado = {"n": 0}

        def meio_quebrado(prompt, user_content, usar_ollama, max_tokens=None):
            estado["n"] += 1
            if estado["n"] == 1:
                raise RuntimeError("timeout")
            return '{"resultados": [{"id": 1, "score": 1}]}'

        monkeypatch.setattr(hd, "_chamar_ia", meio_quebrado)
        cands = _candidatos(24)
        cands[0]["peso"] = 100  # peso alto, mas sem score da IA
        top = hd._pre_screen_batch(cands, True, 1, tamanho_lote=12)
        assert top[0]["texto"] == "trecho numero 12"


class TestStem:
    @pytest.mark.parametrize("a,b", [
        ("discutindo", "discutiram"),
        ("engraçado", "engraçada"),
        ("revelação", "revelações"),
    ])
    def test_variacoes_juntam(self, a, b):
        assert hd._stem_pt(a) == hd._stem_pt(b)

    @pytest.mark.parametrize("palavra", ["casa", "rico", "mano", "dado", "pobre"])
    def test_palavras_curtas_nao_sao_mutiladas(self, palavra):
        assert hd._stem_pt(palavra) == palavra

    def test_sem_sufixos_curtos(self):
        assert all(len(s) >= 3 for s in hd._SUFIXOS_PT)
        assert len(hd._SUFIXOS_PT) == len(set(hd._SUFIXOS_PT))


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
        js = [{"inicio_seg": i * 30.0, "fim_seg": i * 30.0 + 60, "peso": 0} for i in range(6)]
        scores = {0: 3, 1: 9, 2: 8, 3: 2, 4: 7, 5: 1}
        top = hd._selecionar_janelas(js, scores, top_n=3)
        # 2 sobrepõe 1 em 30s -> pulado; 4 entra
        assert [j["inicio_seg"] for j in top][:2] == [30.0, 120.0]
        assert all(j["score_pre"] is not None for j in top)

    def test_sem_scores_usa_peso(self):
        js = [{"inicio_seg": i * 100.0, "fim_seg": i * 100.0 + 60, "peso": p} for i, p in enumerate([1, 5, 3])]
        assert hd._selecionar_janelas(js, {}, top_n=1)[0]["peso"] == 5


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

        def fake_ia(prompt, conteudo, usar_ollama, max_tokens=None):
            if "pré-avaliador" in prompt:
                chamadas["pre"] += 1
                n = conteudo.count("\n\n") + 1
                return json.dumps({"resultados": [{"id": i + 1, "score": 6} for i in range(n)]})
            chamadas["aval"] += 1
            return json.dumps({"bom": True, "score_viral": 8, "titulo": "T", "hook_text": "frase numero",
                               "tema": f"tema {chamadas['aval']}", "inicio_id": 5, "fim_id": 20})

        monkeypatch.setattr(hd, "_chamar_ia", fake_ia)
        monkeypatch.setattr(hd, "_usar_ollama", lambda: False)
        monkeypatch.setattr(hd, "OPENAI_API_KEY", "x")
        monkeypatch.setattr(hd, "_remover_temas_duplicados", lambda c: c)
        cortes = hd.detectar_highlights({"segmentos": segs}, max_cortes=3)

        n_janelas = len(hd._janelas_cobertura(segs))
        assert chamadas["pre"] == -(-n_janelas // hd.COBERTURA_LOTE)  # todos os trechos lidos
        assert 0 < len(cortes) <= 3
        for c in cortes:
            assert c["limites_ia"] is True
            assert 15 <= c["fim_seg"] - c["inicio_seg"] <= hd.DUR_MAX_IA


def test_ia_fora_do_ar_aborta_sem_avaliar(monkeypatch):
    chamadas = []

    def falha(prompt, conteudo, usar_ollama, max_tokens=None):
        chamadas.append(prompt)
        raise RuntimeError("401")

    monkeypatch.setattr(hd, "_chamar_ia", falha)
    monkeypatch.setattr(hd, "_usar_ollama", lambda: False)
    monkeypatch.setattr(hd, "OPENAI_API_KEY", "x")
    assert hd.detectar_highlights({"segmentos": _live(300)}, max_cortes=3) == []
    assert all("pré-avaliador" in p for p in chamadas)  # nenhuma avaliação detalhada
