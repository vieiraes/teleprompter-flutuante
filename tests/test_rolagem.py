import time
from pathlib import Path

import teleprompter_flutuante as tf

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "exemplo.txt"


def frase_na_leitura(w):
    return next(t for _k, t, y, h in w.lines if y + h / 2 > w.offset)


def novo(app):
    w = tf.Teleprompter(str(EXEMPLO))
    w.resize(960, 210)
    w.show()
    app.processEvents()
    return w


def test_inicio_cai_na_primeira_frase_e_nao_no_titulo(app):
    w = novo(app)
    assert frase_na_leitura(w).startswith("Este é um texto")


def test_pula_partes_para_frente_e_para_tras(app):
    w = novo(app)
    w.jump_section(+1)
    w.offset, w.target = w.target, None
    assert frase_na_leitura(w).startswith("Ctrl+Alt+seta para cima")
    w.jump_section(-1)
    w.offset, w.target = w.target, None
    assert frase_na_leitura(w).startswith("Este é um texto")


def test_mesma_frase_ao_mudar_letra_e_largura(app):
    w = novo(app)
    w.jump_section(+1)
    w.jump_section(+1)
    w.offset, w.target = w.target, None
    antes = frase_na_leitura(w)
    w.set_font_size(64)
    w.resize(600, 210)
    app.processEvents()
    assert frase_na_leitura(w).split()[:2] == antes.split()[:2]


def test_para_no_fim_do_texto(app):
    w = novo(app)
    w.playing = True
    w.offset = w.max_offset - 0.1
    w.clock.restart()
    time.sleep(0.05)
    w.tick()
    assert w.offset == w.max_offset
    assert w.playing is False
