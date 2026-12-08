import teleprompter_flutuante as tf


def test_titulos_paragrafos_e_espacos():
    blocos = tf.parse_blocks("\n\n# Abertura\n\nOlá, tudo bem?\nSegunda linha\n\n\n## Fim\nTchau\n\n")
    assert blocos == [
        ("heading", "Abertura"), ("gap", ""),
        ("para", "Olá, tudo bem?"), ("para", "Segunda linha"), ("gap", ""),
        ("heading", "Fim"), ("para", "Tchau"),
    ]


def test_quebras_de_linha_do_windows():
    assert tf.parse_blocks("Um\r\nDois\rTrês") == [("para", "Um"), ("para", "Dois"), ("para", "Três")]


def test_le_utf8_com_bom_e_cp1252(tmp_path):
    utf = tmp_path / "utf.txt"
    utf.write_bytes("﻿Pix e Open Finance — ação".encode("utf-8"))
    win = tmp_path / "win.txt"
    win.write_bytes("Configuração em português".encode("cp1252"))
    assert tf.read_text(utf) == "Pix e Open Finance — ação"
    assert tf.read_text(win) == "Configuração em português"
