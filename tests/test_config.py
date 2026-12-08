import json

import teleprompter_flutuante as tf


def grava(cfg):
    path = tf.config_path()
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)


def test_sem_arquivo_usa_padrao():
    assert tf.load_config() == tf.DEFAULTS


def test_valores_fora_da_faixa_sao_corrigidos():
    grava({"font_size": 999, "speed": 0, "bg_opacity": -1, "text_opacity": 0.01,
           "text_color": "Roxo", "align": "direita", "chave_desconhecida": 1})
    cfg = tf.load_config()
    assert cfg["font_size"] == tf.FONT_MAX
    assert cfg["speed"] == tf.SPEED_MIN
    assert cfg["bg_opacity"] == tf.MIN_BG
    assert cfg["text_opacity"] == tf.MIN_TEXT
    assert cfg["text_color"] == "Branco"
    assert cfg["align"] == "centro"
    assert "chave_desconhecida" not in cfg


def test_valor_invalido_nao_quebra():
    grava({"speed": "rápido"})
    assert tf.load_config()["speed"] == tf.DEFAULTS["speed"]


def test_salva_e_le_de_novo():
    cfg = dict(tf.DEFAULTS, speed=15, text_color="Creme")
    tf.save_config(cfg)
    assert tf.load_config()["speed"] == 15
    assert tf.load_config()["text_color"] == "Creme"
