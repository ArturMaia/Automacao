# -*- coding: utf-8 -*-
"""
CONVERSOR E TRADUTOR DE DOCUMENTOS

Aba Converter:  PDF para Markdown e Markdown para PDF
Aba Traduzir:   traduz arquivos .md, .txt e .pdf e entrega em Markdown ou PDF

Como usar:   python Conversor-Tradutor.py
Precisa de:  Python 3.10 ou superior. As bibliotecas que faltarem são oferecidas para instalação.

Tradutores (gratuitos, rodam no próprio computador, sem limite e sem enviar o texto para a internet):
  Argos  rápido e leve. Baixa um pacote pequeno para cada par de idiomas, só na primeira vez.
  NLLB   lento e pesado (1,4 GB), para os idiomas que o Argos não tem. Licença CC BY-NC 4.0 (uso não comercial).
"""
import hashlib
import importlib
import importlib.util
import json
import os
import queue
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import unicodedata
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import unquote

# No Windows, o pythonw não tem terminal, e algumas bibliotecas falham ao imprimir mensagens
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# =====================================================================
# 1. AJUSTES
# =====================================================================
# nome usado no import -> nome usado no pip
LIB_DOCUMENTOS = {"pymupdf4llm": "pymupdf4llm", "markdown": "markdown"}
LIB_TRADUCAO = {"ctranslate2": "ctranslate2", "sentencepiece": "sentencepiece", "sacremoses": "sacremoses", "subword_nmt": "subword-nmt"}
OPCIONAIS = ["tkinterdnd2"]  # permite arrastar arquivos para a janela

# ---------- conversão ----------
PDF_MD, MD_PDF = "PDF → Markdown", "Markdown → PDF"
EXTENSOES = {PDF_MD: (".pdf",), MD_PDF: (".md", ".markdown")}

CSS = """
body { font-family: sans-serif; font-size: 11pt; line-height: 1.35; }
h1 { font-size: 19pt; } h2 { font-size: 15pt; } h3 { font-size: 13pt; }
h4, h5, h6 { font-size: 11pt; }
p { margin: 0 0 8pt 0; }
table { border-collapse: collapse; margin: 6pt 0 10pt 0; }
th, td { border: 1px solid #888888; padding: 4pt; font-size: 9pt; }
th { background-color: #e8eef0; }
pre, code { font-family: monospace; font-size: 9pt; }
blockquote { margin-left: 14pt; color: #444444; }
"""

# ---------- tradução ----------
EXTENSOES_TRADUCAO = (".md", ".markdown", ".txt", ".pdf")
ESCOLHER = "Clique para escolher"
# Os 202 idiomas do modelo, no formato "nome:código no NLLB"
_LISTA = (
    "Achém (alfabeto árabe):ace_Arab|Achém:ace_Latn|Africâner:afr_Latn|Aimará central:ayr_Latn|Albanês:als_Latn|"
    "Alemão:deu_Latn|Amárico:amh_Ethi|Árabe:arb_Arab|Árabe egípcio:arz_Arab|"
    "Árabe levantino do norte (sírio, libanês):apc_Arab|Árabe levantino do sul (palestino, jordaniano):ajp_Arab|"
    "Árabe marroquino:ary_Arab|Árabe mesopotâmico (iraquiano):acm_Arab|Árabe najdi (saudita):ars_Arab|"
    "Árabe ta'izzi-adeni (iemenita):acq_Arab|Árabe tunisiano:aeb_Arab|Armênio:hye_Armn|Assamês:asm_Beng|Asturiano:ast_Latn|"
    "Awadhi:awa_Deva|Azerbaijano:azj_Latn|Azerbaijano do sul:azb_Arab|Balinês:ban_Latn|Bambara:bam_Latn|"
    "Banjar (alfabeto árabe):bjn_Arab|Banjar:bjn_Latn|Basco:eus_Latn|Bashkir:bak_Cyrl|Bemba:bem_Latn|Bengali:ben_Beng|"
    "Bielorrusso:bel_Cyrl|Bhojpuri:bho_Deva|Birmanês:mya_Mymr|Bósnio:bos_Latn|Buginês:bug_Latn|Búlgaro:bul_Cyrl|"
    "Cabila:kab_Latn|Cabiyé:kbp_Latn|Cabo-verdiano (crioulo):kea_Latn|Canarês (kannada):kan_Knda|Cantonês:yue_Hant|"
    "Catalão:cat_Latn|Caxemira (alfabeto árabe):kas_Arab|Caxemira (devanágari):kas_Deva|Cazaque:kaz_Cyrl|Cebuano:ceb_Latn|"
    "Chhattisgarhi:hne_Deva|Chinês simplificado (mandarim):zho_Hans|Chinês tradicional (mandarim):zho_Hant|Chokwe:cjk_Latn|"
    "Cingalês:sin_Sinh|Coreano:kor_Hang|Crioulo haitiano:hat_Latn|Croata:hrv_Latn|Curdo central (sorâni):ckb_Arab|"
    "Curdo do norte (kurmanji):kmr_Latn|Dari:prs_Arab|Dinamarquês:dan_Latn|Dinka:dik_Latn|Diúla:dyu_Latn|"
    "Dzonga (Butão):dzo_Tibt|Eslovaco:slk_Latn|Esloveno:slv_Latn|Espanhol:spa_Latn|Esperanto:epo_Latn|Estoniano:est_Latn|"
    "Ewe:ewe_Latn|Feroês:fao_Latn|Fijiano:fij_Latn|Filipino (tagalo):tgl_Latn|Finlandês:fin_Latn|Fon:fon_Latn|"
    "Francês:fra_Latn|Friulano:fur_Latn|Fula (nigeriano):fuv_Latn|Gaélico escocês:gla_Latn|Galego:glg_Latn|Galês:cym_Latn|"
    "Georgiano:kat_Geor|Grego:ell_Grek|Guarani:grn_Latn|Guzerate:guj_Gujr|Hauçá:hau_Latn|Hebraico:heb_Hebr|Hindi:hin_Deva|"
    "Holandês (neerlandês):nld_Latn|Húngaro:hun_Latn|Igbo:ibo_Latn|Iídiche:ydd_Hebr|Ilocano:ilo_Latn|Indonésio:ind_Latn|"
    "Inglês:eng_Latn|Iorubá:yor_Latn|Irlandês:gle_Latn|Islandês:isl_Latn|Italiano:ita_Latn|Japonês:jpn_Jpan|"
    "Javanês:jav_Latn|Jingpho (kachin):kac_Latn|Kamba:kam_Latn|Kanuri (alfabeto árabe):knc_Arab|Kanuri:knc_Latn|"
    "Khmer (cambojano):khm_Khmr|Kikongo:kon_Latn|Kikuyu:kik_Latn|Kimbundu:kmb_Latn|Kinyarwanda (Ruanda):kin_Latn|"
    "Kirundi (Burundi):run_Latn|Laosiano:lao_Laoo|Latgaliano:ltg_Latn|Letão:lvs_Latn|Liguriano:lij_Latn|Limburguês:lim_Latn|"
    "Lingala:lin_Latn|Lituano:lit_Latn|Lombardo:lmo_Latn|Luba-kasai:lua_Latn|Luganda:lug_Latn|Luo:luo_Latn|"
    "Luxemburguês:ltz_Latn|Macedônio:mkd_Cyrl|Magahi:mag_Deva|Maithili:mai_Deva|Malaiala:mal_Mlym|Malaio:zsm_Latn|"
    "Malgaxe:plt_Latn|Maltês:mlt_Latn|Maori:mri_Latn|Marata:mar_Deva|Meitei (manipuri):mni_Beng|Minangkabau:min_Latn|"
    "Mizo:lus_Latn|Mongol:khk_Cyrl|Mossi:mos_Latn|Nepalês:npi_Deva|Norueguês (bokmål):nob_Latn|Norueguês (nynorsk):nno_Latn|"
    "Nuer:nus_Latn|Nyanja (chichewa):nya_Latn|Occitano:oci_Latn|Oriá:ory_Orya|Oromo:gaz_Latn|Pangasinense:pag_Latn|"
    "Papiamento:pap_Latn|Pashto:pbt_Arab|Persa (farsi):pes_Arab|Polonês:pol_Latn|Português:por_Latn|Punjabi:pan_Guru|"
    "Quéchua (ayacucho):quy_Latn|Quirguiz:kir_Cyrl|Romeno:ron_Latn|Russo:rus_Cyrl|Samoano:smo_Latn|Sango:sag_Latn|"
    "Sânscrito:san_Deva|Santali:sat_Beng|Sardo:srd_Latn|Sérvio:srp_Cyrl|Shan:shn_Mymr|Shona:sna_Latn|Siciliano:scn_Latn|"
    "Silesiano:szl_Latn|Sindi:snd_Arab|Somali:som_Latn|Soto do norte:nso_Latn|Soto do sul:sot_Latn|Suaíli:swh_Latn|"
    "Suázi:ssw_Latn|Sueco:swe_Latn|Sundanês:sun_Latn|Tadjique:tgk_Cyrl|Tailandês:tha_Thai|"
    "Tamazight (Atlas central):tzm_Tfng|Tamasheq:taq_Latn|Tamasheq (tifinagh):taq_Tfng|Tâmil:tam_Taml|Tártaro:tat_Cyrl|"
    "Tártaro da Crimeia:crh_Latn|Tcheco:ces_Latn|Telugu:tel_Telu|Tibetano:bod_Tibt|Tigrínia:tir_Ethi|Tok pisin:tpi_Latn|"
    "Tsonga:tso_Latn|Tswana:tsn_Latn|Tumbuka:tum_Latn|Turco:tur_Latn|Turcomeno:tuk_Latn|Twi:twi_Latn|Akan:aka_Latn|"
    "Ucraniano:ukr_Cyrl|Uigur:uig_Arab|Umbundu:umb_Latn|Urdu:urd_Arab|Uzbeque:uzn_Latn|Vêneto:vec_Latn|Vietnamita:vie_Latn|"
    "Waray:war_Latn|Wolof:wol_Latn|Xhosa:xho_Latn|Zulu:zul_Latn")
# códigos curtos dos idiomas mais conhecidos: entram no nome do arquivo traduzido
_CURTOS = dict(x.split(":") for x in (
    "afr:af arb:ar bul:bg ben:bn cat:ca ces:cs cym:cy dan:da deu:de ell:el eng:en spa:es est:et pes:fa fin:fi fra:fr guj:gu "
    "heb:he hin:hi hrv:hr hun:hu ind:id ita:it jpn:ja kan:kn kor:ko lit:lt lvs:lv mkd:mk mal:ml mar:mr npi:ne nld:nl nob:no "
    "pan:pa pol:pl por:pt ron:ro rus:ru slk:sk slv:sl som:so als:sq swe:sv swh:sw tam:ta tel:te tha:th tgl:tl tur:tr ukr:uk "
    "urd:ur vie:vi eus:eu glg:gl isl:is gle:ga hye:hy kat:ka kaz:kk khm:km lao:lo mya:my sin:si amh:am srp:sr").split())


def _curto(codigo):
    lingua, escrita = codigo.split("_")
    if lingua == "zho":
        return "zh-cn" if escrita == "Hans" else "zh-tw"
    # línguas escritas em mais de um alfabeto levam o alfabeto no nome do arquivo
    return _CURTOS.get(lingua) or (lingua if _LISTA.count(f":{lingua}_") == 1 else codigo.lower())


IDIOMAS = {n: (_curto(c), c) for n, c in (x.split(":") for x in _LISTA.split("|"))}  # nome -> (código curto, código NLLB)
MAIS_USADOS = ["Português", "Inglês", "Espanhol", "Francês", "Alemão", "Italiano", "Japonês", "Chinês simplificado (mandarim)",
               "Coreano", "Russo", "Árabe", "Hindi"]
PASTA_MODELOS = Path.home() / ".conversor_md" / "modelos"
FRASES_POR_VEZ = 32       # quantas frases são traduzidas entre uma atualização da barra e outra
LIMITE_FRASE = 400        # caracteres; frases maiores são divididas em vírgulas ou ponto e vírgula
LIMITE_FRASE_CJK = 130    # o mesmo, para japonês e chinês, em que cada caractere vale por várias letras
CJK = r"\u3005-\u30ff\u3400-\u9fff\uf900-\ufaff"   # escrita japonesa e chinesa, que não usa espaço entre palavras

ARGOS, NLLB = "Argos: rápido e leve", "NLLB: lento, com mais idiomas"
LARGURA_BUSCA = 2         # alternativas comparadas por frase no Argos: 1 é mais rápido, 4 é um pouco mais cuidadoso

# Pacotes do Argos, no formato "origem_destino:versão". "pb" é o português do Brasil
URL_ARGOS = "https://argos-net.com/v1/translate-{par}-{versao}.argosmodel"
CATALOGO_ARGOS = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
PACOTES_ARGOS = dict(x.split(":") for x in (
    "sq_en:1.9 ar_en:1.0 az_en:1.5 eu_en:1.9 bn_en:1.9 bg_en:1.9 ca_en:1.7 zt_en:1.9 zh_en:1.9 cs_en:1.9.6 da_en:1.9 "
    "nl_en:1.8 en_sq:1.9 en_ar:1.0 en_az:1.5 en_eu:1.9 en_bn:1.9 en_bg:1.9 en_ca:1.9 en_zh:1.9 en_zt:1.9 en_cs:1.9.6 "
    "en_da:1.9 en_nl:1.8 en_eo:1.5 en_et:1.9 en_fi:1.9 en_fr:1.9 en_gl:1.9 en_de:1.3 en_el:1.9 en_he:1.5 en_hi:1.1 "
    "en_hu:1.9 en_id:1.9 en_ga:1.1 en_it:1.0 en_ja:1.1 en_ko:1.1 en_ky:1.4 en_lv:1.9 en_lt:1.9 en_ms:1.9 en_nb:1.9 "
    "en_fa:1.5 en_pl:1.9 en_pt:1.9 en_pb:1.9 en_ro:1.9 en_ru:1.9 en_sk:1.9 en_sl:1.9 en_es:1.0 en_sw:1.11 en_sv:1.5 "
    "en_tl:1.9 en_th:1.9 en_tr:1.5 en_uk:1.4 en_ur:1.9 en_vi:1.9 eo_en:1.5 et_en:1.9 fi_en:1.9 fr_en:1.9 gl_en:1.9 "
    "de_en:1.3 el_en:1.9 he_en:1.5 hi_en:1.1 hu_en:1.9 id_en:1.9 ga_en:1.1 it_en:1.0 ja_en:1.1 ko_en:1.1 ky_en:1.4 "
    "lv_en:1.9 lt_en:1.9 ms_en:1.9 nb_en:1.9 fa_en:1.5 pl_en:1.9 pb_en:1.9 pt_en:1.9 pt_es:1.0 ro_en:1.9 ru_en:1.9 "
    "sk_en:1.9 sl_en:1.9 es_en:1.9 es_pt:1.0 sw_en:1.11 sv_en:1.5 tl_en:1.9 th_en:1.9 tr_en:1.5 uk_en:1.9 ur_en:1.9 "
    "vi_en:1.9"
).split())
ARGOS_CODIGOS = dict(x.split(":") for x in (
    "Albanês:sq|Inglês:en|Árabe:ar|Azerbaijano:az|Basco:eu|Bengali:bn|Búlgaro:bg|Catalão:ca|"
    "Chinês tradicional (mandarim):zt|Chinês simplificado (mandarim):zh|Tcheco:cs|Dinamarquês:da|"
    "Holandês (neerlandês):nl|Esperanto:eo|Estoniano:et|Finlandês:fi|Francês:fr|Galego:gl|Alemão:de|Grego:el|"
    "Hebraico:he|Hindi:hi|Húngaro:hu|Indonésio:id|Irlandês:ga|Italiano:it|Japonês:ja|Coreano:ko|Quirguiz:ky|Letão:lv|"
    "Lituano:lt|Malaio:ms|Norueguês (bokmål):nb|Persa (farsi):fa|Polonês:pl|Português:pb|Romeno:ro|Russo:ru|"
    "Eslovaco:sk|Esloveno:sl|Espanhol:es|Suaíli:sw|Sueco:sv|Filipino (tagalo):tl|Tailandês:th|Turco:tr|Ucraniano:uk|"
    "Urdu:ur|Vietnamita:vi"
).split("|"))

MODELO_NLLB = {  # endereço (com a versão fixada) e arquivos: tamanho em bytes e SHA-256
    "pasta": "nllb-1.3B", "tamanho": "1,4 GB",
    "url": "https://huggingface.co/JustFrederik/nllb-200-distilled-1.3B-ct2-int8/resolve/30c36268408177b0fce2bfcfa205d877accd327d/",
    "arquivos": {
        "config.json": (159, ""), "shared_vocabulary.txt": (2568098, ""),
        "sentencepiece.bpe.model": (4852054, "14bb8dfb35c0ffdea7bc01e56cea38b9e3d5efcdcb9c251d6b40538e1aab555a"),
        "model.bin": (1381827087, "72d7533dc7a0e8f10f19a650d4e90faf9cbfa899db5411ad124bd5802bd91263")}}

# Termos técnicos que o modelo costuma errar. Acrescente os seus: "termo na origem": "como deve ficar"
GLOSSARIO = {
    ("Inglês", "Português"): {
        "random forests": "random forest", "random forest": "random forest",
        "support vector machines": "máquinas de vetores de suporte", "support vector machine": "máquina de vetores de suporte",
        "kernel density": "densidade de kernel", "land use and land cover": "uso e cobertura da terra",
    },
}

# O modelo mistura grafias de Portugal e do Brasil. Aqui tudo passa para a do Brasil.
RE_BRASIL = [(re.compile(r"\b" + a, re.I), b) for a, b in [
    # só palavras em que a grafia brasileira é única ("detectar", "infecção" e "aspecto" ficam como estão)
    (r"(proje|obje|corre|dire|sele|cole|prote|inje|subje)c(?=ç[ãõ]|t[oai]|tiv)", r"\1"),
    (r"(re|inter|trans)?ac(?=ç[ãõ]|tiv|tua[lçr])", r"\1a"), (r"act(?=(?:o|os|or|ores|riz)\b)", "at"),
    (r"(extra|fra|refra|tra|abstra)c(?=ç[ãõ])", r"\1"), (r"exact", "exat"), (r"óptim", "ótim"), (r"optimi", "otimi"),
    (r"adop(?=[tç])", "ado"), (r"baptis", "batis"), (r"arquitect", "arquitet"), (r"tractor", "trator"),
    (r"(hidro)?eléctric", r"\1elétric"), (r"electricidade", "eletricidade"), (r"electrónic", "eletrônic"),
    (r"factor(es)?\b", r"fator\1"), (r"facto(s?)\b", r"fato\1"), (r"contacto(s?)\b", r"contato\1"),
    (r"pormenores\b", "detalhes"), (r"pormenor\b", "detalhe"), (r"fiáve(is|l)\b", r"confiáve\1"), (r"ecrã", "tela"),
    (r"registo(s?)\b", r"registro\1"), (r"planeamento", "planejamento"), (r"controlo(s?)\b", r"controle\1"),
    (r"equipa(s?)\b", r"equipe\1"), (r"(socio)?(econ|agron|taxon|astron)ómic", r"\1\2ômic"), (r"fenómen", "fenômen"),
    (r"quilómetr", "quilômetr"), (r"amazónia", "amazônia")]]


class Cancelado(Exception):
    """O usuário clicou em Cancelar."""


def bibliotecas_faltando(bibliotecas):
    return [pip for nome, pip in bibliotecas.items() if importlib.util.find_spec(nome) is None]


# =====================================================================
# 2. PDF -> MARKDOWN
# =====================================================================
RE_IMAGEM = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def pdf_para_markdown(pdf, pasta_imagens=None):
    """Extrai o texto do PDF. Com pasta_imagens, salva também as figuras nela."""
    import pymupdf4llm
    opcoes = {}
    if pasta_imagens:
        pasta_imagens.mkdir(parents=True, exist_ok=True)
        opcoes = {"write_images": True, "image_path": pasta_imagens.as_posix()}
    texto = pymupdf4llm.to_markdown(str(pdf), **opcoes).strip()
    if pasta_imagens:
        # troca o endereço de cada figura por um relativo, para a pasta poder ser movida
        def relativo(m):
            nome = re.split(r"[\\/]", m.group(2).strip("<>"))[-1]
            seguro = re.sub(r"[^\w.-]", "_", nome)
            if nome != seguro and (pasta_imagens / nome).exists():
                (pasta_imagens / nome).replace(pasta_imagens / seguro)
            return f"![{m.group(1)}]({pasta_imagens.name}/{seguro})"
        texto = re.sub(r"!\[([^\]]*)\]\(([^)]*" + re.escape(pasta_imagens.name) + r"[^)]*?\.(?:png|jpe?g))\)",
                       relativo, texto)
        if not any(pasta_imagens.iterdir()):
            pasta_imagens.rmdir()
    return texto


def tem_texto(md):
    limpo = re.sub(r"\*\*==>.*?<==\*\*", "", RE_IMAGEM.sub("", md))
    return len(re.findall(r"[^\W\d_]", limpo)) >= 20


# =====================================================================
# 3. MARKDOWN -> PDF
# =====================================================================
def copiar_figuras(texto, origem, destino):
    """Copia as figuras citadas em um .md para a pasta de trabalho e corrige os links."""
    def copiar(m):
        figura = origem / unquote(m.group(2).strip("<>"))
        try:
            if not figura.is_file():
                return m.group(0)
        except OSError:
            return m.group(0)
        destino.mkdir(exist_ok=True)
        nome = re.sub(r"[^\w.-]", "_", figura.stem) + figura.suffix
        nome = f"{len(list(destino.iterdir())) + 1:02d}_{nome}"
        shutil.copy(figura, destino / nome)
        return f"![{m.group(1)}]({destino.name}/{nome})"
    return re.sub(r"!\[([^\]]*)\]\(([^)]*)\)", copiar, texto)


def markdown_para_pdf(md, destino, pasta_base, titulo=""):
    """Gera um PDF A4. pasta_base é onde estão as figuras citadas no Markdown."""
    import markdown
    import pymupdf
    pasta_base = Path(pasta_base)

    def conferir(m):  # sem a figura, mostra só a legenda em vez de um espaço quebrado
        try:
            return m.group(0) if (pasta_base / m.group(2)).is_file() else m.group(1)
        except OSError:
            return m.group(1)
    md = re.sub(r"!\[([^\]]*)\]\(([^)]*)\)", conferir, md)
    corpo = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
    # árabe, hebraico, persa e urdu são escritos da direita para a esquerda
    letras = re.findall(r"[^\W\d_]", md)
    direita = sum("\u0590" <= x <= "\u08ff" for x in letras) > len(letras) / 2
    historia = pymupdf.Story(html=f"<body{' dir=rtl' if direita else ''}>{corpo}</body>", user_css=CSS, archive=pymupdf.Archive(str(pasta_base)))
    pagina = pymupdf.paper_rect("a4")
    area = pagina + (50, 50, -50, -50)
    temporario = destino.with_name(destino.name + ".tmp")
    escritor = pymupdf.DocumentWriter(str(temporario))
    try:
        mais, vazias = 1, 0
        while mais:
            folha = escritor.begin_page(pagina)
            mais, ocupado = historia.place(area)
            historia.draw(folha)
            escritor.end_page()
            vazias = vazias + 1 if pymupdf.Rect(ocupado).is_empty else 0
            if vazias > 3:
                raise RuntimeError("um elemento do documento não cabe na página do PDF")
        escritor.close()
        with pymupdf.open(str(temporario), filetype="pdf") as doc:
            doc.set_metadata({"title": titulo, "creator": "Conversor e Tradutor"})
            doc.save(str(destino), garbage=3, deflate=True)
    finally:
        temporario.unlink(missing_ok=True)


# =====================================================================
# 4. TRADUÇÃO  -  traduz o texto e preserva a formatação do Markdown
# =====================================================================
RE_CERCA = re.compile(r"^\s*(```|~~~)")
RE_PREFIXO = re.compile(r"^(\s*(?:#{1,6}\s+|(?:>\s?)+|(?:[-*+]|\d+[.)])\s+)+)(.*)$")
RE_TABELA = re.compile(r"^\s*\|.*\|\s*$")
RE_FIXO = re.compile(r"^\s*(?:[-*_]\s*){3,}$|^\s*\|?[\s:|-]+\|?\s*$")
# trechos que não podem ser traduzidos: código, figuras, destino de links, endereços e tags
RE_PROTEGER = re.compile(r"`[^`]+`|!\[[^\]]*\]\([^)]*\)|(?<=\])\([^)\s]+\)|https?://[^\s)>、。，；）」" + CJK + r"]+|[\w.+-]+@[\w-]+\.[\w.]+|<[^<>]+>")


RE_REFERENCIAS = re.compile(r"(?:\d+\.?\s*)?(?:references|bibliography|works cited|literature cited|refer[êe]ncias(?: bibliogr[áa]ficas)?|"
                            r"bibliografia|referencias(?: bibliogr[áa]ficas)?|r[ée]f[ée]rences|literatur(?:verzeichnis)?|"
                            r"参考文献|引用文献|参考资料|참고\s?문헌|список литературы|литература|література|المراجع|kaynak(?:ça|lar)|"
                            r"daftar pustaka|tài liệu tham khảo|bibliografie|bibliografi|källor|literatuur)\s*:?$", re.I)


def emendar(linhas):
    """Junta as linhas de um parágrafo. Entre caracteres japoneses ou chineses não vai espaço."""
    return re.sub(rf"(?<=[{CJK}，。、；：])\n(?=[{CJK}])", "", "\n".join(linhas)).replace("\n", " ")


def fatiar(md):
    """Divide o Markdown em pedaços: ("fixo", texto) fica igual; ("texto", trecho) será traduzido."""
    pedacos, paragrafo, em_codigo, em_referencias = [], [], False, False
    if m := re.match(r"---\n.*?\n---\n", md, re.S):  # cabeçalho de dados (YAML) fica como está
        pedacos.append(("fixo", m.group(0)))
        md = md[m.end():]

    def fechar():
        if paragrafo:
            pedacos.extend([("fixo" if em_referencias else "texto", emendar(paragrafo)), ("fixo", "\n")])
            paragrafo.clear()

    for linha in md.splitlines():
        if RE_CERCA.match(linha):
            fechar()
            em_codigo = not em_codigo
            pedacos.append(("fixo", linha + "\n"))
        elif em_codigo or not linha.strip() or RE_FIXO.match(linha):
            fechar()
            pedacos.append(("fixo", linha + "\n"))
        elif RE_TABELA.match(linha):
            fechar()
            for celula in re.split(r"((?<!\\)\|)", linha):
                pedacos.append(("fixo" if celula == "|" or not celula.strip() else "texto", celula))
            pedacos.append(("fixo", "\n"))
        elif m := RE_PREFIXO.match(linha):
            fechar()
            pedacos.append(("fixo", m.group(1)))
            if m.group(1).lstrip().startswith("#"):
                em_referencias = bool(RE_REFERENCIAS.match(re.sub(r"[*_]", "", m.group(2)).strip()))
                pedacos.extend([("texto", m.group(2)), ("fixo", "\n")])
            else:  # as linhas seguintes continuam o item da lista
                paragrafo.append(m.group(2).strip())
        else:
            paragrafo.append(linha.strip())
            if linha.endswith("  "):  # dois espaços no fim: quebra de linha proposital
                fechar()
                pedacos[-1] = ("fixo", "  \n")
    fechar()
    return pedacos


RE_ABREVIADO = re.compile(r"(?:\b(?:et al|e\.g|i\.e|etc|vs|cf|approx|ca|Figs?|Tabs?|Eqs?|Refs?|Nos?|Vol|pp?|ed|eds|Dr|Dra|Prof|Mr|Mrs|Ms|St|"
                          r"Sr|Sra|Art|Inc|ex|séc|núm|pág|[A-Z])|\b\d{1,3})\.$")


def dividir_frases(texto):
    """O modelo traduz melhor uma frase por vez. Não corta em 'et al.', 'Fig. 3' ou 'J. Silva'."""
    frases = []
    # corta depois da pontuação final de cada escrita, se a próxima palavra não começar com minúscula
    corte_final = (r"(?<=[。！？｡])(?![」』）”’。！？])\s*|(?<=[.!?…।؟۔።။])\s+(?=[\"'“‘«(\[¿¡]*(?![a-zß-öø-ÿа-яα-ω])\w)")
    for parte in re.split(corte_final, texto.strip()):
        if frases and RE_ABREVIADO.search(frases[-1]):
            frases[-1] += " " + parte
        elif parte:
            frases.append(parte)
    saida = []
    for frase in frases:
        limite = LIMITE_FRASE_CJK if len(re.findall(f"[{CJK}]", frase)) > len(frase) / 3 else LIMITE_FRASE
        while len(frase) > limite:
            corte = max(frase.rfind(s, limite // 3, limite) + len(s) - 1 if s in frase[limite // 3:limite] else 0
                        for s in ("; ", ": ", ", ", "；", "，", "、", "؛ ", "، "))
            corte = corte + 1 if corte > 0 else frase.rfind(" ", 1, limite)
            corte = corte if corte > 0 else limite
            saida.append(frase[:corte].strip())
            frase = frase[corte:].strip()
        if frase:
            saida.append(frase)
    return saida


def tirar_enfase(texto):
    """Separa a ênfase do trecho todo ('**Título**') e retira a do meio da frase, que atrapalha o modelo."""
    marca = ""
    while m := re.fullmatch(r"(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1", texto):
        if m.group(1) in m.group(2):
            break
        marca, texto = marca + m.group(1), m.group(2)
    texto = re.sub(r"\*\*|(?<![\w*])\*(?=\w)|(?<=\w)\*(?![\w*])", "", texto)
    texto = re.sub(r"(?<!\w)_{1,2}(?=\S)([^_]+?)(?<=\S)_{1,2}(?!\w)", r"\1", texto)
    return marca, texto


def para_brasil(texto):
    for padrao, novo in RE_BRASIL:
        def trocar(m, novo=novo):
            saida = m.expand(novo)
            return saida[:1].upper() + saida[1:] if m.group(0)[:1].isupper() else saida
        texto = padrao.sub(trocar, texto)
    return texto


def ajustar_cjk(original, nova):
    """O modelo põe espaços e pontuação ocidental no japonês e no chinês. Aqui voltam ao padrão dessas línguas."""
    nova = re.sub(rf"(?<=[{CJK}])\s+(?=[{CJK}])", "", nova)
    nova = re.sub(rf"(?<=[{CJK}]),\s*", "、" if re.search("[\u3040-\u30ff]", nova) else "，", nova)
    nova = re.sub(rf"(?<=[{CJK}])\.$", "。", nova)
    if original.rstrip().endswith((".", "。")) and re.search(rf"[{CJK}]$", nova):
        nova += "。"
    return nova


def abrir_motor(pasta):
    """Abre um modelo no CTranslate2, o mesmo motor para o Argos e o NLLB."""
    try:
        import ctranslate2
    except (ImportError, OSError) as e:
        raise RuntimeError(f"o tradutor não abriu neste computador ({e}). No Windows, instale o "
                           "Microsoft Visual C++ Redistributable e tente de novo") from e
    nucleos = os.cpu_count() or 2
    paralelos = max(1, min(4, nucleos // 4))  # em computadores com mais núcleos, traduz blocos ao mesmo tempo
    opcoes = {"device": "cpu", "inter_threads": paralelos, "intra_threads": max(1, min(4, nucleos // paralelos))}
    if str(pasta).isascii():
        return ctranslate2.Translator(str(pasta), **opcoes)
    # no Windows, pastas com acento podem falhar: o Python lê os arquivos e entrega o conteúdo
    arquivos = {f.name: f.read_bytes() for f in Path(pasta).iterdir() if f.suffix in (".json", ".txt", ".bin")}
    return ctranslate2.Translator("modelo", files=arquivos, **opcoes)


class PacoteArgos:
    """Um pacote do Argos: traduz de um idioma para outro."""

    def __init__(self, pasta, par):
        self.motor = abrir_motor(pasta / "model")
        dados = json.loads((pasta / "metadata.json").read_text(encoding="utf-8"))
        self.prefixo = dados.get("target_prefix") or ""
        self.sp = None
        if (pasta / "sentencepiece.model").is_file():
            import sentencepiece
            self.sp = sentencepiece.SentencePieceProcessor(model_proto=(pasta / "sentencepiece.model").read_bytes())
        else:  # pacotes que separam as palavras com BPE
            from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer
            from subword_nmt.apply_bpe import BPE
            origem, destino = (c.replace("pb", "pt") for c in par.split("_"))
            self.separar, self.juntar = MosesTokenizer(origem), MosesDetokenizer(destino)
            self.normalizar = MosesPunctNormalizer(origem)
            with open(pasta / "bpe.model", encoding="utf-8") as f:
                self.bpe = BPE(f)

    def traduzir(self, frases):
        if self.sp:
            entrada = [self.sp.encode(f, out_type=str) for f in frases]
        else:
            entrada = [self.bpe.segment_tokens(self.separar.tokenize(self.normalizar.normalize(f))) for f in frases]
        saida = self.motor.translate_batch(entrada, target_prefix=[[self.prefixo]] * len(entrada) if self.prefixo else None,
                                           beam_size=LARGURA_BUSCA, max_batch_size=1024, batch_type="tokens", length_penalty=0.2,
                                           replace_unknowns=True, max_decoding_length=400, no_repeat_ngram_size=6)
        prontas = []
        for s in saida:
            pecas = s.hypotheses[0]
            if self.prefixo and pecas[:1] == [self.prefixo]:
                pecas = pecas[1:]
            prontas.append(self.sp.decode_pieces(pecas).replace("▁", " ").strip() if self.sp else
                           self.juntar.detokenize(" ".join(pecas).replace("@@ ", "").split(" ")).strip())
        return prontas


def rota_argos(origem, destino):
    """Pacotes necessários: um, quando existe o par direto, ou dois, passando pelo inglês."""
    def direto(a, b):
        for x in ("pb", "pt") if a == "pb" else (a,):
            for y in ("pb", "pt") if b == "pb" else (b,):
                if f"{x}_{y}" in PACOTES_ARGOS:
                    return [f"{x}_{y}"]
        return []
    a, b = ARGOS_CODIGOS[origem], ARGOS_CODIGOS[destino]
    return direto(a, b) or direto(a, "en") + direto("en", b)


class ModeloNLLB:
    """Modelo NLLB-200, da Meta."""

    def __init__(self, pasta):
        import sentencepiece
        self.motor = abrir_motor(pasta)
        self.sp = sentencepiece.SentencePieceProcessor(model_proto=(Path(pasta) / "sentencepiece.bpe.model").read_bytes())

    def traduzir(self, frases, origem, destino):
        entrada = [[origem, *self.sp.encode(f, out_type=str), "</s>"] for f in frases]
        saida = self.motor.translate_batch(entrada, target_prefix=[[destino]] * len(entrada), beam_size=2,
                                           max_batch_size=1024, batch_type="tokens", max_decoding_length=512,
                                           no_repeat_ngram_size=6)
        return [self.sp.decode([t for t in s.hypotheses[0] if t not in (destino, "</s>")]).strip() for s in saida]


class Tradutor:
    """motor: função que recebe (frases, origem, destino) e devolve as frases traduzidas."""

    def __init__(self, motor, origem, destino, cancelar=None, glossario=None):
        self.glossario = {k.lower(): v for k, v in (glossario or {}).items()}
        termos = sorted(self.glossario, key=len, reverse=True)
        self.re_termos = re.compile(r"\b(?:" + "|".join(map(re.escape, termos)) + r")\b", re.I) if termos else None
        self.motor, self.origem, self.destino = motor, origem, destino
        self.cancelar = cancelar or threading.Event()
        self.sem_espaco = destino[:3] in ("jpn", "zho", "yue")

    def _frases(self, frases, progresso):
        """Traduz em grupos. As mais curtas vão juntas, o que acelera o trabalho."""
        saida, ordem = [""] * len(frases), sorted(range(len(frases)), key=lambda i: len(frases[i]))
        total, feito = sum(map(len, frases)) or 1, 0
        for k in range(0, len(ordem), FRASES_POR_VEZ):
            if self.cancelar.is_set():
                raise Cancelado
            grupo = ordem[k:k + FRASES_POR_VEZ]
            for i, t in zip(grupo, self.motor([frases[i] for i in grupo], self.origem, self.destino)):
                # resposta vazia ou absurda (o modelo se perdeu): mantém o original
                folga = 12 if re.search(f"[{CJK}]", frases[i]) else 5
                saida[i] = t if t and len(t) < folga * len(frases[i]) + 40 else frases[i]
                if self.sem_espaco:
                    saida[i] = ajustar_cjk(frases[i], saida[i])
                elif saida[i] != frases[i]:
                    saida[i] = saida[i].replace("。", ".").replace("、", ", ").replace("，", ", ")
                if self.destino == "por_Latn" and saida[i] != frases[i]:
                    saida[i] = para_brasil(saida[i])
                feito += len(frases[i])
            progresso(feito / total)
        return saida

    def trechos(self, textos, progresso=lambda f: None):
        frases, fichas = [], []
        for texto in textos:
            limpo = re.sub(r"^(?:<br\s*/?>\s*)+|(?:\s*<br\s*/?>)+$", "", texto.strip())  # sobras das tabelas
            marca, limpo = tirar_enfase(limpo)
            itens = []
            limpo = re.sub(r"</?u>", "", limpo)
            limpo = RE_PROTEGER.sub(lambda m: itens.append(m.group(0)) or f" XZ{len(itens) - 1} ", limpo)
            limpo = re.sub(r"\s+([,.;:!?)])", r"\1", re.sub(r"\s+", " ", limpo)).strip()
            # TÍTULOS EM MAIÚSCULAS confundem o modelo: traduz em minúsculas e devolve em maiúsculas
            letras = re.sub(r"XZ\d+|[\W\d_]", "", limpo)
            maiusculas = len(letras) > 5 and all(x.isupper() for x in letras)
            if self.re_termos:
                def termo(m, itens=itens, maiusculas=maiusculas):
                    novo = self.glossario[m.group(0).lower()]
                    itens.append(novo.upper() if maiusculas else novo)
                    return f"XZ{len(itens) - 1}"
                limpo = self.re_termos.sub(termo, limpo)
            if maiusculas:
                limpo = re.sub(r"xz(\d+)", r"XZ\1", limpo.lower())
                limpo = re.sub(r"[^\W\d_]", lambda m: m.group(0).upper(), limpo, count=1)
            partes = dividir_frases(limpo)
            fichas.append((texto, marca, itens, maiusculas, len(frases), len(partes)))
            frases += partes
        prontas, saida = self._frases(frases, progresso), []
        for texto, marca, itens, maiusculas, ini, n in fichas:
            novas = []
            for original, nova in zip(frases[ini:ini + n], prontas[ini:ini + n]):
                if sorted(re.findall(r"XZ\d+", original)) != sorted(re.findall(r"XZ\d+", nova)):
                    nova = self._em_partes(original)  # o modelo perdeu um link ou código
                novas.append(nova.upper() if maiusculas else nova)
            novo = ("" if self.sem_espaco else " ").join(novas)
            # links: "[texto](url)" precisa ficar colado
            novo = re.sub(r"\]\s+XZ(\d+)", lambda m: "]" + (" " if not itens[int(m.group(1))].startswith("(") else "")
                          + m.group(0).split()[-1], novo)
            novo = re.sub(r"XZ(\d+)", lambda m: itens[int(m.group(1))], novo)
            novo = novo.strip()
            if self.re_termos and texto.lstrip("*_ ")[:1].isupper() and re.match(r"[^\W\d_]+ ", novo):
                novo = novo[0].upper() + novo[1:]  # quando um termo do glossário passa para o começo
            saida.append(marca + novo + marca[::-1])
        return saida

    def _em_partes(self, frase):
        pedacos = re.split(r"(XZ\d+)", frase)
        alvos = [i for i, x in enumerate(pedacos) if i % 2 == 0 and re.search(r"[^\W\d_]", x)]
        if alvos:
            for i, t in zip(alvos, self.motor([pedacos[i].strip() for i in alvos], self.origem, self.destino)):
                pedacos[i] = f" {t} "
        return re.sub(r"\s+([,.;:!?)])", r"\1", re.sub(r"\s+", " ", "".join(pedacos))).strip()

    def markdown(self, md, progresso=lambda f: None):
        pedacos = fatiar(md)
        alvos = [i for i, (tipo, t) in enumerate(pedacos)
                 if tipo == "texto" and re.search(rf"[^\W\d_]{{2}}|[{CJK}]", RE_PROTEGER.sub("", t))]
        textos = [t for _, t in pedacos]
        originais = [textos[i] for i in alvos]
        for i, original, novo in zip(alvos, originais, self.trechos(originais, progresso)):
            antes = original[:len(original) - len(original.lstrip())]
            depois = original[len(original.rstrip()):]
            textos[i] = antes + novo + depois
        return "".join(textos).strip()


# ---------- download do modelo ----------
def _sha256(caminho, cancelar):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while bloco := f.read(1 << 22):
            if cancelar.is_set():
                raise Cancelado
            h.update(bloco)
    return h.hexdigest()


def modelo_pronto(modelo, base=None):
    pasta = (base or PASTA_MODELOS) / modelo["pasta"]
    return all((pasta / n).is_file() and (pasta / n).stat().st_size == t for n, (t, _) in modelo["arquivos"].items())


def _contexto():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def baixar(url, parcial, cancelar, andamento, tamanho=None):
    """Baixa para o arquivo parcial. Se a internet cair ou o usuário cancelar, continua de onde parou na próxima vez.

    Sem tamanho informado, usa o que o site declarar. andamento(bytes baixados, total)."""
    falhas, contexto = 0, _contexto()
    while True:
        tem = parcial.stat().st_size if parcial.exists() else 0
        if tamanho and tem >= tamanho:
            return
        pedido = urllib.request.Request(url, headers={"User-Agent": "TradutorMD/3.0 (ArgosTranslate models)"})
        if tem:
            pedido.add_header("Range", f"bytes={tem}-")
        try:
            with urllib.request.urlopen(pedido, timeout=30, context=contexto) as resposta:
                continua = bool(tem) and resposta.status == 206
                tem = tem if continua else 0
                declarado = resposta.headers.get("Content-Length")
                total = tamanho or (tem + int(declarado) if declarado else None)
                with open(parcial, "ab" if continua else "wb") as f:
                    while bloco := resposta.read(1 << 18):
                        if cancelar.is_set():
                            raise Cancelado
                        f.write(bloco)
                        tem += len(bloco)
                        falhas = 0
                        andamento(tem, total)
            if total and tem < total:
                raise OSError("a conexão foi interrompida")
            return
        except urllib.error.HTTPError as e:
            if e.code == 416 and tem:  # o arquivo parcial já estava completo ou não serve mais
                if not tamanho:
                    return
                parcial.unlink()
            elif e.code in (403, 404, 410):
                raise
            falhas, erro = falhas + 1, e
        except OSError as e:  # inclui falhas de rede e de certificado
            falhas, erro = falhas + 1, e
        if falhas >= 4:
            raise RuntimeError(f"não consegui baixar o tradutor ({getattr(erro, 'reason', erro)}). "
                               "Confira a internet e clique em Traduzir para continuar") from erro
        if cancelar.wait(3 * falhas):
            raise Cancelado


def baixar_modelo(modelo, avisar, cancelar, base=None):
    """Baixa o que falta do modelo NLLB."""
    pasta = (base or PASTA_MODELOS) / modelo["pasta"]
    pasta.mkdir(parents=True, exist_ok=True)
    total = sum(t for t, _ in modelo["arquivos"].values())
    falta = sum(t for n, (t, _) in modelo["arquivos"].items() if not (pasta / n).is_file())
    if shutil.disk_usage(pasta).free < falta + 200_000_000:
        raise RuntimeError(f"falta espaço em disco para o modelo de tradução ({modelo['tamanho']})")
    feito = 0
    for nome, (tamanho, sha) in modelo["arquivos"].items():
        final, parcial = pasta / nome, pasta / (nome + ".parcial")
        if not (final.is_file() and final.stat().st_size == tamanho):
            baixar(modelo["url"] + nome, parcial, cancelar, tamanho=tamanho, andamento=lambda tem, _, feito=feito: avisar(
                f"Baixando o NLLB: {(feito + tem) / total:.0%} de {modelo['tamanho']} (só na primeira vez)", (feito + tem) / total))
            if parcial.stat().st_size != tamanho or (sha and _sha256(parcial, cancelar) != sha):
                parcial.unlink()
                raise RuntimeError("o modelo de tradução veio com defeito. Clique em Traduzir para baixar de novo")
            parcial.replace(final)
        feito += tamanho
    return pasta


def pacote_pronto(par, base=None):
    pasta = (base or PASTA_MODELOS) / "argos" / par
    return (pasta / "metadata.json").is_file()


def baixar_pacote(par, avisar, cancelar, base=None):
    """Baixa e instala um pacote do Argos. Guarda só o necessário para traduzir."""
    pasta = (base or PASTA_MODELOS) / "argos" / par
    if pacote_pronto(par, base):
        return pasta
    pasta.parent.mkdir(parents=True, exist_ok=True)
    parcial = pasta.with_name(par + ".parcial")
    rotulo = f"Baixando o pacote {par.replace('_', ' → ')}"

    def andamento(tem, total):
        avisar(f"{rotulo}: {tem / total:.0%} de {total / 1e6:.0f} MB (só na primeira vez)" if total else
               f"{rotulo}: {tem / 1e6:.0f} MB", tem / total if total else 0)
    url = URL_ARGOS.format(par=par, versao=PACOTES_ARGOS[par].replace(".", "_"))
    try:
        baixar(url, parcial, cancelar, andamento)
    except urllib.error.HTTPError:  # o pacote mudou de versão: procura o endereço novo no catálogo
        parcial.unlink(missing_ok=True)
        try:
            with urllib.request.urlopen(CATALOGO_ARGOS, timeout=30, context=_contexto()) as resposta:
                achado = next(x for x in json.load(resposta) if f"{x['from_code']}_{x['to_code']}" == par)
            baixar(next(u for u in achado["links"] if u.startswith("https://")), parcial, cancelar, andamento)
        except (OSError, ValueError, StopIteration) as e:
            raise RuntimeError(f"o pacote do Argos não está disponível agora ({e})") from e
    avisar("Instalando o pacote")
    provisoria = pasta.with_name(par + ".instalando")
    shutil.rmtree(provisoria, ignore_errors=True)
    (provisoria / "model").mkdir(parents=True)
    try:
        with zipfile.ZipFile(parcial) as z:
            for nome in z.namelist():
                partes = nome.split("/")[1:]  # tudo fica dentro de uma pasta com o nome do pacote
                if len(partes) == 1 and partes[0] in ("metadata.json", "sentencepiece.model", "bpe.model"):
                    alvo = provisoria / partes[0]
                elif len(partes) == 2 and partes[0] == "model" and re.fullmatch(r"[\w.-]+", partes[1]):
                    alvo = provisoria / "model" / partes[1]
                else:
                    continue  # leitura de frases do Stanza e outros arquivos que este programa não usa
                with z.open(nome) as de, open(alvo, "wb") as para:
                    shutil.copyfileobj(de, para)
        if not ((provisoria / "metadata.json").is_file() and (provisoria / "model" / "model.bin").is_file()):
            raise zipfile.BadZipFile
    except (zipfile.BadZipFile, EOFError, zlib.error) as e:
        shutil.rmtree(provisoria, ignore_errors=True)
        parcial.unlink(missing_ok=True)
        raise RuntimeError("o pacote veio com defeito. Clique em Traduzir para baixar de novo") from e
    shutil.rmtree(pasta, ignore_errors=True)
    provisoria.replace(pasta)
    parcial.unlink(missing_ok=True)
    return pasta


# =====================================================================
# 5. PROCESSO DE UM ARQUIVO
# =====================================================================
def nome_livre(saida, base, sufixos):
    """Nunca sobrescreve: se algum arquivo já existir, usa base_1, base_2..."""
    n, nome = 0, base
    while any((saida / (nome + s)).exists() for s in sufixos):
        n += 1
        nome = f"{base}_{n}"
    return nome


class Documento:
    """O texto de um arquivo, em Markdown, com as figuras. As figuras ficam em uma pasta temporária."""

    def __init__(self, arquivo, trabalho, figuras=True):
        self.arquivo, self.trabalho = arquivo, Path(trabalho)
        self.de_pdf = arquivo.suffix.lower() == ".pdf"
        self.base_img = re.sub(r"[^\w.-]", "_", arquivo.stem) + "_imagens"
        if self.de_pdf:
            self.texto = pdf_para_markdown(arquivo, self.trabalho / self.base_img if figuras else None)
            if not figuras:  # tira os avisos de figura omitida
                self.texto = re.sub(r"\*\*==>.*?<==\*\*[ \t]*\n?", "", self.texto)
            if not tem_texto(self.texto):
                raise RuntimeError("sem texto legível. O PDF parece escaneado e precisa de OCR")
        else:
            self.texto = arquivo.read_text(encoding="utf-8-sig", errors="replace")
            if not self.texto.strip():
                raise RuntimeError("o arquivo está vazio")

    def salvar_texto(self, base):
        """Salva em Markdown (ou .txt, se o original for .txt), na pasta do original."""
        pasta, texto = self.arquivo.parent, self.texto
        extensao = ".md" if self.de_pdf else self.arquivo.suffix
        nome = nome_livre(pasta, base, [extensao])
        if (self.trabalho / self.base_img).is_dir():
            nova = nome_livre(pasta, re.sub(r"[^\w.-]", "_", nome) + "_imagens", [""])
            shutil.copytree(self.trabalho / self.base_img, pasta / nova)
            texto = texto.replace(f"]({self.base_img}/", f"]({nova}/")
        destino = pasta / (nome + extensao)
        destino.write_text(texto + "\n", encoding="utf-8")
        return destino

    def salvar_pdf(self, base):
        texto = re.sub(r"\A---\n.*?\n---\n", "", self.texto, flags=re.S)  # dados do cabeçalho não fazem parte do texto
        if not self.de_pdf:
            texto = copiar_figuras(texto, self.arquivo.parent, self.trabalho / self.base_img)
        destino = self.arquivo.parent / (nome_livre(self.arquivo.parent, base, [".pdf"]) + ".pdf")
        markdown_para_pdf(texto, destino, self.trabalho, base)
        return destino


def converter(arquivo, figuras, avisar, cancelar):
    """Converte para o outro formato, pela extensão do arquivo. Devolve o arquivo criado."""
    with tempfile.TemporaryDirectory() as tmp:
        avisar("Lendo o PDF" if arquivo.suffix.lower() == ".pdf" else "Gerando o PDF")
        doc = Documento(arquivo, tmp, figuras)
        if cancelar.is_set():
            raise Cancelado
        return doc.salvar_texto(arquivo.stem) if doc.de_pdf else doc.salvar_pdf(arquivo.stem)


def traduzir_arquivo(arquivo, origem, destino, em_pdf, avisar, cancelar, abrir_modelo):
    """origem e destino: nomes que estão em IDIOMAS. abrir_modelo() devolve a função que traduz. Devolve o arquivo criado."""
    with tempfile.TemporaryDirectory() as tmp:
        avisar("Lendo o arquivo")
        doc = Documento(arquivo, tmp)
        if not re.search(r"[^\W\d_]", doc.texto):
            raise RuntimeError("o arquivo não tem texto para traduzir")
        if cancelar.is_set():
            raise Cancelado
        motor = abrir_modelo()
        etapa = f"Traduzindo de {origem.lower()} para {destino.lower()}"
        avisar(etapa)
        tradutor = Tradutor(motor, IDIOMAS[origem][1], IDIOMAS[destino][1], cancelar, GLOSSARIO.get((origem, destino)))
        doc.texto = tradutor.markdown(doc.texto, lambda f: avisar(f"{etapa}: {f:.0%}", f))
        base = f"{arquivo.stem}_{IDIOMAS[destino][0]}"
        if not em_pdf:
            return doc.salvar_texto(base)
        avisar("Gerando o PDF", 1)
        return doc.salvar_pdf(base)


# =====================================================================
# 6. JANELA
# =====================================================================
def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


class SeletorIdioma(ttk.Button):
    """Botão que abre a lista de idiomas com um campo de busca."""

    def __init__(self, pai, var, disponiveis, largura):
        super().__init__(pai, textvariable=var, width=largura, command=self.abrir)
        self.var, self.janela, self.disponiveis = var, None, disponiveis

    def abrir(self):
        if self.janela and self.janela.winfo_exists():
            return self.janela.lift()
        idiomas = self.disponiveis()
        self.nomes = [n for n in MAIS_USADOS if n in idiomas] + sorted((n for n in idiomas if n not in MAIS_USADOS), key=sem_acento)
        j = self.janela = tk.Toplevel(self)
        j.title("Escolha o idioma")
        j.transient(self.winfo_toplevel())
        j.geometry(f"+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height()}")
        quadro = ttk.Frame(j, padding=10)
        quadro.pack(fill="both", expand=True)
        ttk.Label(quadro, text=f"Digite para buscar entre os {len(self.nomes)} idiomas:").pack(anchor="w")
        self.busca = tk.StringVar()
        campo = ttk.Entry(quadro, textvariable=self.busca, width=44)
        campo.pack(fill="x", pady=(4, 8))
        rolagem = ttk.Scrollbar(quadro)
        self.lb = tk.Listbox(quadro, height=14, activestyle="none", exportselection=False, yscrollcommand=rolagem.set,
                             selectbackground="#0b6b55", selectforeground="white")
        rolagem.configure(command=self.lb.yview)
        rolagem.pack(side="right", fill="y")
        self.lb.pack(side="left", fill="both", expand=True)
        self.busca.trace_add("write", lambda *_: self.filtrar())
        self.lb.bind("<ButtonRelease-1>", lambda _: self.escolher())
        for w in (campo, self.lb):
            w.bind("<Return>", lambda _: self.escolher())
        campo.bind("<Down>", lambda _: self.mover(1))
        campo.bind("<Up>", lambda _: self.mover(-1))
        j.bind("<Escape>", lambda _: j.destroy())
        self.filtrar()
        campo.focus_set()

    def filtrar(self):
        q = sem_acento(self.busca.get()).split()
        self.lb.delete(0, "end")
        for n in self.nomes:
            if all(p in sem_acento(n) for p in q):
                self.lb.insert("end", n)
        itens = self.lb.get(0, "end")
        self.marcar(itens.index(self.var.get()) if self.var.get() in itens and not q else 0)

    def marcar(self, i):
        self.lb.selection_clear(0, "end")
        self.lb.selection_set(i)
        if i < 12:
            self.lb.yview(0)
        else:
            self.lb.see(i)

    def mover(self, passo):
        atual = self.lb.curselection()
        if atual:
            self.marcar(max(0, min(self.lb.size() - 1, atual[0] + passo)))
        return "break"

    def escolher(self):
        if self.lb.curselection():
            self.var.set(self.lb.get(self.lb.curselection()[0]))
            self.janela.destroy()


class Aba(ttk.Frame):
    """O que as duas abas têm em comum: lista de arquivos, progresso, cancelamento e instalação das bibliotecas."""
    BOTAO = ""

    def __init__(self, app):
        super().__init__(app.abas, padding=16)
        self.app, self.px = app, app.px
        self.arquivos = {}            # id da linha -> caminho
        self.fila = queue.Queue()     # a outra thread só fala com a janela por aqui
        self.cancelar = threading.Event()
        self.ultima_pasta = None
        self.ocupado = False
        self.controles = []
        self.v_dica = tk.StringVar(value="Clique em “Adicionar arquivos” para começar.")
        self.v_status = tk.StringVar(value="O resultado é salvo na mesma pasta do arquivo original.")
        self.montar_opcoes()
        self._montar_lista()
        self._ativar_arraste()
        self.after(100, self._ler_fila)

    # ---------- cada aba define ----------
    def montar_opcoes(self):
        raise NotImplementedError

    def extensoes(self):
        raise NotImplementedError

    def preparar(self):
        """Confere as escolhas. Devolve a função que processa um arquivo, ou None se faltar algo."""
        raise NotImplementedError

    def bibliotecas(self):
        raise NotImplementedError

    def ao_travar(self):
        pass

    # ---------- parte comum ----------
    def _montar_lista(self):
        # o rodapé vem antes da lista para nunca sumir quando a janela diminui
        rodape = ttk.Frame(self)
        rodape.pack(side="bottom", fill="x", pady=(12, 0))
        self.b_iniciar = ttk.Button(rodape, text=self.BOTAO, style="Forte.TButton", command=self.iniciar)
        self.b_iniciar.pack(side="right")
        self.b_cancelar = ttk.Button(rodape, text="Cancelar", command=self.pedir_cancelamento, state="disabled")
        self.b_cancelar.pack(side="right", padx=8)
        self.b_abrir = ttk.Button(rodape, text="Abrir pasta do resultado", command=self.abrir_pasta, state="disabled")
        self.b_abrir.pack(side="left")
        ttk.Label(self, textvariable=self.v_status, wraplength=int(830 * self.px)).pack(side="bottom", anchor="w", pady=(4, 0))
        self.barra = ttk.Progressbar(self, mode="determinate")
        self.barra.pack(side="bottom", fill="x", pady=(10, 0))

        botoes = ttk.Frame(self)
        botoes.pack(fill="x", pady=(0, 8))
        for texto, acao, lado in (("Adicionar arquivos…", self.escolher, "left"), ("Limpar lista", self.limpar, "right")):
            b = ttk.Button(botoes, text=texto, command=acao)
            b.pack(side=lado)
            self.controles.append(b)
        ttk.Label(botoes, textvariable=self.v_dica, foreground="#666666").pack(side="left", padx=12)
        quadro = ttk.Frame(self)
        quadro.pack(fill="both", expand=True)
        self.lista = ttk.Treeview(quadro, columns=("arquivo", "situacao"), show="headings", height=5)
        for coluna, texto, largura in (("arquivo", "Arquivo", 369), ("situacao", "Situação", 440)):
            self.lista.heading(coluna, text=texto, anchor="w")
            self.lista.column(coluna, width=int(largura * self.px))
        rolagem = ttk.Scrollbar(quadro, command=self.lista.yview)
        self.lista.configure(yscrollcommand=rolagem.set)
        rolagem.pack(side="right", fill="y")
        self.lista.pack(side="left", fill="both", expand=True)
        self.lista.tag_configure("ok", foreground="#0b6b55")
        self.lista.tag_configure("erro", foreground="#a8291c")
        self.lista.bind("<Delete>", lambda _: self.remover())
        self.lista.bind("<<TreeviewSelect>>", lambda _: self._mostrar_situacao())

    # ---------- arrastar e soltar (opcional: sem a biblioteca, o botão continua funcionando) ----------
    def _ativar_arraste(self):
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            TkinterDnD._require(self.app)
            for area in (self, self.lista):
                area.drop_target_register(DND_FILES)
                area.dnd_bind("<<Drop>>", self._soltou)
            self.v_dica.set("ou arraste os arquivos para esta janela.")
        except Exception:  # noqa: BLE001
            pass

    def _soltou(self, evento):
        if not self.ocupado:
            self.adicionar(self.tk.splitlist(evento.data))

    # ---------- lista de arquivos ----------
    def escolher(self):
        self.adicionar(filedialog.askopenfilenames(title="Escolha os arquivos", filetypes=[
            ("Arquivos aceitos", " ".join("*" + e for e in self.extensoes()))]) or [])

    def adicionar(self, caminhos):
        caminhos = [Path(c).resolve() for c in caminhos]
        if not caminhos:
            return
        self.ao_adicionar(caminhos)
        validos = [p for p in caminhos if p.is_file() and p.suffix.lower() in self.extensoes()]
        for p in validos:
            if p not in self.arquivos.values():
                self.arquivos[self.lista.insert("", "end", values=(p.name, "Na fila"))] = p
        recusados = len(caminhos) - len(validos)
        self.v_status.set(f"{len(self.arquivos)} arquivo(s) na lista."
                          + (f" {recusados} ignorado(s): use arquivos {', '.join(self.extensoes())}." if recusados else ""))

    def ao_adicionar(self, caminhos):
        pass

    def remover(self):
        if not self.ocupado:
            for i in self.lista.selection():
                self.lista.delete(i)
                del self.arquivos[i]

    def limpar(self):
        self.lista.delete(*self.lista.get_children())
        self.arquivos.clear()

    def _mostrar_situacao(self):
        """Mostra por inteiro, embaixo da lista, a situação que não coube na coluna."""
        s = self.lista.selection()
        if len(s) == 1 and not self.ocupado:
            self.v_status.set(self.lista.item(s[0])["values"][1])

    def abrir_pasta(self):
        pasta = str(self.ultima_pasta)
        if sys.platform == "win32":
            os.startfile(pasta)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", pasta])

    # ---------- execução ----------
    def _travar(self, ocupado):
        self.ocupado = ocupado
        for c in [*self.controles, self.b_iniciar]:
            c.state(["disabled"] if ocupado else ["!disabled"])
        self.b_cancelar.state(["disabled"])
        self.ao_travar()

    def iniciar(self):
        if self.ocupado:
            return
        if not self.arquivos:
            return messagebox.showwarning("Atenção", "Adicione pelo menos um arquivo.")
        if self.app.trabalhando():
            return messagebox.showwarning("Atenção", "A outra aba ainda está trabalhando. Espere terminar.")
        processar = self.preparar()
        if not processar:
            return
        faltam = bibliotecas_faltando(self.bibliotecas())
        if faltam:
            return self._oferecer_instalacao(faltam)
        itens = list(self.arquivos.items())
        self.cancelar.clear()
        self._travar(True)
        self.b_cancelar.state(["!disabled"])
        self.barra.configure(mode="determinate", maximum=len(itens), value=0)
        for i, p in itens:
            self.lista.item(i, values=(p.name, "Na fila"), tags=())
        threading.Thread(target=self._trabalhar, args=(itens, processar), daemon=True).start()

    def _trabalhar(self, itens, processar):
        certos = falhas = 0
        for n, (ident, arquivo) in enumerate(itens):
            if self.cancelar.is_set():
                self.fila.put(("linha", ident, "Cancelado", ""))
                continue
            self.fila.put(("status", f"Arquivo {n + 1} de {len(itens)}: {arquivo.name}"))

            def avisar(texto, fracao=0.0, ident=ident, n=n):
                self.fila.put(("linha", ident, texto, ""))
                self.fila.put(("barra", n + fracao * 0.95))
            try:
                criado = processar(arquivo, avisar)
                self.fila.put(("linha", ident, f"Pronto: {criado.name}", "ok"))
                self.ultima_pasta = criado.parent
                certos += 1
            except Cancelado:
                self.fila.put(("linha", ident, "Cancelado", ""))
            except Exception as e:  # noqa: BLE001  um arquivo com problema não para os outros
                self.fila.put(("linha", ident, f"Falhou: {e or type(e).__name__}", "erro"))
                falhas += 1
            self.fila.put(("barra", n + 1))
        self.fila.put(("fim", certos, falhas, len(itens)))

    def pedir_cancelamento(self):
        self.cancelar.set()
        self.b_cancelar.state(["disabled"])
        self.v_status.set("Cancelando. A etapa atual ainda precisa terminar.")

    def _ler_fila(self):
        try:
            while True:
                tipo, *x = self.fila.get_nowait()
                if tipo == "linha":
                    self.lista.item(x[0], values=(self.arquivos[x[0]].name, x[1]), tags=(x[2],) if x[2] else ())
                    self.lista.see(x[0])
                elif tipo == "barra":
                    self.barra.configure(value=x[0])
                elif tipo == "status" and not self.cancelar.is_set():
                    self.v_status.set(x[0])
                elif tipo == "fim":
                    self._terminou(*x)
                elif tipo == "instalado":
                    self._fim_instalacao(*x)
        except queue.Empty:
            pass
        self.after(100, self._ler_fila)

    def _terminou(self, certos, falhas, total):
        self._travar(False)
        if self.ultima_pasta:
            self.b_abrir.state(["!disabled"])
        resumo = f"{certos} de {total} arquivo(s) prontos" + (f", {falhas} com falha. Clique na linha para ler o motivo" if falhas else "") + "."
        self.v_status.set(("Cancelado. " if self.cancelar.is_set() else "Concluído. ") + resumo)

    # ---------- instalação das bibliotecas ----------
    @staticmethod
    def _python():
        exe = Path(sys.executable)
        return str(exe.with_name("python.exe")) if exe.name.lower() == "pythonw.exe" else str(exe)

    def _oferecer_instalacao(self, faltam):
        if not messagebox.askyesno("Bibliotecas necessárias", "Faltam estas bibliotecas:\n\n" + "\n".join(faltam)
                                   + "\n\nDeseja instalar agora? Precisa de internet."):
            return
        self._travar(True)
        self.barra.configure(mode="indeterminate")
        self.barra.start(10)
        self.v_status.set("Instalando as bibliotecas. Isso pode levar alguns minutos.")

        def instalar():
            detalhes = ""
            for extra in ([], ["--user"]):  # 2ª tentativa: só para o usuário atual
                try:
                    r = subprocess.run([self._python(), "-m", "pip", "install", *extra, *faltam, *OPCIONAIS], capture_output=True, text=True)
                    detalhes = (r.stdout + "\n" + r.stderr).strip()
                    if r.returncode == 0:
                        return self.fila.put(("instalado", True, ""))
                except OSError as e:
                    detalhes = str(e)
            self.fila.put(("instalado", False, detalhes))
        threading.Thread(target=instalar, daemon=True).start()

    def _fim_instalacao(self, ok, detalhes):
        self.barra.stop()
        self.barra.configure(mode="determinate", value=0)
        self._travar(False)
        importlib.invalidate_caches()
        if not ok:
            self.v_status.set("Falha ao instalar as bibliotecas.")
            messagebox.showerror("Erro na instalação", f"Não foi possível instalar.\n\nPython {sys.version.split()[0]}:\n"
                                 f"{sys.executable}\n\n" + "\n".join(detalhes.splitlines()[-10:]))
        elif bibliotecas_faltando(self.bibliotecas()):
            self.v_status.set("Bibliotecas instaladas. Feche e abra o programa de novo.")
            messagebox.showinfo("Instalado", "Bibliotecas instaladas. Feche e abra o programa de novo para usá-las.")
        else:
            self.v_status.set("Bibliotecas instaladas.")
            self.app.ativar_arraste()
            self.iniciar()


class AbaConverter(Aba):
    BOTAO = "Converter"

    def montar_opcoes(self):
        self.v_modo, self.v_figuras = tk.StringVar(value=PDF_MD), tk.BooleanVar(value=True)
        modos = ttk.LabelFrame(self, text="Converter", padding=10)
        modos.pack(fill="x", pady=(0, 12))
        for modo in EXTENSOES:
            b = ttk.Radiobutton(modos, text=modo, value=modo, variable=self.v_modo, command=self._mudou_modo)
            b.pack(side="left", padx=(0, 24))
            self.controles.append(b)
        self.c_figuras = ttk.Checkbutton(modos, text="Salvar também as figuras", variable=self.v_figuras)
        self.c_figuras.pack(side="right")

    def extensoes(self):
        return EXTENSOES[self.v_modo.get()]

    def bibliotecas(self):
        return LIB_DOCUMENTOS

    def preparar(self):
        figuras = self.v_figuras.get()
        return lambda arquivo, avisar: converter(arquivo, figuras, avisar, self.cancelar)

    def ao_adicionar(self, caminhos):
        outro = MD_PDF if self.v_modo.get() == PDF_MD else PDF_MD
        if not self.arquivos and all(p.suffix.lower() in EXTENSOES[outro] for p in caminhos):
            self.v_modo.set(outro)  # soltou só arquivos do outro tipo: muda o sentido sozinho
            self._mudou_modo()

    def _mudou_modo(self):
        """Troca o sentido da conversão e tira da lista o que não serve para ele."""
        for i, p in list(self.arquivos.items()):
            if p.suffix.lower() not in self.extensoes():
                self.lista.delete(i)
                del self.arquivos[i]
        self.ao_travar()

    def ao_travar(self):
        self.c_figuras.state(["!disabled"] if self.v_modo.get() == PDF_MD and not self.ocupado else ["disabled"])


class AbaTraduzir(Aba):
    BOTAO = "Traduzir"

    def montar_opcoes(self):
        self.v_origem, self.v_destino = tk.StringVar(value=ESCOLHER), tk.StringVar(value=ESCOLHER)
        self.v_motor, self.v_saida = tk.StringVar(value=ARGOS), tk.StringVar(value="Markdown")
        self.abertos = {}             # modelos já abertos, para não abrir de novo a cada arquivo
        idiomas = ttk.LabelFrame(self, text="Idiomas", padding=10)
        idiomas.pack(fill="x", pady=(0, 12))
        linha = ttk.Frame(idiomas)
        linha.pack(fill="x")
        ttk.Label(linha, text="Idioma original do arquivo").grid(row=0, column=0, sticky="w")
        ttk.Label(linha, text="Traduzir para").grid(row=0, column=2, sticky="w")
        de, para = (SeletorIdioma(linha, v, self.idiomas_disponiveis, 38) for v in (self.v_origem, self.v_destino))
        troca = ttk.Button(linha, text="⇄", width=3, command=self.inverter)
        for coluna, w in enumerate((de, troca, para)):
            w.grid(row=1, column=coluna, padx=(0, 10), pady=(4, 0))
        self.controles += [de, troca, para]
        baixo = ttk.Frame(idiomas)
        baixo.pack(fill="x", pady=(10, 0))
        ttk.Label(baixo, text="Tradutor").pack(side="left", padx=(0, 10))
        for motor, n in ((ARGOS, len(ARGOS_CODIGOS)), (NLLB, len(IDIOMAS))):
            b = ttk.Radiobutton(baixo, text=f"{motor} ({n})", value=motor, variable=self.v_motor, command=self._mudou_motor)
            b.pack(side="left", padx=(0, 18))
            self.controles.append(b)
        saida = ttk.Frame(idiomas)
        saida.pack(fill="x", pady=(10, 0))
        ttk.Label(saida, text="Entregar em").pack(side="left", padx=(0, 10))
        for formato in ("Markdown", "PDF"):
            b = ttk.Radiobutton(saida, text=formato, value=formato, variable=self.v_saida)
            b.pack(side="left", padx=(0, 18))
            self.controles.append(b)

    def extensoes(self):
        return EXTENSOES_TRADUCAO

    def bibliotecas(self):
        usa_pdf = self.v_saida.get() == "PDF" or any(p.suffix.lower() == ".pdf" for p in self.arquivos.values())
        return {**LIB_TRADUCAO, **(LIB_DOCUMENTOS if usa_pdf else {})}

    def preparar(self):
        origem, destino, motor = self.v_origem.get(), self.v_destino.get(), self.v_motor.get()
        if origem == ESCOLHER:
            return messagebox.showwarning("Atenção", "Escolha o idioma original do arquivo.")
        if destino == ESCOLHER:
            return messagebox.showwarning("Atenção", "Escolha para qual idioma você quer traduzir.")
        if origem == destino:
            return messagebox.showwarning("Atenção", "O idioma original e o da tradução são iguais. Escolha idiomas diferentes.")
        if motor == NLLB and not modelo_pronto(MODELO_NLLB) and not messagebox.askyesno(
                "Tradutor NLLB", "O programa vai baixar 1,4 GB, só na primeira vez, e a tradução é bem mais lenta que a do Argos.\n\n"
                "O modelo é gratuito para uso não comercial.\n\nDeseja continuar?"):
            return None
        em_pdf = self.v_saida.get() == "PDF"
        return lambda arquivo, avisar: traduzir_arquivo(arquivo, origem, destino, em_pdf, avisar, self.cancelar,
                                                        lambda: self._abrir_modelo(motor, origem, destino, avisar))

    def inverter(self):
        origem, destino = self.v_origem.get(), self.v_destino.get()
        self.v_origem.set(destino)
        self.v_destino.set(origem)

    def idiomas_disponiveis(self):
        return ARGOS_CODIGOS if self.v_motor.get() == ARGOS else IDIOMAS

    def _mudou_motor(self):
        for v in (self.v_origem, self.v_destino):
            if v.get() != ESCOLHER and v.get() not in self.idiomas_disponiveis():
                v.set(ESCOLHER)

    def _abrir_modelo(self, motor, origem, destino, avisar):
        """Baixa o que faltar e devolve a função que traduz. Os modelos ficam abertos para os próximos arquivos."""
        chaves = rota_argos(origem, destino) if motor == ARGOS else [NLLB]
        for antiga in [k for k in self.abertos if k not in chaves]:
            del self.abertos[antiga]  # libera a memória dos idiomas anteriores
        for k in chaves:
            if k not in self.abertos:
                pasta = baixar_pacote(k, avisar, self.cancelar) if motor == ARGOS else baixar_modelo(MODELO_NLLB, avisar, self.cancelar)
                avisar("Abrindo o tradutor")
                self.abertos[k] = PacoteArgos(pasta, k) if motor == ARGOS else ModeloNLLB(pasta)
        if motor == NLLB:
            return self.abertos[NLLB].traduzir
        pacotes = [self.abertos[k] for k in chaves]

        def traduzir(frases, _origem, _destino):
            for pacote in pacotes:
                frases = pacote.traduzir(frases)
            return frases
        return traduzir


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Conversor e Tradutor de Documentos")
        self.px = max(1.0, self.winfo_fpixels("1i") / 96)
        self.geometry(f"{int(900 * self.px)}x{int(620 * self.px)}")
        self.minsize(int(840 * self.px), int(540 * self.px))
        estilo = ttk.Style()
        if "vista" not in estilo.theme_names() and sys.platform != "darwin":
            estilo.theme_use("clam")
            estilo.configure("Horizontal.TProgressbar", background="#0b6b55", troughcolor="#e2e8e5")
        estilo.configure("Forte.TButton", font=("TkDefaultFont", 11, "bold"), padding=(22, 9))
        estilo.configure("Treeview", rowheight=int(26 * self.px))
        estilo.configure("TNotebook.Tab", padding=(20, 8))
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=6, pady=6)
        self.converter, self.traduzir = AbaConverter(self), AbaTraduzir(self)
        self.abas.add(self.converter, text="Converter")
        self.abas.add(self.traduzir, text="Traduzir")
        self.protocol("WM_DELETE_WINDOW", self.fechar)

    def trabalhando(self):
        return self.converter.ocupado or self.traduzir.ocupado

    def ativar_arraste(self):
        for aba in (self.converter, self.traduzir):
            aba._ativar_arraste()

    def fechar(self):
        if self.trabalhando() and not messagebox.askyesno("Sair", "Ainda há trabalho em andamento. Deseja sair mesmo assim?"):
            return
        for aba in (self.converter, self.traduzir):
            aba.cancelar.set()
        self.destroy()


def principal():
    if sys.platform == "win32":  # letras nítidas em telas com zoom
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    app = App()
    if len(sys.argv) > 1:  # arquivos soltos sobre o ícone do programa
        app.converter.adicionar(sys.argv[1:])
    app.mainloop()


if __name__ == "__main__":
    principal()