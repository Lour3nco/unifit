"""Regras da análise de postura (app/ai/postura_regras.py), com séries sintéticas de ângulos: sem modelo e sem vídeo.

Cada teste corresponde a um problema da versão anterior (ver docs/postura.md)."""
import numpy as np
import pytest

from app.ai import postura_regras as r


def _serie(fundos: list[float], topo: float = 170.0, quadros_por_fase: int = 4) -> list[float]:
    """Repetições sintéticas: do topo até cada fundo e de volta, de forma linear."""
    serie = [topo]
    for fundo in fundos:
        serie += list(np.linspace(topo, fundo, quadros_por_fase + 1)[1:])
        serie += list(np.linspace(fundo, topo, quadros_por_fase + 1)[1:])
    return [round(float(v), 1) for v in serie]


def _condicoes(**diferente):
    """Gravação boa: pessoa sempre visível, 10 quadros/s, de lado, em 2D. Cada teste muda só o que importa."""
    return r.CondicoesDoVideo(**{"pct_pessoa": 1.0, "fps_efetivo": 10, "angulos_3d": False, **diferente})


def _tempos(serie):
    return [i * 0.1 for i in range(len(serie))]


def _esqueleto(visiveis=range(17), largura_ombros=10.0):
    """Pessoa em pé, de lado: ombros quase sobrepostos (largura pequena) e tronco de 100 px."""
    pontos = np.zeros((17, 2))
    pontos[5], pontos[6] = [100, 100], [100 + largura_ombros, 100]    # ombros
    pontos[11], pontos[12] = [100, 200], [100 + largura_ombros, 200]  # quadris
    pontos[13], pontos[14] = [100, 300], [100 + largura_ombros, 300]  # joelhos
    pontos[15], pontos[16] = [100, 400], [100 + largura_ombros, 400]  # tornozelos
    pontos[7], pontos[8] = [100, 150], [100 + largura_ombros, 150]
    pontos[9], pontos[10] = [100, 200], [100 + largura_ombros, 200]
    mascara = np.zeros(17, dtype=bool)
    mascara[list(visiveis)] = True
    return r.Deteccao(pontos, mascara)


# ---------------------------------------------------------------- regra por exercício

@pytest.mark.parametrize("nome,movimento,articulacao", [
    ("Mesa flexora", "mesa/cadeira flexora", "joelho"),       # antes: "flex" caía em cotovelo
    ("Stiff com barra", "stiff / levantamento terra", "quadril"),  # antes: avaliado pelo joelho
    ("Levantamento terra", "stiff / levantamento terra", "quadril"),
    ("Flexão de braço", "empurrar (supino, flexão, tríceps)", "cotovelo"),
    ("Agachamento livre", "agachamento / afundo", "joelho"),
    ("Leg press 45", "leg press / hack", "joelho"),
    ("Rosca direta", "rosca (bíceps)", "cotovelo"),
    ("Elevação pélvica", "elevação pélvica", "quadril"),
    ("Remada curvada", "puxar (remada, puxada, barra)", "cotovelo"),
])
def test_regra_certa_para_cada_exercicio(nome, movimento, articulacao):
    regra = r.regra_para(nome, None, {})
    assert (regra.movimento, regra.articulacao, regra.especifica) == (movimento, articulacao, True)


def test_stiff_nao_e_cobrado_por_tronco_inclinado():
    """No stiff e no terra o tronco inclinado é o movimento certo: a versão anterior acusava erro."""
    assert r.regra_para("Stiff", None, {}).tronco_max is None


def test_exercicio_desconhecido_usa_a_articulacao_que_mais_se_moveu_sem_limites():
    resumo = {"joelho": {"amplitude": 10}, "quadril": {"amplitude": 80}, "cotovelo": {"amplitude": 5}}
    regra = r.regra_para("Abdução na máquina", "Glúteo", resumo)
    assert regra.articulacao == "quadril" and not regra.especifica
    assert (regra.fundo_max, regra.topo_min, regra.tronco_max) == (None, None, None)


# ---------------------------------------------------------------- pontos e câmera

def test_ponto_escondido_nao_entra_no_calculo():
    """Filmado de lado, o lado de lá fica escondido: antes (corte 0.0) seus pontos chutados entravam no ângulo."""
    lado_esquerdo = [5, 7, 9, 11, 13, 15]
    medidas = r.medidas(_esqueleto(visiveis=lado_esquerdo))
    assert "joelho_esq" in medidas and "joelho_dir" not in medidas
    assert "tronco" in medidas  # a inclinação do tronco sai mesmo só com um lado visível


def test_detecta_video_filmado_de_frente():
    de_lado = [_esqueleto(largura_ombros=10) for _ in range(6)]
    de_frente = [_esqueleto(largura_ombros=80) for _ in range(6)]
    assert not r.filmado_de_frente(de_lado)
    assert r.filmado_de_frente(de_frente)


def test_poucos_quadros_nao_bastam_para_dizer_que_esta_de_frente():
    assert not r.filmado_de_frente([_esqueleto(largura_ombros=80)] * 3 + [None] * 10)


@pytest.mark.parametrize("caixas,anterior,esperado", [
    ([[0, 0, 50, 100], [200, 0, 400, 400]], None, 1),                        # sem histórico: a maior
    ([[0, 0, 50, 100], [200, 0, 400, 400]], [5, 0, 55, 100], 0),             # segue a mesma pessoa
    ([[0, 0, 50, 100], [200, 0, 400, 400]], [600, 600, 700, 700], 1),        # perdeu a pessoa: volta à maior
    ([], [0, 0, 10, 10], None),
])
def test_segue_sempre_a_mesma_pessoa(caixas, anterior, esperado):
    """Antes, cada quadro usava a pessoa de maior confiança e a análise podia pular para alguém ao fundo."""
    assert r.escolher_pessoa(caixas, anterior) == esperado


# ---------------------------------------------------------------- repetições e diagnóstico

def test_conta_e_mede_cada_repeticao():
    reps = r.segmentar_repeticoes(_serie([85, 90, 80]))
    assert [x.numero for x in reps] == [1, 2, 3]
    assert [x.fundo for x in reps] == [85, 90, 80]
    assert all(x.topo == 170 for x in reps)


def test_movimento_pequeno_nao_conta_repeticao():
    assert r.segmentar_repeticoes(_serie([155, 150])) == []


def test_aponta_qual_repeticao_ficou_rasa():
    regra = r.regra_para("Agachamento", None, {})
    serie = _serie([85, 130, 88])  # a 2ª desceu só até 130°
    reps = r.segmentar_repeticoes(serie)
    detalhes = r.detalhar_repeticoes(reps, regra, [10.0] * len(serie), _tempos(serie))
    assert [bool(d["problemas"]) for d in detalhes] == [False, True, False]
    assert detalhes[1]["problemas"][0].startswith("amplitude curta: o joelho flexionou só até 130°")
    assert detalhes[1]["momento"] == "0:01"


def test_aponta_extensao_incompleta_no_topo():
    regra = r.regra_para("Supino reto", None, {})
    serie = _serie([80, 80], topo=140)  # nunca estende os braços
    reps = r.segmentar_repeticoes(serie)
    detalhes = r.detalhar_repeticoes(reps, regra, [None] * len(serie), _tempos(serie))
    assert all(any(p.startswith("extensão incompleta") for p in d["problemas"]) for d in detalhes)


def test_tronco_inclinado_no_agachamento():
    regra = r.regra_para("Agachamento", None, {})
    serie = _serie([85, 85])
    tronco = [20.0] * len(serie)
    tronco[12] = 65.0  # inclinou na 2ª repetição
    detalhes = r.detalhar_repeticoes(r.segmentar_repeticoes(serie), regra, tronco, _tempos(serie))
    assert detalhes[0]["problemas"] == []
    assert detalhes[1]["problemas"] == ["tronco inclinou até 65° (máximo recomendado: 50°)"]


def test_execucao_correta_nao_tem_alerta():
    regra = r.regra_para("Agachamento", None, {})
    serie = _serie([85, 88, 86])
    reps = r.segmentar_repeticoes(serie)
    detalhes = r.detalhar_repeticoes(reps, regra, [15.0] * len(serie), _tempos(serie))
    assert r.alertas(regra, {}, detalhes, reps, _condicoes()) == []


def test_resumo_diz_quais_repeticoes_tiveram_problema():
    regra = r.regra_para("Agachamento", None, {})
    serie = _serie([85, 130, 125])
    reps = r.segmentar_repeticoes(serie)
    detalhes = r.detalhar_repeticoes(reps, regra, [15.0] * len(serie), _tempos(serie))
    textos = r.alertas(regra, {}, detalhes, reps, _condicoes())
    assert "Amplitude curta em 2 de 3 repetição(ões) (2ª, 3ª)." in textos[0]


def test_filmado_de_frente_nao_julga_a_execucao():
    regra = r.regra_para("Agachamento", None, {})
    serie = _serie([150, 150])
    reps = r.segmentar_repeticoes(serie)
    detalhes = r.detalhar_repeticoes(reps, regra, [15.0] * len(serie), _tempos(serie))
    textos = r.alertas(regra, {}, detalhes, reps, _condicoes(de_frente=True))
    assert len(textos) == 1 and "filmado de frente" in textos[0]


def test_video_longo_avisa_que_a_amostragem_ficou_baixa():
    regra = r.regra_para("Agachamento", None, {})
    textos = r.alertas(regra, {}, [], [], _condicoes(fps_efetivo=2.5))
    assert any(t.startswith("Vídeo longo") for t in textos)


def test_assimetria_so_de_frente_com_os_dois_lados_bem_visiveis():
    regra = r.regra_para("Agachamento", None, {})
    resumo = {"joelho_esq": {"min": 80, "max": 170, "cobertura": 0.9},
              "joelho_dir": {"min": 110, "max": 170, "cobertura": 0.9}}
    de_frente = _condicoes(de_frente=True, angulos_3d=True)
    assert any("Diferença de 30° entre os lados" in t for t in r.alertas(regra, resumo, [], [], de_frente))
    resumo["joelho_dir"]["cobertura"] = 0.3  # lado direito quase sempre escondido
    assert not any("entre os lados" in t for t in r.alertas(regra, resumo, [], [], de_frente))


def test_de_lado_nao_compara_os_lados():
    """De lado, um dos lados fica sempre escondido e o modelo estima a posição dele: num vídeo real isso gerou uma
    falsa "diferença de 50° entre os lados"."""
    regra = r.regra_para("Agachamento", None, {})
    resumo = {"joelho_esq": {"min": 80, "max": 170, "cobertura": 1.0},
              "joelho_dir": {"min": 130, "max": 170, "cobertura": 1.0}}
    assert not any("entre os lados" in t for t in r.alertas(regra, resumo, [], [], _condicoes(angulos_3d=True)))


def test_repeticao_rasa_entre_fundas_e_contada():
    """Antes, o limiar dependia da amplitude total: a repetição rasa (130°) entre fundas (85°) sumia da contagem."""
    reps = r.segmentar_repeticoes(_serie([85, 130, 88]))
    assert [x.fundo for x in reps] == [85, 130, 88]


def test_exercicio_que_comeca_flexionado():
    """Cadeira extensora: começa flexionado (90°), estende e volta."""
    serie = [90.0]
    for _ in range(3):
        serie += [120.0, 150.0, 165.0, 150.0, 120.0, 90.0]
    reps = r.segmentar_repeticoes(serie)
    assert len(reps) == 3 and all(x.topo == 165 for x in reps)


def test_tremida_nao_conta_como_repeticao():
    assert r.segmentar_repeticoes([170, 160, 170, 158, 170, 162, 170]) == []


# ---------------------------------------------------------------- etapa 2: MediaPipe e ângulos em 3D

def test_angulo_usa_os_pontos_3d_quando_o_modelo_estima_profundidade():
    """Na imagem (2D) a perna parece reta; em 3D o joelho está dobrado a 90° (a canela aponta para a câmera)."""
    d2 = _esqueleto()
    pontos_3d = np.zeros((17, 3))
    pontos_3d[11], pontos_3d[13], pontos_3d[15] = [0, 0, 0], [0, 0.4, 0], [0, 0.4, 0.4]  # quadril, joelho, tornozelo
    d3 = r.Deteccao(d2.pontos, d2.visiveis, pontos_3d)
    assert r.medidas(d2)["joelho_esq"] == pytest.approx(180, abs=1)
    assert r.medidas(d3)["joelho_esq"] == pytest.approx(90, abs=1)


def test_de_frente_com_angulos_3d_avalia_mas_avisa():
    assert _condicoes(de_frente=True, angulos_3d=True).execucao_avaliavel
    assert not _condicoes(de_frente=True, angulos_3d=False).execucao_avaliavel
    assert not _condicoes(instavel=True, angulos_3d=True).execucao_avaliavel
    regra = r.regra_para("Agachamento", None, {})
    textos = r.alertas(regra, {}, [], [], _condicoes(de_frente=True, angulos_3d=True))
    assert any("estimados em 3D" in t for t in textos)


def test_corpo_cortado_nao_julga_a_execucao():
    """Vídeo real filmado com os pés fora do quadro: o modelo "completa" a perna e o ângulo do joelho não é confiável."""
    cortado = _condicoes(corpo_cortado=True, angulos_3d=True)
    assert not cortado.execucao_avaliavel and not cortado.compara_lados
    textos = r.alertas(r.regra_para("Agachamento", None, {}), {}, [], [], cortado)
    assert len(textos) == 1 and "fora do quadro" in textos[0]


def test_detecta_membros_fora_do_quadro():
    pes_fora = _esqueleto()
    pes_fora.pontos[15], pes_fora.pontos[16] = [100, 600], [110, 600]  # tornozelos abaixo do quadro (altura 500)
    assert r.membros_fora_do_quadro([pes_fora] * 3, "joelho", largura=400, altura=500)
    assert not r.membros_fora_do_quadro([_esqueleto()] * 3, "joelho", largura=400, altura=500)
    assert not r.membros_fora_do_quadro([pes_fora] * 3, "cotovelo", largura=400, altura=500)  # o braço está no quadro


def test_conversao_dos_33_pontos_do_mediapipe_para_os_17_do_coco():
    from types import SimpleNamespace

    from app.ai.postura_modelos import deteccao_de_mediapipe
    imagem = [SimpleNamespace(x=i / 100, y=i / 50, visibility=0.9 if i != 26 else 0.1) for i in range(33)]
    mundo = [SimpleNamespace(x=float(i), y=0.0, z=-float(i)) for i in range(33)]
    d = deteccao_de_mediapipe(imagem, mundo, largura=200, altura=100)
    assert d.pontos.shape == (17, 2) and d.pontos_3d.shape == (17, 3)
    assert tuple(d.pontos[5]) == pytest.approx((11 / 100 * 200, 11 / 50 * 100))  # ombro esq. = ponto 11 do MediaPipe
    assert tuple(d.pontos_3d[13]) == (25.0, 0.0, -25.0)                          # joelho esq. = ponto 25
    assert d.visiveis[13] and not d.visiveis[14]                                 # joelho dir. (26) pouco visível


def test_tremida_normal_do_rastreamento_nao_e_instabilidade():
    """Série real (vídeo de agachamento, 15 quadros/s): 2 repetições limpas com tremidas de 1-2° entre quadros.
    Antes, cada tremida contava como inversão de direção e a análise era barrada como "instável"."""
    serie = [156, 156, 165, 169, 172, 174, 174, 175, 175, 175, 175, 175, 175, 175, 174, 174, 175, 173, 172, 166, 161,
             155, 155, 146, 137, 131, 122, 115, 108, 110, 102, 102, 96, 92, 92, 92, 92, 93, 91, 91, 96, 98, 99, 106,
             118, 126, 153, 150, 155, 155, 159, 170, 171, 174, 175, 176, 176, 176, 176, 176, 176, 176, 176, 176, 175,
             173, 165, 159, 152, 145, 147, 138, 122, 117, 111, 109, 105, 98, 99, 97, 98, 94, 97, 96, 101, 100, 96, 98,
             102, 109, 123, 137, 148, 152, 158, 157, 160, 167, 170, 173, 175, 175, 175, 175, 175, 175, 175]
    reps = r.segmentar_repeticoes(r.suavizar(serie))
    assert len(reps) == 2
    assert not r.rastreamento_instavel(serie, r.suavizar(serie))


def test_sinal_caotico_continua_instavel():
    caotico = [170, 90, 160, 80, 150, 100, 170, 85, 165, 95, 160, 90, 170, 80]
    assert r.rastreamento_instavel(caotico, r.suavizar(caotico))



# ---------------------------------------------------------------- movimentos de preparação (vídeo real)

def _reps_do_video_real():
    """Joelho no fundo e tronco máximo medidos num vídeo real de agachamento com kettlebells, de lado: o 1º e o
    último movimento são a pessoa se curvando para pegar e soltar o peso."""
    medidas = [(120, 70), (57, 23), (38, 22), (45, 24), (44, 24), (32, 25), (42, 24), (109, 80)]
    serie, tronco, reps = [], [], []
    for n, (fundo, tronco_max) in enumerate(medidas, start=1):
        inicio = len(serie)
        serie += [165.0, fundo, 165.0]
        tronco += [10.0, tronco_max, 10.0]
        reps.append(r.Repeticao(n, inicio + 1, fundo, 165.0, inicio, inicio + 2))
    return reps, tronco


def test_pegar_e_soltar_o_peso_nao_contam_como_repeticao():
    reps, tronco = _reps_do_video_real()
    validas, preparacao = r.separar_preparacao(reps, tronco)
    assert [x.fundo for x in preparacao] == [120, 109]
    assert [x.numero for x in validas] == [1, 2, 3, 4, 5, 6] and validas[0].fundo == 57


def test_ultima_repeticao_rasa_por_cansaco_continua_contada():
    """Rasa, mas com o tronco como o das outras: é erro de execução, não preparação."""
    reps, tronco = _reps_do_video_real()
    reps, tronco = reps[1:7], tronco[3:21]
    reps = [r.Repeticao(n, x.fundo_i - 3, x.fundo, x.topo, x.inicio_i - 3, x.fim_i - 3) for n, x in enumerate(reps, 1)]
    cansada = r.Repeticao(7, 19, 110, 165.0, 18, 20)
    validas, preparacao = r.separar_preparacao(reps + [cansada], tronco + [10.0, 26.0, 10.0])
    assert preparacao == [] and validas[-1].fundo == 110


def test_com_poucos_movimentos_nada_e_separado():
    reps, tronco = _reps_do_video_real()
    assert r.separar_preparacao(reps[:2], tronco) == (reps[:2], [])
