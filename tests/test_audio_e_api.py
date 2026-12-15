import pytest

from modules import audio_analyzer as aa


class TestRemoverSobreposicaoAudio:
    def test_mantem_o_de_maior_score_quando_sobrepoe(self):
        momentos = [
            {"inicio_seg": 0, "fim_seg": 40, "score": 1},
            {"inicio_seg": 10, "fim_seg": 50, "score": 5},
            {"inicio_seg": 200, "fim_seg": 240, "score": 2},
        ]
        out = aa._remover_sobreposicao(momentos, distancia_minima=25)
        assert sorted(m["score"] for m in out) == [2, 5]

    def test_vazio(self):
        assert aa._remover_sobreposicao([]) == []


fastapi = pytest.importorskip("fastapi")


class TestFindCutFile:
    @pytest.fixture
    def rc(self, tmp_path, monkeypatch):
        from api import routes_cuts
        out = tmp_path / "output"
        (out / "live_a" / "sub").mkdir(parents=True)
        (out / "corte_1.mp4").write_bytes(b"x")
        (out / "live_a" / "sub" / "corte_2.mp4").write_bytes(b"x")
        (tmp_path / "segredo.txt").write_text("nao")
        monkeypatch.setattr(routes_cuts, "PASTA_OUTPUT", out)
        return routes_cuts

    def test_acha_na_raiz_e_em_subpastas(self, rc):
        assert rc._find_cut_file("corte_1.mp4").name == "corte_1.mp4"
        assert rc._find_cut_file("corte_2.mp4").name == "corte_2.mp4"

    @pytest.mark.parametrize("nome", ["..", "../segredo.txt", ".", "", "live_a", ".hidden"])
    def test_bloqueia_caminhos(self, rc, nome):
        assert rc._find_cut_file(nome) is None


class TestCutIdValido:
    def test_validacao(self):
        from api.routes_rerender import _cut_id_valido
        assert _cut_id_valido("corte_cut_0_3680")
        assert _cut_id_valido("Quem_é_o_cara_meta")
        assert not _cut_id_valido("../../etc/passwd")
        assert not _cut_id_valido("a/b")
        assert not _cut_id_valido("..")
        assert not _cut_id_valido("")
