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
