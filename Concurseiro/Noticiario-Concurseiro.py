# -*- coding: utf-8 -*-
"""
PAINEL DE CONCURSOS 2.0  -  VERSÃO EM JANELA (não usa o navegador)
Busca concursos em dezenas de sites, junta as notícias repetidas e mostra UMA linha por concurso.

Como usar:   python painel_concursos_janela.py
Sem internet: mostra os concursos salvos na última atualização.
Precisa de:  Python 3.9 ou mais novo. Não é preciso instalar nenhuma biblioteca.
"""
import csv
import hashlib
import io
import json
import os
import re
import ssl
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import webbrowser
import xml.etree.ElementTree as ET
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

# =====================================================================
# 1. SITES CONSULTADOS  -  para incluir outro site, acrescente uma linha
# =====================================================================
# (nome, endereço, leitor, abrangência padrão, grupo, peso)
#   leitor: "pci", "tabelas", "noticias", "rss" ou "banca"
#   peso:   quanto confiar nos dados quando os sites divergem (5 = banca oficial, 1 = notícia)
_PCI = "https://www.pciconcursos.com.br/concursos/"
_ACHE = "https://www.acheconcursos.com.br/concursos-"
FONTES = [
    ("FGV", "https://conhecimento.fgv.br/concursos", "banca", "", "Bancas", 5),
    ("FCC", "https://www.concursosfcc.com.br/concursoInscricaoAberta.html", "banca", "", "Bancas", 5),
    ("Quadrix", "https://quadrix.org.br/?situacao=abertas", "banca", "", "Bancas", 5),
    ("Consulpam", "https://www.consulpam.com.br/", "banca", "", "Bancas", 5),
    ("Fadesp", "https://portalfadesp.org.br/?feed=rss2", "rss", "PA", "Bancas", 2),
    ("Instituto AOCP (via Ache Concursos)", _ACHE + "organizadora/instituto-aocp", "tabelas", "", "Bancas", 3),
    ("CETAP (via Ache Concursos)", _ACHE + "organizadora/cetap", "tabelas", "", "Bancas", 3),
    ("Cesgranrio (via Ache Concursos)", _ACHE + "organizadora/cesgranrio", "tabelas", "", "Bancas", 3),
    ("Diário Oficial da União: Pará", "https://valorfinal.com.br/concursos/estado/pa", "banca", "PA", "Diário Oficial", 4),
    ("Diário Oficial da União: federais", "https://valorfinal.com.br/concursos/federais", "banca", "BR", "Diário Oficial", 4),
    ("Diário Oficial da União: abertos", "https://valorfinal.com.br/concursos/inscricoes-abertas", "banca", "", "Diário Oficial", 4),
    *[("PCI Concursos: " + n, _PCI + p + "/", "pci", uf, "Listas", 3) for n, p, uf in [
        ("Nacional", "nacional", "BR"), ("Norte", "norte", ""), ("Nordeste", "nordeste", ""),
        ("Centro-Oeste", "centrooeste", ""), ("Sudeste", "sudeste", ""), ("Sul", "sul", "")]],
    ("Ache Concursos: Nacional", _ACHE + "brasil", "tabelas", "BR", "Listas", 3),
    *[("Ache Concursos: " + n, _ACHE + p, "tabelas", uf, "Listas", 3) for uf, n, p in [
        ("PA", "Pará", "para"), ("AC", "Acre", "acre"), ("AL", "Alagoas", "alagoas"), ("AM", "Amazonas", "amazonas"),
        ("AP", "Amapá", "amapa"), ("BA", "Bahia", "bahia"), ("CE", "Ceará", "ceara"),
        ("DF", "Distrito Federal", "distrito-federal"), ("ES", "Espírito Santo", "espirito-santo"),
        ("GO", "Goiás", "goias"), ("MA", "Maranhão", "maranhao"), ("MG", "Minas Gerais", "minas-gerais"),
        ("MS", "Mato Grosso do Sul", "mato-grosso-do-sul"), ("MT", "Mato Grosso", "mato-grosso"),
        ("PB", "Paraíba", "paraiba"), ("PE", "Pernambuco", "pernambuco"), ("PI", "Piauí", "piaui"),
        ("PR", "Paraná", "parana"), ("RJ", "Rio de Janeiro", "rio-de-janeiro"),
        ("RN", "Rio Grande do Norte", "rio-grande-do-norte"), ("RO", "Rondônia", "rondonia"),
        ("RR", "Roraima", "roraima"), ("RS", "Rio Grande do Sul", "rio-grande-do-sul"),
        ("SC", "Santa Catarina", "santa-catarina"), ("SE", "Sergipe", "sergipe"), ("SP", "São Paulo", "sao-paulo"),
        ("TO", "Tocantins", "tocantins")]],
    ("Concursos no Brasil: Pará", "https://www.concursosnobrasil.com/concursos/pa/", "tabelas", "", "Listas", 2),
    ("Concursos no Brasil: Nacional", "https://www.concursosnobrasil.com/concursos/br/", "tabelas", "BR", "Listas", 2),
    ("Estratégia: Federais", "https://concursos.estrategia.com/portal/concursos-federais/", "tabelas", "BR", "Cursinhos", 2),
    ("Estratégia: Pará", "https://concursos.estrategia.com/portal/concursos-para/", "tabelas", "PA", "Cursinhos", 2),
    ("Gran Cursos: Pará", "https://blog.grancursosonline.com.br/concursos-para-pa/", "tabelas", "PA", "Cursinhos", 2),
    ("Gran Cursos: Federais", "https://blog.grancursosonline.com.br/concursos-federais/", "tabelas", "BR", "Cursinhos", 2),
    ("Só Concursos", "https://www.soconcursos.org/concursos-2027", "tabelas", "", "Listas", 2),
    ("IA para Estudar", "https://iaparaestudar.com.br/concursos-publicos/2027", "tabelas", "", "Listas", 2),
    ("Estratégia: Notícias", "https://concursos.estrategia.com/portal/feed/", "rss", "", "Cursinhos", 1),
    ("Gran Cursos: Notícias", "https://blog.grancursosonline.com.br/feed/", "rss", "", "Cursinhos", 1),
    ("Nova Concursos", "https://www.novaconcursos.com.br/portal/feed/", "rss", "", "Cursinhos", 1),
    ("Direção Concursos", "https://www.direcaoconcursos.com.br/noticias/", "noticias", "", "Cursinhos", 1),
    ("Degrau Cultural", "https://degraucultural.com.br/noticias", "noticias", "", "Cursinhos", 1),
    ("Focus Concursos", "https://noticias.focusconcursos.com.br/noticias", "noticias", "", "Cursinhos", 1),
    ("IMP Concursos", "https://impconcursos.com.br/blogs/noticias", "noticias", "", "Cursinhos", 1),
    ("Central de Concursos", "https://centraldeconcursos.com.br/noticias", "noticias", "", "Cursinhos", 1),
    ("Cursos do Portal", "https://cursosdoportal.com.br/noticias", "noticias", "", "Cursinhos", 1),
    ("Apostilas Opção", "https://www.apostilasopcao.com.br/blog/", "noticias", "", "Cursinhos", 1),
    ("Acelera Concursos", "https://aceleraconcursos.com.br/noticias/", "noticias", "", "Cursinhos", 1),
    ("Notícias Concursos", "https://noticiasconcursos.com.br/feed/", "rss", "", "Notícias", 1),
    ("Próximos Concursos", "https://www.proximosconcursos.com/", "noticias", "", "Notícias", 1),
    ("Portal N10", "https://portaln10.com.br/concursos/feed/", "rss", "", "Notícias", 1),
    ("Folha Dirigida / Qconcursos", "https://folha.qconcursos.com/", "noticias", "", "Notícias", 1),
    ("JC Concursos", "https://jcconcursos.com.br/", "noticias", "", "Notícias", 1),
    ("DOL (Pará)", "https://dol.com.br/concursos", "noticias", "", "Notícias", 1),
    ("O Liberal (Pará)", "https://www.oliberal.com/concurso", "noticias", "", "Notícias", 1),
    ("Diário do Pará", "https://diariodopara.com.br/concursos-e-empregos/feed/", "rss", "", "Notícias", 1),
    ("Terra", "https://www.terra.com.br/noticias/educacao/carreira/concursos-publicos/", "noticias", "", "Notícias", 1),
    ("Metrópoles", "https://www.metropoles.com/concursos-e-empregos", "noticias", "", "Notícias", 1),
    ("CNN Brasil", "https://www.cnnbrasil.com.br/tudo-sobre/concursos-publicos/", "noticias", "", "Notícias", 1),
    ("Correio Braziliense", "https://www.correiobraziliense.com.br/euestudante/concursos/", "noticias", "", "Notícias", 1),
]

# Buscas feitas no Bing Notícias, que reúne G1, R7, UOL e centenas de jornais
BUSCAS = [
    ("G1", "concurso público site:g1.globo.com"), ("G1: vagas", "concurso vagas inscrições site:g1.globo.com"),
    ("G1 Pará", "concurso Pará site:g1.globo.com/pa"), ("R7", "concurso público site:r7.com"),
    ("R7: vagas", "concurso vagas inscrições site:r7.com"), ("UOL e Folha", "concurso público site:uol.com.br"),
    ("Estadão", "concurso público site:estadao.com.br"), ("O Globo e Extra", "concurso público site:globo.com vagas"),
    ("Agência Brasil", "concurso público site:agenciabrasil.ebc.com.br"), ("iG", "concurso público site:ig.com.br"),
    ("Exame", "concurso público site:exame.com"), ("Estado de Minas", "concurso público site:em.com.br"),
    ("Todos os jornais: editais", "concurso público edital publicado"),
    ("Todos os jornais: inscrições", "concurso público inscrições abertas"),
    ("Todos os jornais: nível médio", "concurso nível médio vagas inscrições"),
    ("Todos os jornais: nível superior", "concurso nível superior qualquer área vagas"),
    ("Todos os jornais: previstos", "concurso banca definida edital previsto"),
    ("Todos os jornais: Pará", "concurso público Pará vagas"), ("Todos os jornais: Belém", "concurso Belém edital vagas"),
    ("Todos os jornais: seletivos no Pará", "processo seletivo Pará prefeitura vagas"),
    ("Todos os jornais: geoprocessamento", "concurso geoprocessamento geografia vagas edital"),
]


def endereco_bing(q):
    return "https://www.bing.com/news/search?" + urllib.parse.urlencode(
        {"q": q, "format": "rss", "setlang": "pt-BR", "cc": "BR"})


FONTES += [(n, endereco_bing(q), "rss", "", "Buscador", 1) for n, q in BUSCAS]

# Sites oficiais que só abrem no navegador
SITES_MANUAIS = [
    ("Diário Oficial da União", "https://www.in.gov.br/"),
    ("Diário Oficial do Pará (IOEPA)", "https://www.ioepa.com.br/"),
    ("CNU: página oficial", "https://www.gov.br/gestao/pt-br/concursonacional"),
    ("Cebraspe", "https://www.cebraspe.org.br/concursos/"),
    ("Instituto AOCP", "https://www.institutoaocp.org.br/concursos/status/inscricoes-abertas"),
    ("Fundação CETAP", "https://www.fundacaocetap.com.br/"),
    ("Cesgranrio", "https://www.cesgranrio.org.br/"),
]

# =====================================================================
# 2. SEU PERFIL E AJUSTES
# =====================================================================
PERFIL_SIM = ["geoprocess", "cartogra", "geograf", "sensoriamento", "sig ", "ambiental",
              "qualquer formação", "qualquer área", "todas as formações"]
PERFIL_NAO = ["médico", "medicina", "enfermeir", "procurador", "defensor", "juiz", "professor", "magistério",
              "advogado", "promotor", "dentista", "farmacêutic", "fisioterapeut", "psicólog", "docente"]
HORAS_ENTRE_BUSCAS = 2     # com o programa aberto, busca tudo de novo a cada 2 horas
PAGINAS_POR_BUSCA = 150    # páginas abertas por atualização para completar prazo, prova, taxa e banca
DIAS_NOTICIA = 60          # notícias mais antigas que isto são ignoradas
LIMITE_BYTES = 15_000_000

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQ_DADOS = os.path.join(PASTA, "dados_painel.json")
AGENTE = "Mozilla/5.0 (compatible; PainelConcursos/2.0; uso pessoal)"


# =====================================================================
# 3. DOWNLOAD
# =====================================================================
def _contexto_ssl():
    try:
        import certifi  # opcional: ajuda em alguns computadores Mac
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


CTX = _contexto_ssl()
_robos, _travas, _trava_geral = {}, {}, threading.Lock()


def _abrir(url, tempo=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": AGENTE, "Accept-Language": "pt-BR,pt;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=tempo, context=CTX) as r:
        dados = r.read(LIMITE_BYTES)
        if r.headers.get("Content-Encoding", "").lower() == "gzip":
            dados = zlib.decompressobj(31).decompress(dados, LIMITE_BYTES)
        return dados, r.headers.get_content_charset()


def _permitido(url):
    """Respeita o robots.txt, o arquivo em que o site diz o que robôs podem ler."""
    p = urllib.parse.urlsplit(url)
    raiz = f"{p.scheme}://{p.netloc}"
    if raiz not in _robos:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(_abrir(raiz + "/robots.txt", 15)[0].decode("utf-8", "replace").splitlines())
        except (OSError, EOFError, zlib.error):
            rp.allow_all = True
        _robos[raiz] = rp
    return _robos[raiz].can_fetch(AGENTE, url)


def baixar(url):
    host = urllib.parse.urlsplit(url).netloc
    with _trava_geral:
        trava = _travas.setdefault(host, threading.Lock())
    with trava:  # uma página por vez em cada site, para não sobrecarregar
        if not _permitido(url):
            raise PermissionError("o site não permite leitura automática desta página")
        dados, cod = _abrir(url)
        time.sleep(0.4)
    if not cod:
        m = re.search(rb'(?:charset|encoding)=["\']?([\w-]+)', dados[:3000])
        cod = m.group(1).decode() if m else "utf-8"
    try:
        return dados, dados.decode(cod, "replace")
    except LookupError:
        return dados, dados.decode("utf-8", "replace")


# =====================================================================
# 4. LEITURA DE HTML
# =====================================================================
VAZIAS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
          "param", "source", "track", "wbr"}
IGNORAR = {"script", "style", "noscript", "template", "svg", "iframe"}
FECHA = {"li": {"li"}, "tr": {"tr", "td", "th"}, "td": {"td", "th"}, "th": {"td", "th"},
         "p": {"p"}, "tbody": {"thead", "tbody", "tr", "td", "th"}, "option": {"option"}}
LIMITE_FECHA = {"table", "ul", "ol", "div", "section", "article", "body", "select"}


class No:
    __slots__ = ("tag", "attrs", "filhos")

    def __init__(self, tag, attrs=()):
        self.tag, self.attrs, self.filhos = tag, dict(attrs), []

    def percorrer(self):
        """Todos os nós e textos, na ordem em que aparecem na página."""
        pilha = [self]
        while pilha:
            n = pilha.pop()
            yield n
            if isinstance(n, No):
                pilha.extend(reversed(n.filhos))

    def todos(self, *tags):
        return [n for n in self.percorrer() if isinstance(n, No) and n.tag in tags]

    def texto(self):
        return limpar(" ".join(n for n in self.percorrer() if isinstance(n, str)))


class _Leitor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = No("raiz")
        self.pilha = [self.raiz]
        self.pular = 0

    def handle_starttag(self, tag, attrs):
        if tag in IGNORAR:
            self.pular += 1
            return
        if self.pular:
            return
        if tag in FECHA:  # muitas páginas não fecham <li>, <td>, <p>...
            i = len(self.pilha) - 1
            corte = None
            while i > 0 and self.pilha[i].tag not in LIMITE_FECHA:
                if self.pilha[i].tag in FECHA[tag]:
                    corte = i
                i -= 1
            if corte:
                del self.pilha[corte:]
        no = No(tag, attrs)
        self.pilha[-1].filhos.append(no)
        if tag not in VAZIAS:
            self.pilha.append(no)

    def handle_startendtag(self, tag, attrs):
        if not self.pular and tag not in IGNORAR:
            self.pilha[-1].filhos.append(No(tag, attrs))

    def handle_endtag(self, tag):
        if tag in IGNORAR:
            self.pular = max(0, self.pular - 1)
            return
        if self.pular:
            return
        for i in range(len(self.pilha) - 1, 0, -1):
            if self.pilha[i].tag == tag:
                del self.pilha[i:]
                break

    def handle_data(self, dados):
        if not self.pular and dados.strip():
            self.pilha[-1].filhos.append(dados)


def ler_html(texto):
    leitor = _Leitor()
    leitor.feed(texto)
    leitor.close()
    return leitor.raiz


# =====================================================================
# 5. INTERPRETAÇÃO DOS TEXTOS
# =====================================================================
UFS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
       "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão",
       "MS": "Mato Grosso do Sul", "MT": "Mato Grosso", "MG": "Minas Gerais", "PA": "Pará",
       "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
       "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima",
       "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
RE_UF = re.compile(r"(?:^|[\s(/–-])(" + "|".join(UFS) + r")(?=$|[\s),.:;/–-])")
RE_PARA = re.compile(
    r"\b(Pará|Belém|Ananindeua|Marituba|Marabá|Santarém|Castanhal|Parauapebas|Altamira|Tucuruí|"
    r"Abaetetuba|Barcarena|Canaã dos Carajás|Itaituba|Bragança-PA|Anapu|Pacajá|Breves|Cametá|"
    r"Paragominas|Redenção-PA|UFPA|UFRA|UFOPA|Ufopa|UNIFESSPA|Unifesspa|IFPA|UEPA|ITERPA|Iterpa|"
    r"IDEFLOR|Ideflor|AGTRAN|IMETROPARÁ|ALEPA|Alepa|TRT-?8|Sudam|SUDAM|Evandro Chagas)(?!\w)")
RE_NACIONAL = re.compile(
    r"\b(Receita Federal|ANPD|INSS|IBGE|Banco Central|Bacen|BACEN|CNU|CPNU|Concurso Nacional Unificado|"
    r"Correios|Caixa|CAIXA|Banco do Brasil|BNDES|Petrobras|E[Bb][Ss][Ee][Rr][Hh]|AGU|DPU|MPU|TCU|CGU|STF|"
    r"STJ|STM|TST|TSE|CNJ|Polícia Federal|PRF|ABIN|Abin|Funai|FUNAI|Ibama|IBAMA|ICMBio|Incra|INCRA|"
    r"AgSUS|Marinha|Aeronáutica|Exército|Ministério d[aeo]s?|Câmara dos Deputados|Senado Federal|"
    r"ANTT|ANAC|Anac|Anatel|ANATEL|Antaq|ANTAQ|ANEEL|Aneel|ANVISA|Anvisa|ANS|ANP|Fiocruz|Inmetro|"
    r"INMETRO|INPI|CVM|SUSEP|Susep|Tesouro Nacional|Embrapa|Conab|Itamaraty|"
    r"[Cc]oncursos? [Ff]edera(?:l|is))(?!\w)")
RE_DATA = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
RE_DATA_CURTA = re.compile(r"\b(\d{1,2})/(\d{1,2})\b(?!/\d)")
RE_VAGAS = re.compile(r"\b(\d{1,3}(?:\.\d{3})+|\d+)(\s+mil)?\s+(?:novas\s+)?(?:vagas?|oportunidades)\b", re.I)
RE_SALARIO = re.compile(r"R\$\s*\d[\d.]*(?:,\d+)?(?:\s*(?:mil|milhões)\b)?", re.I)

ABERTA, EM_BREVE, EDITAL = "Inscrições abertas", "Abre em breve", "Edital publicado"
ENCERRADA, SUSPENSA, NOTICIA = "Inscrições encerradas", "Suspenso", "Notícia"
PREVISTOS = ["Banca definida", "Banca em definição", "Comissão formada", "Autorizado",
             "Previsto", "Solicitado", "Em estudo"]


def limpar(t):
    t = "".join(c for c in (t or "") if unicodedata.category(c) not in ("Co", "Cf", "Cc") or c in "\n\t")
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s+", " ", t)).strip(" |")


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def achar_datas(t):
    saida = []
    for d, m, a in RE_DATA.findall(t or ""):
        try:
            saida.append(date(int(a), int(m), int(d)))
        except ValueError:
            pass
    return saida


def achar_periodo(t):
    """Lê '28/12/2026 a 08/01/2027', '04 a 22/01/2027' ou '04/01/2027' -> (início, fim)."""
    datas = achar_datas(t)
    if not datas:
        return None, None
    if len(datas) > 1:
        return min(datas), max(datas)
    fim = datas[0]
    m = re.search(r"\b(\d{1,2})(?:/(\d{1,2}))?\s+a\s+\d{1,2}/\d{1,2}/\d{4}", t)
    if m:
        try:
            ini = date(fim.year, int(m.group(2) or fim.month), int(m.group(1)))
            if ini > fim:
                ini = ini.replace(year=fim.year - 1)
            return ini, fim
        except ValueError:
            pass
    return None, fim


MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]


def datas_em_numeros(t):
    """'14 DE JANEIRO A 05 DE FEVEREIRO DE 2027' -> '14/1 a 05/2/2027'."""
    return re.sub(r"\b(\d{1,2})o? de (" + "|".join(MESES) + r")\b(?: de (\d{4}))?",
                  lambda m: f"{m.group(1)}/{MESES.index(m.group(2)) + 1}" + (f"/{m.group(3)}" if m.group(3) else ""),
                  sem_acento(t))


def achar_uf(t, padrao=""):
    if RE_PARA.search(t):
        return "PA"
    if not re.search(r"Ministério da Saúde", t):
        m = RE_UF.search(t)
        if m:
            return m.group(1)
    if RE_NACIONAL.search(t):
        return "BR"
    for uf, nome in UFS.items():
        if re.search(r"\b" + nome + r"(?!\w)", t):
            return uf
    return padrao


def achar_situacao(t):
    s = sem_acento(t)
    regras = [
        (r"suspens|suspende", SUSPENSA),
        (r"inscricoes encerradas", ENCERRADA),
        (r"inscricoes abertas|inscreva-se ate", ABERTA),
        (r"banca (em definicao|a definir|em contratacao)|escolha da banca", "Banca em definição"),
        (r"banca[^.;]{0,25}(definida|contratada|escolhida)|define banca|contrato com a banca", "Banca definida"),
        (r"organiza (o )?(edital|concurso)|contrato com (o |a )?(instituto|fundacao|banca)", "Banca definida"),
        (r"edital .{0,15}(anunciad|previst|iminente|pode sair|deve sair)", "Previsto"),
        (r"edital (e |foi |ja )?publicado|editais publicados|inscricoes .{0,40}(prorrogad|reabert|abrem|iniciam|comecam)|edital no ar|(sai|saiu|publica|publicou|lanca|divulga|novo) .{0,12}edital"
         r"|edital disponivel|abre[m]? .{0,45}(vagas|inscric|concurso|selec|processo)|(retifica|reabre|prorroga|recebe) ", EDITAL),
        (r"comissao|grupo de trabalho", "Comissão formada"),
        (r"em estudo|estudos", "Em estudo"),
        (r"solicitad|pedido|pede |aguarda autoriza", "Solicitado"),
        (r"autoriza", "Autorizado"),
        (r"previst|previsao|\bpreve\b|\bprepara\b|anunciad|anuncia|pode (ter|abrir|sair|oferecer)|deve (ter|abrir|sair|oferecer)"
         r"|expectativa|iminente|novo concurso|orcamento", "Previsto"),
        (r"\bte[mr]a? .{0,20}\d+ vagas|concursos publicos abertos", EDITAL),
    ]
    for padrao, nome in regras:
        if re.search(padrao, s):
            return nome
    return ""


def montar(fonte, padrao, concurso, link, base, **c):
    """Cria uma linha da tabela, com todos os campos preenchidos."""
    concurso = limpar(concurso)
    ini, fim = c.get("inicio"), c.get("fim")
    texto = " ".join([concurso, c.get("lotacao", "")])
    # A UF escrita pelo próprio site manda; depois a da página; por fim, a descoberta no texto.
    uf = c.get("uf") or (padrao if padrao == "PA" else "") or achar_uf(texto) or padrao
    if padrao == "BR" and uf != "PA":
        uf = "BR"
    link = urllib.parse.urljoin(base, link or base)
    if urllib.parse.urlsplit(link).scheme not in ("http", "https"):
        link = base
    r = {
        "concurso": concurso[:220], "uf": uf,
        "situacao": c.get("situacao") or "",
        "inicio": ini.isoformat() if ini else "", "fim": fim.isoformat() if fim else "",
        "vagas": limpar(c.get("vagas", "")), "cargos": limpar(c.get("cargos", ""))[:300],
        "escolaridade": limpar(c.get("escolaridade", "")), "salario": limpar(c.get("salario", "")),
        "banca": limpar(c.get("banca", "")), "datas": limpar(c.get("datas", ""))[:300],
        "fonte": fonte, "link": link, "publicado": c.get("publicado", ""),
        "veiculo": c.get("veiculo") or re.sub(r" \(via.*|:.*", "", fonte),
    }
    return r


# =====================================================================
# 6. LEITORES DE CADA TIPO DE SITE
# =====================================================================
def ler_pci(texto, url, fonte, padrao):
    # A página vira uma sequência de pedaços; cada concurso vai do seu link até o próximo.
    pedacos = []

    def andar(no):
        for f in no.filhos:
            if isinstance(f, str):
                pedacos.append((None, limpar(f)))
            elif f.tag == "a" and re.search(r"/noticias/[^/?#]+", f.attrs.get("href") or "") and f.texto():
                pedacos.append((f.attrs["href"], f.texto()))
            else:
                if f.tag == "img" and f.attrs.get("alt"):
                    pedacos.append(("alt", limpar(f.attrs["alt"])))
                andar(f)

    andar(ler_html(texto))
    inicios = [i for i, (h, _) in enumerate(pedacos) if h and h != "alt"]
    saida = []
    for n, i in enumerate(inicios):
        bloco = pedacos[i + 1: inicios[n + 1] if n + 1 < len(inicios) else i + 25]
        partes, chamada = [], ""
        for h, t in bloco:
            if h == "alt":
                chamada = chamada or t
            elif t in ("Inscrição até:", "apostila específica") or t.startswith("Descobrir mais"):
                break
            elif t:
                partes.append(t)
        junto = " ".join(partes)
        ini, fim = achar_periodo(junto)
        k = next((j for j, t in enumerate(partes) if re.search(r"vaga|cadastro reserva|R\$", t, re.I)), None)
        if k is None:
            continue
        uf = next((t for t in partes[:k] if t in UFS), "")
        resto = [t for t in partes[k + 1:] if not re.search(r"\d{1,2}/\d{1,2}|\bat[ée]$|^\d+ a$|^Suspens", t)]
        # Às vezes "60 vagas" e "até R$..." vêm em pedaços separados
        while resto and re.search(r"R\$|^vagas?\b", resto[0]):
            partes[k] += " " + resto.pop(0)
        nivel = next((t for t in resto if re.search(r"fundamental|médio|técnico /|superior$|alfabetizado", t, re.I)
                      and t is not resto[0]), "")
        sal = RE_SALARIO.search(partes[k])
        vagas = re.split(r"\s*até\s+R\$|\s*R\$", partes[k])[0]
        nome = pedacos[i][1]
        saida.append(montar(fonte, padrao, nome, pedacos[i][0], url, uf=uf, inicio=ini, fim=fim, vagas=vagas,
                            salario=sal.group(0) if sal else "", cargos=resto[0] if resto else "",
                            escolaridade=nivel, datas=chamada,
                            situacao=SUSPENSA if "Suspens" in junto else achar_situacao(chamada)))
    return saida


COLUNAS = [  # (campo, começo do título da coluna, sem acento)
    ("nome", r"^(concurso|orgao|instituicao)s?$"),
    ("situacao", r"^(situacao|status|fase)"),
    ("inscricao", r"^(inscric|prazo)"),
    ("vagas", r"^(numero de |n. |no |total de )?vagas|^oportunidades"),
    ("cargos", r"^cargos?|^funcoes"),
    ("escolaridade", r"^(escolaridade|formacao|nivel|requisito)"),
    ("salario", r"^(salario|remuneracao|vencimento|inicial)"),
    ("banca", r"^(banca|organizadora)"),
    ("lotacao", r"^lotacao"),
    ("datas", r"^(data|prova|previsao)"),
]


def campo_de(titulo):
    s = sem_acento(limpar(titulo)).strip(" :*")
    return next((c for c, p in COLUNAS if re.search(p, s)), None)


def ler_tabelas(texto, url, fonte, padrao):
    raiz = ler_html(texto)
    host = urllib.parse.urlsplit(url).netloc
    saida, secao, titulo, link_titulo, link_corpo, vistos = [], "", "", "", "", set()

    def guardar(nome, link, d):
        nome = re.sub(r"^(Concurso|Campo)\s+(?=\S)", "", limpar(nome), flags=re.I)
        if len(nome) < 2 or sem_acento(nome) in ("campo", "concurso"):
            return
        ini, fim = achar_periodo(d.get("inscricao", ""))
        sit = achar_situacao(d.get("situacao", "")) or achar_situacao(secao) or achar_situacao(titulo)
        m = re.search(r"banca[^()]*\(([^)]+)\)", d.get("situacao", ""), re.I)
        if m and not d.get("banca"):  # "Banca definida (FGV)"
            d["banca"] = m.group(1)
        saida.append(montar(fonte, padrao, nome, link, url, inicio=ini, fim=fim, situacao=sit,
                            **{k: d.get(k, "") for k in ("vagas", "cargos", "escolaridade", "salario",
                                                          "banca", "lotacao")},
                            datas="; ".join(x for x in (d.get("situacao"), d.get("datas")) if x)))

    for n in raiz.percorrer():
        if not isinstance(n, No):
            continue
        if n.tag in ("h1", "h2", "h3", "h4"):
            t = n.texto()
            if not t:
                continue
            if n.tag in ("h1", "h2"):
                secao = t
            links = [a for a in n.todos("a") if a.texto()]
            titulo, link_titulo, link_corpo = t, links[0].attrs.get("href") if links else "", ""
        elif n.tag == "a":
            h = n.attrs.get("href") or ""
            if not link_corpo and re.search(r"clique aqui|saiba", n.texto(), re.I):
                link_corpo = h
            # Cartões do Só Concursos: "PA Inscreva-se até 28/12 Concurso X 60 vagas R$ ..."
            t = n.texto()
            m = re.match(r"(BR|[A-Z]{2}) (Prova em|Inscreva-se até|Inscrições até) ([\d/]+) (.*?)Concurso (.+)", t)
            if m and "/concurso/" in h and h not in vistos:
                vistos.add(h)
                corpo = m.group(5)
                nome = re.split(r"\s+(?=\d[\d.]* vagas?\b|até R\$|R\$|\d+ apostilas?|\d+ mapas?|Prazos e edital)", corpo)[0]
                nome = nome.split(": o que cai")[0]
                v, s = RE_VAGAS.search(corpo), RE_SALARIO.search(corpo)
                fim = None
                if m.group(2) != "Prova em":
                    d = RE_DATA.match(m.group(3)) or RE_DATA_CURTA.match(m.group(3))
                    if d:
                        hoje = date.today()
                        try:
                            fim = date(int(d.group(3)) if d.re is RE_DATA else hoje.year, int(d.group(2)), int(d.group(1)))
                            if d.re is RE_DATA_CURTA and fim < hoje - timedelta(days=60):
                                fim = fim.replace(year=hoje.year + 1)
                        except ValueError:
                            pass
                saida.append(montar(fonte, padrao, nome, h, url, uf=m.group(1), fim=fim,
                                    vagas=v.group(0) if v else "", salario=s.group(0) if s else "",
                                    situacao=ABERTA if fim else EDITAL,
                                    datas=f"{m.group(2)} {m.group(3)}"))
        elif n.tag == "table":
            linhas = [[c for c in tr.percorrer() if isinstance(c, No) and c.tag in ("td", "th")]
                      for tr in n.todos("tr")]
            linhas = [l for l in linhas if l]
            if not linhas:
                continue
            cab = [campo_de(c.texto()) for c in linhas[0]]
            # a) tabela comum: uma linha por concurso, com títulos no topo
            if "nome" in cab and len(set(cab) - {None}) >= 2:
                for l in linhas[1:]:
                    d, link, nome = {}, "", ""
                    for campo, c in zip(cab, l):
                        if campo == "nome":
                            a = [x for x in c.todos("a") if x.texto()]
                            t = c.texto()
                            m = re.search(r"\s*Nível:\s*(.+)$", t)
                            if m:
                                d["escolaridade"] = m.group(1)
                            nome = a[0].texto() if a else re.sub(r"\s*Nível:.*$", "", t)
                            link = a[0].attrs.get("href") if a else ""
                        elif campo:
                            d[campo] = "" if c.texto() in ("-", "–", "—") else c.texto()
                            if not link:
                                a = c.todos("a")
                                link = a[0].attrs.get("href") if a else ""
                    guardar(nome, link, d)
                continue
            # b) ficha: a primeira célula é o campo ("Vagas") e a segunda é o valor
            d = {}
            for l in linhas:
                if len(l) >= 2:
                    campo = campo_de(l[0].texto())
                    if campo and campo != "nome" and campo not in d:
                        d[campo] = l[1].texto()
            if len(d) >= 3:
                nome = titulo
                if len(linhas[0]) >= 2:
                    a, b = linhas[0][0].texto(), linhas[0][1].texto()
                    if re.match(r"Concurso\s+\S", a):
                        nome = f"{a} – {b}" if sem_acento(b) not in sem_acento(a) else a
                    elif sem_acento(a) == "campo":
                        nome = b
                links = [a.attrs.get("href") or "" for a in n.todos("a")]
                mesmo = [h for h in links if urllib.parse.urlsplit(h).netloc == host and "/tag/" not in h
                         and not h.endswith(".pdf")]
                guardar(nome, link_titulo or link_corpo or (mesmo[0] if mesmo else ""), d)
                continue
            # c) tabela sem títulos conhecidos: tenta reconhecer pelo conteúdo
            if len(linhas) >= 5 and all(len(l) >= 3 for l in linhas[1:]):
                for l in linhas[1:]:
                    ts = [c.texto() for c in l]
                    d = {}
                    for t in ts[1:]:
                        if "R$" in t and "salario" not in d and len(t) < 90:
                            d["salario"] = t
                        elif re.match(r"^[\d.]+( .{0,25})?$", t) and "vagas" not in d:
                            d["vagas"] = t
                        elif "situacao" not in d:
                            d["situacao"] = t
                    if "situacao" in d and achar_situacao(d["situacao"]):
                        a = l[0].todos("a")
                        guardar(ts[0], a[0].attrs.get("href") if a else "", d)
    return saida


RE_MANCHETE = re.compile(r"concurso|edital|editais|processos? seletivos?|\bvagas\b|cnu\b|seleç", re.I)
RE_DESCARTE = re.compile(
    r"gabarito|resultado|classificaç|apostila|simulado|como estudar|est[áa]gio|jovem aprendiz|enem\b|vestibular|"
    r"cursos? (técnicos? )?gratuito|cursos técnicos|bradesco|sisu|prouni|convocaç|convoca |nomea|questões|"
    r"mapa de|loteria|mega-sena|local de prova|lotof[áa]cil|quina\b|timemania|dupla sena|lotomania|dia de sorte|natalin|fantasia|fotografia|"
    r"concurso de (beleza|reda|poesia|desenho|quadrilha|dan[çc]a)|\bmiss\b|fraud|quadrilha|cartão de confirmação|assinatura|cursos? para", re.I)


# Regras de cada banca: (endereço, trecho que o link do concurso precisa ter, onde estão os dados)
#   "link"   -> o texto do link é o nome; datas e cargos, se houver, vêm logo depois
#   "titulo" -> o nome é o título acima do link; datas e situação ficam entre os dois
#   "ficha"  -> o link envolve a ficha inteira: nome, vagas, salário e prazo
REGRAS_BANCA = {
    "conhecimento.fgv.br": (r"fgv\.br/(?!exames|sites|quem|centro|public|event|video|contat|avalia|cursos)[^?#]+", "link"),
    "www.concursosfcc.com.br": (r"/concursos/[a-z]+\d+/", "link"),
    "www.consulpam.com.br": (r"acao=ver&id=\d+|selecao\.net\.br/informacoes/\d+", "link"),
    "quadrix.org.br": (r"/concurso/\d+", "titulo"),
    "valorfinal.com.br": (r"/concursos/edital/", "ficha"),
}
RE_NOME_BANCA = re.compile(r"concurso público|processo seletivo|seleção", re.I)


def uf_do_nome(nome):
    """Estado em nomes como 'PREFEITURA DE PORANGA-CE(EDITAL...' ou 'COMPANHIA DOCAS DO PARÁ'."""
    if re.search(r"conselho federal|nacional unificado", nome, re.I):
        return "BR"
    m = re.search(r"[-/](" + "|".join(UFS) + r")\b", nome)
    if m:
        return m.group(1)
    for uf, estado in sorted(UFS.items(), key=lambda x: -len(x[1])):
        # "PARÁ" e "PARA" (preposição) só se diferenciam pelo acento
        if re.search(r"\b" + (estado if uf == "PA" else sem_acento(estado)) + r"\b",
                     nome if uf == "PA" else sem_acento(nome), re.I):
            return uf
    return ""


def ler_banca(texto, url, fonte, padrao):
    host = urllib.parse.urlsplit(url).netloc
    regra, modo = REGRAS_BANCA[host]
    itens = []  # sequência de (tipo, texto, endereço); tipo: "h" título, "a" link do concurso, "t" texto

    def andar(no):
        for f in no.filhos:
            if isinstance(f, str):
                itens.append(("t", limpar(f), ""))
            elif f.tag == "a" and re.search(regra, urllib.parse.urljoin(url, f.attrs.get("href") or "")):
                itens.append(("a", f.texto(), urllib.parse.urljoin(url, f.attrs["href"])))
            elif f.tag in ("h1", "h2", "h3", "h4") and not any(
                    re.search(regra, urllib.parse.urljoin(url, a.attrs.get("href") or "")) for a in f.todos("a")):
                itens.append(("h", f.texto(), f.tag))
            else:
                andar(f)

    andar(ler_html(texto))
    saida, vistos, secao = [], set(), ""
    for i, (tipo, t, end) in enumerate(itens):
        if tipo == "h" and end == "h2":
            secao = t
        if tipo != "a" or end in vistos:
            continue
        prox = next((j for j in range(i + 1, len(itens)) if itens[j][0] != "t"), len(itens))
        depois = limpar(" ".join(x[1] for x in itens[i + 1:prox]))[:300]
        d = {}
        if modo == "ficha":
            if re.search(r"resultado|homologa", secao + t, re.I):
                continue
            m = re.search(r"\s(?=cadastro de reserva|[\d.]+ vagas?\b|vagas e salário|até R\$|(?:nível|ensino) )", t)
            nome, corpo = (t[:m.start()], t[m.start():]) if m else (t, "")
            v, s = re.search(r"[\d.]+ vagas?( e cadastro de reserva)?|cadastro de reserva", corpo), RE_SALARIO.search(corpo)
            n = re.search(r"(?:nível|ensino) [^·\d]+?(?= ·| Inscriç| Edital| Prova|$)", corpo)
            d = {"inicio": None, "fim": achar_periodo(corpo)[1], "vagas": v.group(0) if v else "",
                 "salario": s.group(0) if s else "", "escolaridade": n.group(0) if n else "", "datas": secao,
                 "situacao": EM_BREVE if re.search(r"vai abrir|não começaram", secao + t) else EDITAL,
                 "uf": "" if padrao else uf_do_nome(nome)}
        elif modo == "titulo":
            h = next((j for j in range(i - 1, -1, -1) if itens[j][0] != "t"), -1)
            if h < 0 or itens[h][0] != "h":
                continue  # banner sem ficha
            nome, meio = itens[h][1], " ".join(x[1] for x in itens[h + 1:i])
            ini, fim = achar_periodo(re.split(r"isen", meio, flags=re.I)[0])
            if not fim:
                continue
            uf = itens[h - 1][1] if h and itens[h - 1][1] in UFS else ""
            v = RE_VAGAS.search(depois)
            d = {"inicio": ini, "fim": fim, "vagas": v.group(0) if v else "", "situacao": achar_situacao(meio) or EDITAL,
                 "uf": "BR" if uf_do_nome(nome) == "BR" else uf or uf_do_nome(nome), "datas": meio}
        else:
            nome = t
            if len(nome) < 8 or RE_DESCARTE.search(nome) or re.search(r"curso de formação|exame nacional|residência", nome, re.I):
                continue
            if host == "conhecimento.fgv.br" and not RE_NOME_BANCA.search(nome):
                continue
            numeros = datas_em_numeros(depois)
            if host == "www.consulpam.com.br":
                if "inscric" not in numeros:
                    continue  # etapas antigas (exame físico, curso de formação...)
                ini, fim = achar_periodo(numeros)
                sit = "Previsto" if "em breve" in numeros else achar_situacao(depois) or EDITAL
                d = {"inicio": ini, "fim": fim, "situacao": sit, "datas": depois.strip("- ")}
            elif host == "www.concursosfcc.com.br":
                d = {"situacao": ABERTA, "cargos": depois[:120]}
            else:  # a FGV lista os concursos em andamento sem informar o prazo
                d = {"situacao": EDITAL, "datas": "Em andamento na FGV. Confira o prazo de inscrição no site"}
            d["uf"] = achar_uf(nome) if achar_uf(nome) in ("PA", "BR") else uf_do_nome(nome)
        vistos.add(end)
        saida.append(montar(fonte, padrao, nome.strip(" -"), end, url, **d))
    return saida


def linha_de_noticia(titulo, link, url, fonte, padrao, resumo="", quando="", veiculo=""):
    v = RE_VAGAS.search(titulo) or RE_VAGAS.search(resumo)
    s = RE_SALARIO.findall(titulo) or RE_SALARIO.findall(resumo)
    m = re.match(r"([A-Z]{2}) \([^)]+\) (.+)", titulo)  # "PA (Pará) Concurso ..."
    ficha = bool(m and m.group(1) in UFS)
    uf, titulo = m.groups() if ficha else (achar_uf(titulo), titulo)
    if not uf:  # o G1 põe o estado no endereço: g1.globo.com/pb/paraiba/...
        m = re.search(r"g1\.globo\.com/([a-z]{2})/", link or "")
        uf = m.group(1).upper() if m and m.group(1).upper() in UFS else achar_uf(resumo)
        uf = "" if uf == "BR" else uf
    return montar(fonte, padrao, titulo, link, url, situacao=achar_situacao(titulo) or (EDITAL if ficha and v else ""), uf=uf, vagas=v.group(0) if v else "", salario=s[-1] if s else "",
                  datas=resumo, publicado=quando, veiculo=veiculo)


def ler_noticias(texto, url, fonte, padrao):
    host = urllib.parse.urlsplit(url).netloc.replace("www.", "")
    melhor = {}
    for a in ler_html(texto).todos("a"):
        h = urllib.parse.urljoin(url, a.attrs.get("href") or "").split("#")[0]
        t = a.texto() or limpar(a.attrs.get("title") or "")
        p = urllib.parse.urlsplit(h)
        if p.netloc.replace("www.", "") != host or len(p.path.rstrip("/").split("/")[-1]) < 12:
            continue
        if not 25 <= len(t) <= 260 or not RE_MANCHETE.search(t) or RE_DESCARTE.search(t):
            continue
        if h not in melhor or len(t) < len(melhor[h]):  # a versão curta costuma ser só a manchete
            melhor[h] = t
    return [linha_de_noticia(t, h, url, fonte, padrao) for h, t in melhor.items()]


def ler_rss(dados, url, fonte, padrao):
    saida, limite = [], datetime.now().astimezone() - timedelta(days=DIAS_NOTICIA)
    for item in ET.fromstring(dados).iter("item"):
        titulo, link = limpar(item.findtext("title")), (item.findtext("link") or "").strip()
        veiculo = ""
        if "bing.com" in urllib.parse.urlsplit(link).netloc:  # o Bing embrulha o endereço verdadeiro
            link = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query).get("url", [""])[0]
            veiculo = next((limpar(x.text) for x in item if x.tag.endswith("Source")), "")
            if not link.startswith("http"):
                continue
        if not RE_MANCHETE.search(titulo) or RE_DESCARTE.search(titulo):
            continue
        quando = ""
        try:
            d = parsedate_to_datetime(item.findtext("pubDate") or "")
            d = d if d.tzinfo else d.astimezone()
            if d < limite:
                continue
            quando = d.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            pass
        resumo = ler_html(item.findtext("description") or "").texto()[:220]
        saida.append(linha_de_noticia(titulo, link, url, fonte, padrao, resumo, quando, veiculo))
    return saida


def consultar(fonte):
    nome, url, tipo, padrao = fonte[:4]
    dados, texto = baixar(url)
    if tipo == "rss":
        linhas = ler_rss(dados, url, nome, padrao)
    else:
        linhas = {"pci": ler_pci, "tabelas": ler_tabelas, "noticias": ler_noticias, "banca": ler_banca}[tipo](
            texto, url, nome, padrao)
    unicas = {}
    for r in linhas:
        r["peso"] = fonte[5]
        if fonte[4] == "Bancas" and not r["banca"]:
            r["banca"] = r["veiculo"]
        unicas.setdefault((r["link"], r["concurso"]), r)
    return list(unicas.values())


def explicar_erro(e):
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (401, 403, 429):
            return f"O site recusou o acesso automático (código {e.code})"
        return f"O site respondeu com erro {e.code}"
    if isinstance(e, PermissionError):
        return "O site não permite leitura automática desta página"
    motivo = getattr(e, "reason", e)
    if isinstance(motivo, ssl.SSLError):
        return "Falha no certificado. No terminal, rode: pip install certifi"
    if isinstance(e, TimeoutError) or isinstance(motivo, TimeoutError):
        return "O site demorou demais para responder"
    if isinstance(e, urllib.error.URLError):
        return "Sem conexão com o site"
    return f"Não consegui ler a página ({type(e).__name__})"


# =====================================================================
# 7. QUEM É O CONCURSO?  -  descobre o órgão por trás de cada manchete
# =====================================================================
# Órgãos conhecidos: (chave, nome mostrado, abrangência, como aparece nas manchetes, sem acento)
CONHECIDOS = [(c, n, u, re.compile(p)) for c, n, u, p in [
    ("cnu", "Concurso Nacional Unificado (CNU)", "BR", r"\bcp?nu\b|nacional unificado|enem dos concursos"),
    ("receita", "Receita Federal", "BR", r"receita federal|\brfb\b|concursos? (?:da |publico da )?receita\b(?! (?:municipal|estadual))"),
    ("bacen", "Banco Central", "BR", r"banco central|\bbacen\b"),
    ("anpd", "ANPD", "BR", r"\banpd\b|nacional de protecao de dados"),
    ("inss", "INSS", "BR", r"\binss\b"), ("ibge", "IBGE", "BR", r"\bibge\b"),
    ("bb", "Banco do Brasil", "BR", r"banco do brasil"), ("bnb", "Banco do Nordeste", "BR", r"banco do nordeste|\bbnb\b"),
    ("basa", "Banco da Amazônia", "BR", r"banco da amazonia|\bbasa\b"),
    ("caixa", "Caixa Econômica Federal", "BR", r"caixa economica|concurso (da )?caixa\b"),
    ("correios", "Correios", "BR", r"\bcorreios\b"), ("transpetro", "Transpetro", "BR", r"\btranspetro\b"),
    ("petrobras", "Petrobras", "BR", r"\bpetrobras\b(?! transporte)"),
    ("ebserh", "Ebserh (HU Brasil)", "BR", r"\bebserh\b|\bhu brasil\b"), ("bndes", "BNDES", "BR", r"\bbndes\b"),
    ("dataprev", "Dataprev", "BR", r"\bdataprev\b"), ("serpro", "Serpro", "BR", r"\bserpro\b"),
    ("embrapa", "Embrapa", "BR", r"\bembrapa\b"), ("conab", "Conab", "BR", r"\bconab\b"),
    ("anater", "ANATER", "BR", r"\banater\b"), ("agsus", "AgSUS", "BR", r"\bagsus\b"),
    ("cgu", "CGU", "BR", r"\bcgu\b|controladoria-?geral da uniao"), ("agu", "AGU", "BR", r"\bagu\b|advocacia-?geral da uniao"),
    ("dpu", "DPU", "BR", r"\bdpu\b|defensoria publica da uniao"), ("mpu", "MPU", "BR", r"\bmpu\b|ministerio publico da uniao"),
    ("tcu", "TCU", "BR", r"\btcu\b"), ("abin", "ABIN", "BR", r"\babin\b"),
    ("prf", "Polícia Rodoviária Federal (PRF)", "BR", r"\bprf\b|policia rodoviaria federal"),
    ("pf", "Polícia Federal", "BR", r"\bpf\b|policia federal"),
    ("funai", "Funai", "BR", r"\bfunai\b"), ("ibama", "Ibama", "BR", r"\bibama\b"), ("icmbio", "ICMBio", "BR", r"\bicmbio\b"),
    ("incra", "Incra", "BR", r"\bincra\b"), ("antt", "ANTT", "BR", r"\bantt\b"), ("anac", "ANAC", "BR", r"\banac\b"),
    ("anatel", "Anatel", "BR", r"\banatel\b"), ("anvisa", "Anvisa", "BR", r"\banvisa\b"), ("aneel", "ANEEL", "BR", r"\baneel\b"),
    ("antaq", "ANTAQ", "BR", r"\bantaq\b"), ("fiocruz", "Fiocruz", "BR", r"\bfiocruz\b"),
    ("inmetro", "Inmetro", "BR", r"\binmetro\b"), ("inpi", "INPI", "BR", r"\binpi\b"), ("cvm", "CVM", "BR", r"\bcvm\b"),
    ("susep", "Susep", "BR", r"\bsusep\b"), ("sudam", "Sudam", "BR", r"\bsudam\b"),
    ("iec", "Instituto Evandro Chagas", "BR", r"evandro chagas"),
    ("camarafed", "Câmara dos Deputados", "BR", r"camara dos deputados"), ("senado", "Senado Federal", "BR", r"\bsenado\b"),
    ("stf", "STF", "BR", r"\bstf\b"), ("stj", "STJ", "BR", r"\bstj\b"), ("tst", "TST", "BR", r"\btst\b"),
    ("tse", "TSE", "BR", r"\btse\b"), ("stm", "STM", "BR", r"\bstm\b"), ("cnj", "CNJ", "BR", r"\bcnj\b"),
    ("ms", "Ministério da Saúde", "BR", r"ministerio da saude|\bsaa ms\b|\bfns\b"),
    ("mapa", "Ministério da Agricultura (MAPA)", "BR", r"\bmapa\b(?! d)|ministerio da agricultura"),
    ("mte", "Ministério do Trabalho", "BR", r"\bmte\b|ministerio do trabalho"),
    ("ciaba", "Marinha: CIABA (aquaviários)", "BR", r"\bciaba\b|\bciaga\b|aquaviari"),
    ("smv", "Marinha: Serviço Militar Voluntário", "BR", r"\bsmv\b|servico militar voluntario"),
    ("aprendiz", "Marinha: Aprendizes-Marinheiros", "BR", r"aprendizes-? ?marinheiros"),
    ("marinha", "Marinha do Brasil", "BR", r"\bmarinha\b|distrito naval"), ("fab", "Aeronáutica", "BR", r"aeronautica|\beags\b|\beear\b"),
    ("exercito", "Exército", "BR", r"\bexercito\b|\bespcex\b|\besfcex\b"),
    ("confef", "CONFEF", "BR", r"\bconfef\b|federal de educacao fisica"), ("cofen", "COFEN", "BR", r"\bcofen\b|federal de enfermagem"),
    ("cfc", "Conselho Federal de Contabilidade", "BR", r"\bcfc\b|federal de contabilidade"),
    # --- Pará
    ("iterpa", "ITERPA", "PA", r"\biterpa\b|instituto de terras do para"),
    ("semas", "SEMAS-PA", "PA", r"\bsemas\b|secretaria (de estado )?de meio ambiente e sustentabilidade"),
    ("seducpa", "SEDUC-PA", "PA", r"\bseduc[ /-]*pa\b|secretaria de estado de educacao do para"),
    ("imetropara", "IMETROPARÁ", "PA", r"\bimetropara\b|instituto de metrologia do (estado do )?para"),
    ("agtran", "AGTRAN-PA", "PA", r"\bagtran\b|\bartran\b"), ("ideflor", "IDEFLOR-Bio", "PA", r"\bideflor"),
    ("alepa", "ALEPA", "PA", r"\balepa\b|assembleia legislativa do (estado do )?para\b"),
    ("pcipa", "Polícia Científica do Pará", "PA", r"policia cientifica (do )?pa(ra)?\b|\bpolicia cientifica-pa"),
    ("banpara", "Banpará", "PA", r"\bbanpara\b"), ("cosanpa", "COSANPA", "PA", r"\bcosanpa\b"),
    ("cdp", "Companhia Docas do Pará (CDP)", "PA", r"companhia docas do para|\bcdp\b"),
    ("ufopa", "UFOPA", "PA", r"\bufopa\b|federal do oeste do para"),
    ("unifesspa", "UNIFESSPA", "PA", r"\bunifesspa\b|sul e sudeste do para"),
    ("ufra", "UFRA", "PA", r"\bufra\b|rural da amazonia"), ("ufpa", "UFPA", "PA", r"\bufpa\b|universidade federal do para\b"),
    ("ifpa", "IFPA", "PA", r"\bifpa\b|instituto federal .{0,40}do para\b"), ("uepa", "UEPA", "PA", r"\buepa\b|estado do para uepa"),
    ("issbelem", "Prefeitura de Belém: Auditor Fiscal (ISS)", "PA", r"iss (de )?belem|receita municipal de belem"),
    ("trt8", "TRT 8ª Região (PA/AP)", "PA", r"\btrt ?-? ?0?8\b|trabalho da 8"),
    # --- outros frequentes
    ("seeddf", "SEEDF (Educação do DF)", "DF", r"\bsee?df\b|educacao do distrito federal|governo do df .{0,60}educacao"),
    ("seecdf", "Planejamento Urbano e Infraestrutura do DF", "DF",
     r"planejamento urbano (e infraestrutura )?(do )?df|\bseec\b|secretaria de (estado de )?economia.{0,30}(df|distrito federal|seec)"),
]]

_UF = "|".join(UFS)
_ESTADO = {sem_acento(n): u for u, n in UFS.items()}
_EST = "|".join(sorted(_ESTADO, key=len, reverse=True))
# Órgãos que existem em todos os estados: (chave, nome, sigla, por extenso)
ESTADUAIS = [(c, n, re.compile(r"\b(?i:" + s + r")[ /-]*(" + _UF + r")\b"),
              re.compile(r"(?:" + e + r") (?:d[oae] )?(?:estado d[oae] )?(" + _EST + r")\b")) for c, n, s, e in [
    ("pc", "Polícia Civil", "PC", "policia civil"), ("pm", "Polícia Militar", "PM", "policia militar"),
    ("cbm", "Corpo de Bombeiros", "CBM", "corpo de bombeiros(?: militar)?"), ("pp", "Polícia Penal", "PP", "policia penal"),
    ("pci", "Polícia Científica", "Politec|PCI", "policia cientifica"),
    ("tj", "Tribunal de Justiça", "TJ", "tribunal de justica"), ("tre", "TRE", "TRE", "tribunal regional eleitoral"),
    ("tce", "Tribunal de Contas", "TCE", "tribunal de contas"), ("dpe", "Defensoria Pública", "DPE|Defensoria", "defensoria publica"),
    ("mp", "Ministério Público", "MPE?", "ministerio publico"), ("pge", "Procuradoria Geral", "PGE", "procuradoria.?geral"),
    ("al", "Assembleia Legislativa", "ALE", "assembleia legislativa"), ("sefaz", "Secretaria da Fazenda", "SEFAZ|SEFA", "secretaria (?:de estado )?da fazenda"),
    ("seduc", "Secretaria de Educação", "SEDUC|SEED|SEE|SED", "secretaria (?:de estado )?d[ae] educacao"),
    ("ses", "Secretaria de Saúde", "SES|SESA|SESAU|SESPA", "secretaria (?:de estado )?d[ae] saude"),
    ("detran", "Detran", "Detran", "departamento (?:estadual )?de transito"),
    ("seap", "Administração Penitenciária", "SEAP", "administracao penitenciaria"), ("emater", "Emater", "Emater", "emater"),
]]
_TRT = {"RJ": 1, "MG": 3, "RS": 4, "BA": 5, "PE": 6, "CE": 7, "PA": 8, "AP": 8, "PR": 9, "DF": 10, "TO": 10, "AM": 11,
        "RR": 11, "SC": 12, "PB": 13, "RO": 14, "AC": 14, "MA": 16, "ES": 17, "GO": 18, "AL": 19, "SE": 20, "RN": 21,
        "PI": 22, "MT": 23, "MS": 24}
_COLADAS = {"PMERJ": ("pm", "RJ"), "PMESP": ("pm", "SP"), "CBMERJ": ("cbm", "RJ"), "PMDF": ("pm", "DF")}
_NOMES_EST = {c: n for c, n, *_ in ESTADUAIS}

_MAI = r"[A-ZÀ-Ý][\wÀ-ÿ'’]*"
_LUGAR = r"(" + _MAI + r"(?:[ ](?:(?:d[eoa]s?|DE|DO|DA|DOS|DAS|D['’])[ ])?" + _MAI + r")*)"
_LIGA = r"(?:(?i:\s*municipal)?\s+)(?:(?i:d[eoa]s?)\s+)?"
RE_MUNICIPAL = [
    ("mun", re.compile(r"\b(?i:guarda(?: civil)?(?: municipal)?|gcm)" + _LIGA + _LUGAR)),
    ("cam", re.compile(r"\b(?i:c[âa]mara(?: municipal)?(?: de vereadores)?)" + _LIGA + _LUGAR)),
    ("mun", re.compile(r"\b(?i:prefeitura|pref\.|munic[ií]pio|semed|sme|sms|semsa|secretaria municipal de (?:educa[çc][ãa]o|sa[úu]de))"
                       + _LIGA + _LUGAR)),
]
_FIM_LUGAR = re.compile(r"\s+(?:Edital|EDITAL|Concurso|CONCURSO|Saiba|Veja|Tem|Abre|Inscri\w+|Guarda|Processo|Sai|Saiu|Lança|"
                        r"Anuncia|Oferece|Banca|Oportunidades?|Novo|Professor\w*|20\d\d|P[úu]blic\w+|CR|SEMED|Câmara)\b.*")

CLASSES = [(c, n, re.compile(p)) for c, n, p in [
    ("guarda", "Guarda Municipal", r"guarda|\bgcm\b"),
    ("prof", "Professor", r"professor|docente|magisterio|educacao|pedagog|\bsemed\b|creche"),
    ("libras", "Libras", r"\blibras\b|linguagem de sinais|tecnicos em sinais|interprete"),
    ("bolsa", "Bolsista", r"bolsista|\bbolsas?\b|regente|mediador|\btutor|residencia"),
    ("saude", "Saúde", r"\bacs\b|\bace\b|agentes? (comunitari|de saude|de combate|de endemia)|enfermeir|\bmedicos?\b"),
    ("juiz", "Juiz", r"\bjuiz|magistratura"), ("cartorio", "Cartório", r"cartorio|notarial"),
    ("procurador", "Procurador", r"\bprocurador"), ("defensor", "Defensor", r"\bdefensora? |\bdefensor$"),
    ("tae", "Técnicos administrativos", r"\btae\b|tecnicos?[- ]administrativ"),
    ("transito", "Trânsito", r"agentes? de transito"),
]]
RE_COLETANEA = re.compile(
    r"^concursos\b|^(?:\d+|dois|tres|quatro|cinco|seis|sete|oito|dez) (?:novos )?(?:concursos|editais|processos)\b|"
    r"^(?:maiores|melhores|confira|veja|lista|editais|vagas|processos|orgaos)\b|\bpais tem\b|"
    r"\bconcursos (?:abertos|publicos (?:abertos|no|na|em|com|previstos)|previstos|da semana|em 20)|mais de [\d.]+ (?:mil )?vagas em concursos")
_PREFIXO = re.compile(
    r"^(?:edital verticalizado|editais?|saiu|sai|novos?|concursos?(?: p[uú]blicos?)?|processos? seletivos?(?: simplificados?)?(?: p[uú]blicos?)?|"
    r"sele[çc][ãa]o(?: p[uú]blica)?|inscri[çc][õo]es(?: abertas)?|pss|provas?|d[eoa]s?|para|n[oa]s?|em|[oa]s?)\s+", re.I)
_CORTE = re.compile(
    r"[:;,|(]|\s[–-]\s|\s(?=(?:abr|retific|public|divulg|prorrog|suspend|reabr|adi|anunci|oferec|lan[çc]|promov|realiz|receb|"
    r"selecion|contrat|torn|inform|cancel|anul|revog|t[eê]m\b|ter[áa]|ser[áa]|sai|saiu|pode|deve|vai|inici|encerr|termin|prev[êe]|"
    r"define|autoriz|solicit|pede|com\b|e\s+\w+\s+abrem|20\d\d|edital|\d|at[ée]|iniciais|inscri|banca|est[áa]|é\b|e seus?\b|seleciona|conta|"
    r"oficial|p[uú]blico|provas?|sal[áa]rio|vagas|n[íi]vel|que\b|quer|busca|prepara|avan[çc]|aguard|confirm|define|recomend|exig))", re.I)
_COMUNS = {"EDITAL", "VAGAS", "PÚBLICO", "CONCURSO", "ABERTO", "ABERTAS", "SAIU", "DOU", "TAE", "FGV", "FCC", "AOCP", "CEBRASPE",
           "FADESP", "CETAP", "QUADRIX", "VUNESP", "CONFIRA", "VEJA", "PCD", "CNH", "EJA", "MEI", "PLOA", "LOA", "LGPD", "IBFC", "IDECAN"}


def sujeito(t):
    """Quem abre o concurso, segundo a manchete: 'Concurso Cetesb SP: inscrições...' -> 'Cetesb SP'."""
    t = re.sub(r"\s+[–-]\s+(" + _UF + r")\b", r"-\1", t)
    m = re.match(r"(?:Conselho|Secretaria|Instituto|Funda[çc][ãa]o|Companhia|Universidade)\b.*?\(([A-Z][\w]+(?:[-/ ][\w]+)?)\)", t)
    if m:
        return m.group(1)
    for _ in range(6):
        n = _PREFIXO.sub("", t)
        if n == t:
            break
        t = n
    return _CORTE.split(t, maxsplit=1)[0].strip(" -–.")


def identificar(r):
    """Devolve (chave do órgão, nome, UF, classes, nº do edital) ou None quando a manchete não fala de um concurso só."""
    t = re.sub(r"\s+[–-]\s+(" + _UF + r")\b", r"-\1", r["concurso"])
    n = sem_acento(t)
    pista = sem_acento(urllib.parse.urlsplit(r["link"]).path.replace("-", " "))  # o endereço costuma ter o título completo
    classes = {c for c, _, p in CLASSES if p.search(n)}
    if not classes and r["peso"] >= 2 and "organizadora" not in pista:
        classes = {c for c, _, p in CLASSES if p.search(pista) and not (c == "prof" and "professor" not in pista)}
    if not classes and r.get("cargos"):
        c = sem_acento(r["cargos"])
        classes = {k for k, _, p in CLASSES if p.search(c)} if "varios" not in c and "," not in c else set()
    m = re.search(r"edital (\d+/\d{4})", n)
    edital = m.group(1) if m and "valorfinal" in r["link"] else ""
    uf = r["uf"] if r["uf"] not in ("BR", "") else ""

    # 1) prefeituras, guardas e câmaras
    if "camara dos deputados" not in n:
        for tipo, regra in RE_MUNICIPAL:
            for m in regra.finditer(t):
                lugar = _FIM_LUGAR.sub("", " " + m.group(1)).strip()
                partes = lugar.split()
                if len(partes) > 1 and partes[-1] in UFS:
                    uf, lugar = partes[-1], " ".join(partes[:-1])
                else:
                    x = re.match(r"\s?[-/(]\s?(" + _UF + r")\b", t[m.end():])
                    uf = x.group(1) if x else uf
                ln = sem_acento(lugar)
                if ln in ("municipal", "civil", "publica", "publico") or len(ln) < 3 or partes[-1:] == ["Federal"]:
                    continue
                if ln in _ESTADO and ln not in ("sao paulo", "rio de janeiro"):
                    continue
                if lugar.isupper():
                    lugar = re.sub(r"\b(De|Do|Da|Dos|Das)\b", lambda k: k.group(0).lower(), lugar.title())
                nome = ("Câmara de " if tipo == "cam" else "Prefeitura de ") + lugar
                return f"{tipo}:{ln}", nome, uf, classes, edital
    if RE_COLETANEA.search(n):
        return None
    # 2) órgãos conhecidos (o que aparece primeiro na manchete vence)
    achados = [(m.start(), i) for i, c in enumerate(CONHECIDOS) if (m := c[3].search(n))]
    if achados:
        c = CONHECIDOS[min(achados)[1]]
        if c[0] == "marinha":  # a Marinha abre vários concursos ao mesmo tempo
            c = next((k for k in CONHECIDOS if k[0] in ("ciaba", "smv", "aprendiz") and k[3].search(n + " " + pista)), c)
        return c[0], c[1], c[2], classes, edital
    # 3) órgãos estaduais
    m = re.search(r"\btrt ?-? ?(\d{1,2})\b|regional do trabalho da (\d{1,2})", n)
    x = re.search(r"\bTRT[ /-]*(" + _UF + r")\b", t)
    if m or x:
        num = int(m.group(1) or m.group(2)) if m else _TRT.get(x.group(1), 0)
        return f"trt{num}", f"TRT {num}ª Região", next((u for u, k in _TRT.items() if k == num), uf), classes, edital
    for sigla, (c, u) in _COLADAS.items():
        if re.search(r"\b" + sigla + r"\b", t, re.I):
            return f"{c}-{u}", f"{_NOMES_EST[c]} ({u})", u, classes, edital
    for c, nome, sigla, extenso in ESTADUAIS:
        m = sigla.search(t)
        u = m.group(1) if m else _ESTADO.get(x.group(1)) if (x := extenso.search(n)) else ""
        if u:
            return f"{c}-{u}", f"{nome} ({u})", u, classes, edital
    # 4) qualquer outro órgão, pelo sujeito da manchete
    s = sujeito(t)
    partes = s.replace("-", " ").replace("/", " ").split()
    if len(partes) > 1 and partes[-1].upper() in UFS and partes[-1].isupper():
        uf = partes[-1]
        s = re.sub(r"[ /-]+" + uf + r"$", "", s)
    chave = re.sub(r"\b(d[eoa]s?|e)\b", " ", sem_acento(s))
    chave = re.sub(r"[^a-z0-9]+", " ", chave).strip()
    palavras = s.split()
    siglas = [p for p in re.findall(r"\b[A-Z][A-Z0-9]{2,}\b", s) if p not in _COMUNS]
    curto = re.match(r"(?:edital )?concurso\b", n) and 1 <= len(palavras) <= 5 and palavras[0][:1].isupper()
    if not chave or len(chave) < 3 or not (siglas or curto or r["peso"] >= 2):
        return None
    if siglas and len(palavras) > 3:
        chave = siglas[0].lower()
    return f"x:{chave}", s[:90], uf, classes, edital


# =====================================================================
# 8. UM CONCURSO POR LINHA  -  junta tudo o que fala do mesmo concurso
# =====================================================================
def numeros_vagas(r):
    ns = [int(x.replace(".", "")) * (1000 if mil else 1)
          for x, mil in re.findall(r"(\d[\d.]*)(\s*mil\b)?", r["vagas"]) if x.replace(".", "").isdigit()]
    ns = [x for x in ns if x]
    return ns + ([sum(ns)] if len(ns) > 1 else [])


def vagas_parecidas(a, b, fator=1.25):
    """True se batem, False se são bem diferentes, None se não dá para saber."""
    if not a or not b:
        return None
    return any(max(x, y) / min(x, y) <= fator for x in a for y in b)


def _dias(a, b):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


ENDERECOS = {f[1] for f in FONTES}


class Grupo:
    def __init__(self):
        self.itens, self.classes, self.vagas, self.fins, self.inicios, self.editais, self.uf = [], set(), [], set(), set(), set(), ""

    def por(self, r, idt):
        self.itens.append(r)
        self.classes |= idt[3]
        self.vagas += [v for v in numeros_vagas(r) if v not in self.vagas]
        self.uf = self.uf or idt[2]
        for conj, v in ((self.fins, r["fim"]), (self.inicios, r["inicio"]), (self.editais, idt[4])):
            if v:
                conj.add(v)

    def aceita(self, r, idt):
        """Pontos de semelhança; 0 significa concurso diferente."""
        if idt[2] and self.uf and idt[2] != self.uf:
            return 0
        if r["link"] not in ENDERECOS and any(x["link"] == r["link"] for x in self.itens):
            return 9
        if idt[4] and self.editais and idt[4] not in self.editais:
            return 0
        if idt[3] and self.classes and not idt[3] & self.classes:
            return 0
        iguais = vagas_parecidas(numeros_vagas(r), self.vagas)
        # listas como o PCI mostram cada concurso uma vez: dois itens da mesma lista são concursos diferentes
        if r["peso"] >= 3 and r["fim"] and iguais is not True and any(
                x["veiculo"] == r["veiculo"] and x["fim"] and x["link"] != r["link"] for x in self.itens):
            return 0
        pontos = 1 + 2 * bool(idt[3] & self.classes) + 3 * bool(iguais)
        if r["fim"] and self.fins:
            if r["fim"] in self.fins:
                return pontos + 5
            if r["inicio"] and r["inicio"] in self.inicios:
                return pontos + 4
            perto = min(_dias(r["fim"], f) for f in self.fins)
            if perto > 45 or iguais is False or (perto > 10 and not iguais):
                return 0
            return pontos + 2
        if self.fins and r["situacao"] in PREVISTOS and max(self.fins) < (date.today() - timedelta(days=30)).isoformat():
            return 0  # o concurso antigo fechou; esta notícia já fala do próximo
        if iguais is False:
            nv = numeros_vagas(r)
            if vagas_parecidas(nv, self.vagas, 3) is False and min(max(nv), max(self.vagas)) >= 50:
                return 0
        return pontos


def agrupar(linhas):
    """Lista de linhas de todos os sites -> (lista de Grupos com nome, notícias gerais)."""
    por_orgao, gerais = defaultdict(list), []
    for r in linhas:
        idt = identificar(r)
        if idt:
            por_orgao[idt[0]].append((r, idt))
        else:
            gerais.append(r)
    # "Concurso Serrinha" -> mesma coisa que "Prefeitura de Serrinha"
    for ch in [c for c in por_orgao if c.startswith("x:")]:
        if "mun:" + ch[2:] in por_orgao:
            por_orgao["mun:" + ch[2:]] += por_orgao.pop(ch)
    saida = []
    for chave, itens in por_orgao.items():
        nomes = Counter(i[1][1] for i in itens)
        ufs = {i[1][2] for i in itens if i[1][2]}
        if len(ufs) == 1:  # manchete sem estado herda o único estado conhecido
            u = next(iter(ufs))
            itens = [(r, (i[0], i[1], u, i[3], i[4])) for r, i in itens]
        itens.sort(key=lambda x: (not x[0]["fim"], -x[0]["peso"], not x[0]["vagas"], x[0]["publicado"] == "", x[0]["concurso"]))
        grupos, sobras = [], []
        for r, idt in itens:
            notas = [(g.aceita(r, idt), -i) for i, g in enumerate(grupos)]
            melhor = max(notas, default=(0, 0))
            if melhor[0] > 0:
                grupos[-melhor[1]].por(r, idt)
            elif r["peso"] >= 2 or r["fim"] or r["vagas"] or r["situacao"]:
                g = Grupo()
                g.por(r, idt)
                grupos.append(g)
            else:
                sobras.append((r, idt))
        for r, idt in sobras:  # manchetes vagas só entram se já existir um concurso daquele órgão
            melhor = max(((g.aceita(r, idt), -i) for i, g in enumerate(grupos)), default=(0, 0))
            grupos[-melhor[1]].por(r, idt) if melhor[0] > 0 else gerais.append(r)
        nome = nomes.most_common(1)[0][0]
        for g in grupos:
            g.chave, g.nome, g.irmaos = chave, nome, len(grupos)
            saida.append(g)
    return saida, gerais


def _votar(candidatos):
    """candidatos: [(valor, peso, site)] -> (vencedor, sites que confirmam, [(outro valor, sites)])."""
    votos, sites = Counter(), defaultdict(set)
    for v, p, s in candidatos:
        if v and s not in sites[v]:
            votos[v] += p
            sites[v].add(s)
    if not votos:
        return "", [], []
    ordem = sorted(votos, key=lambda v: (votos[v], str(v)), reverse=True)
    return ordem[0], sorted(sites[ordem[0]]), [(v, sorted(sites[v])) for v in ordem[1:]]


def _maior_numero(t):
    ns = []
    for n, mil in re.findall(r"(\d[\d.]*(?:,\d+)?)(\s*mil\b)?", t):
        try:
            ns.append(float(n.replace(".", "").replace(",", ".")) * (1000 if mil else 1))
        except ValueError:
            pass
    return max(ns, default=0)


NIVEIS = [("Fundamental", r"fundamental|todos os niveis|alfabetizad"), ("Médio", r"medio|todos os niveis"),
          ("Técnico", r"tecnico"), ("Superior", r"superior|graduacao|todos os niveis")]


def consolidar(g, detalhes):
    """Transforma um grupo de linhas em um concurso pronto para mostrar."""
    hoje = date.today().isoformat()
    lidos = [(r, detalhes.get(r["link"], {}).get("campos", {})) for r in g.itens]
    recentes = sorted(g.itens, key=lambda r: r["publicado"], reverse=True)

    def juntar(campo, minimo=0):
        c = [(r[campo], r["peso"], r["veiculo"]) for r, _ in lidos if r.get(campo) and r["peso"] >= minimo]
        return c + [(d[campo], 2, r["veiculo"]) for r, d in lidos if d.get(campo)]

    prazos = juntar("fim")
    fim, conf, outros = _votar(prazos)
    prorrogou = next((r for r in recentes if re.search(r"prorrog|reab|estend", sem_acento(r["concurso"]))
                      and "contrato" not in sem_acento(r["concurso"])), None)
    if prorrogou and prazos:  # depois de uma prorrogação, vale a data mais distante
        novo = max(p[0] for p in prazos)
        if novo != fim:
            conf = sorted({p[2] for p in prazos if p[0] == novo})
            outros = [(fim, [])] + [o for o in outros if o[0] != novo]
            fim = novo
    inicio = _votar([c for c in juntar("inicio") if not fim or c[0] <= fim])[0]

    vagas = [(max(numeros_vagas(r)), r["peso"], r["veiculo"]) for r in g.itens if numeros_vagas(r)]
    nv = _votar(vagas)[0]
    texto_vagas = next((r["vagas"] for r, _ in sorted(lidos, key=lambda x: -x[0]["peso"])
                        if numeros_vagas(r) and max(numeros_vagas(r)) == nv), "") if nv else ""
    if texto_vagas and not re.search(r"vaga|oportun", texto_vagas, re.I):
        texto_vagas += " vagas"
    if not texto_vagas and any("reserva" in r["vagas"].lower() for r in g.itens):
        texto_vagas = "Cadastro de reserva"
    sal = max(((_maior_numero(r["salario"]), r["peso"]) for r in g.itens if 1000 <= _maior_numero(r["salario"]) < 60000),
              key=lambda x: (x[1] >= 2, x[0]), default=(0, 0))[0]
    nivel_txt = sem_acento(" ".join(r["escolaridade"] + " " + r["concurso"] for r in g.itens))
    niveis = [n for n, p in NIVEIS if re.search(p, nivel_txt)]
    if not niveis:
        niveis = [n for n, _ in NIVEIS if any(n in d.get("niveis", []) for _, d in lidos)]
    banca = _votar([(re.sub(r"^(Funda[çc][ãa]o|Instituto) (?=CETAP|FGV)", "", b), p, s) for b, p, s in juntar("banca")])[0]

    # Situação: datas mandam; sem data, vale a fonte mais confiável e, entre notícias, a maioria
    susp = next((r for r in recentes if r["situacao"] == SUSPENSA or re.search(r"\bsuspens|\bsuspende", sem_acento(r["concurso"]))), None)
    if susp and any(re.search(r"retom|libera|reabr|volta", sem_acento(r["concurso"])) and r["publicado"] >= susp["publicado"]
                    for r in recentes):
        susp = None
    if susp and not (susp["peso"] >= 2 or susp["publicado"] >= (date.today() - timedelta(days=45)).isoformat()):
        susp = None
    if susp:
        sit = SUSPENSA
    elif fim and fim < hoje:
        sit = ENCERRADA
    elif inicio > hoje or (fim and any(r["situacao"] == EM_BREVE for r in g.itens)):
        sit = EM_BREVE
    elif fim:
        sit = ABERTA
    else:
        sits = _votar([(r["situacao"], r["peso"], r["veiculo"]) for r in g.itens if r["situacao"] and r["situacao"] != EM_BREVE])
        sit = sits[0] or NOTICIA

    prova = _votar([p for p in juntar("prova") if not fim or p[0] > fim])[0]
    nome = g.nome
    if g.chave.startswith("x:") and g.uf and " " not in nome and "-" not in nome:
        nome += "-" + g.uf  # "CRC" -> "CRC-PE"
    if g.irmaos > 1 or g.chave.startswith("mun:"):
        extra = [n for c, n, _ in CLASSES if c in g.classes and c != "saude"][:2]
        if extra and sem_acento(extra[0]) not in sem_acento(nome):
            nome += ": " + " e ".join(extra)
    if g.irmaos > 1 and g.editais:
        nome += f" (edital {sorted(g.editais)[0]})"
    oficiais = [d["oficial"] for _, d in lidos if d.get("oficial")] + [r["link"] for r in g.itens if r["peso"] == 5]
    links = {}
    for r in sorted(g.itens, key=lambda r: (r["peso"], r["publicado"]), reverse=True):
        links.setdefault(r["link"], {"site": r["veiculo"], "titulo": r["concurso"], "link": r["link"],
                                     "data": r["publicado"], "oficial": r["peso"] == 5})
    cargos = max((r["cargos"] for r in g.itens), key=len, default="")
    perfil = sem_acento(" ".join([r["concurso"] + " " + r["cargos"] for r in g.itens])) + " "
    if any(sem_acento(p) in perfil for p in PERFIL_SIM):
        serve = "sim"
    elif any(sem_acento(p) in sem_acento(nome + " " + cargos) for p in PERFIL_NAO) and "Médio" not in niveis:
        serve = "nao"
    else:
        serve = "sim" if "Médio" in niveis else "talvez"
    base = g.chave if g.irmaos == 1 else "|".join([g.chave, g.uf, fim or ",".join(sorted(g.classes)), ",".join(sorted(g.editais)), str(nv)])
    return {
        "id": hashlib.md5(base.encode()).hexdigest()[:12], "chave": g.chave, "nome": nome, "uf": g.uf or "", "situacao": sit,
        "inicio": inicio, "fim": fim, "confirmam": conf, "divergem": [[v, s] for v, s in outros if v and s][:3],
        "prorrogado": bool(prorrogou), "vagas": texto_vagas, "nvagas": nv or 0, "salario": sal, "niveis": niveis,
        "cargos": cargos, "banca": banca, "taxa": _votar(juntar("taxa"))[0], "prova": prova,
        "edital": next((d["edital"] for _, d in lidos if d.get("edital")), ""), "oficial": oficiais[0] if oficiais else "",
        "noticias": list(links.values()), "sites": len({x["site"] for x in links.values()}),
        "ultima": max((r["publicado"] for r in g.itens), default=""), "serve": serve,
        "lidas": sum(1 for r in g.itens if r["link"] in detalhes),
    }


# =====================================================================
# 9. BUSCA PROFUNDA  -  abre as páginas e completa o que falta
# =====================================================================
BANCAS = [("FGV", r"\bfgv\b|getulio vargas", "conhecimento.fgv.br"), ("Cebraspe", r"\bcebraspe\b", "cebraspe.org.br"),
          ("FCC", r"\bfcc\b|carlos chagas", "concursosfcc.com.br"), ("Vunesp", r"\bvunesp\b", "vunesp.com.br"),
          ("Cesgranrio", r"\bcesgranrio\b", "cesgranrio.org.br"), ("Instituto AOCP", r"instituto aocp|\baocp\b", "institutoaocp.org.br"),
          ("Fadesp", r"\bfadesp\b", "fadesp.org.br"), ("CETAP", r"\bcetap\b", "fundacaocetap.com.br"),
          ("Quadrix", r"\bquadrix\b", "quadrix.org.br"), ("Consulpam", r"\bconsulpam\b", "consulpam.com.br"),
          ("Consulplan", r"\bconsulplan\b", "consulplan"), ("IBFC", r"\bibfc\b", "ibfc.org.br"), ("Idecan", r"\bidecan\b", "idecan.org.br"),
          ("IBAM", r"\bibam\b", "ibam"), ("Instituto Access", r"instituto access|\baccess\b", "access.org.br"),
          ("Instituto Avalia", r"instituto avalia\b", "avalia.org.br"), ("Selecon", r"\bselecon\b", "selecon.org.br"),
          ("IADES", r"\biades\b", "iades.com.br"), ("Fundatec", r"\bfundatec\b", "fundatec.org.br"), ("FUNDEP", r"\bfundep\b", "gestaodeconcursos"),
          ("IDCAP", r"\bidcap\b", "idcap.org.br"), ("Igeduc", r"\bigeduc\b", "igeduc.org.br"), ("Ágata", r"agata concursos", "agata"),
          ("IBGP", r"\bibgp\b", "ibgp"), ("Objetiva", r"objetiva concursos", "objetivas.com.br"), ("UniRV", r"\bunirv\b", "unirv")]
BANCAS = [(n, re.compile(p), h) for n, p, h in BANCAS]
_D = r"(\d{1,2}/\d{1,2}(?:/\d{4})?)"
_ENTRE = r"(?:,? ?(?:as |a partir d[ae]s? |das )?\d{1,2}\s?h(?:oras)?(?:\s?\d{2})?(?:min)?)?(?: ?\([^)]{0,20}\))?(?: do dia)?"
RE_PERIODO = re.compile(r"(?:de |entre |dia |do dia |: ?)?(\d{1,2}(?:/\d{1,2})?(?:/\d{4})?)" + _ENTRE + r" (?:a|ate|e) (?:as \d{1,2}h? ?(?:de |do dia )?)?(?:o )?(?:dia )?" + _D)
RE_ATE = re.compile(r"(?:ate|encerram?(?:-se)?|terminam?|prazo final)[^.;]{0,45}?" + _D)


def _data(t, base):
    p = [int(x) for x in t.split("/")]
    try:
        if len(p) == 3:
            return date(p[2], p[1], p[0])
        d = date(base.year, p[1], p[0])
        return d.replace(year=d.year + 1) if d < base - timedelta(days=90) else d
    except (ValueError, IndexError):
        return None


def ler_detalhes(texto, url, publicado=""):
    """Extrai de uma página de notícia: período de inscrição, prova, taxa, banca, escolaridade e links oficiais."""
    raiz = ler_html(texto)
    corpo = max(raiz.todos("article", "main") or [raiz], key=lambda x: len(x.texto()))
    t = datas_em_numeros(corpo.texto()).replace("1º", "1")
    fim_texto = re.compile(r"leia tambem|veja tambem|noticias relacionadas|leia mais:|mais lidas|provas relacionadas").search(t, 700)
    t = t[:fim_texto.start()] if fim_texto else t
    base = date.fromisoformat(publicado) if publicado else date.today()
    campos, votos, inicios = {}, Counter(), {}
    for m in re.finditer(r"inscric\w+|inscrever|cadastros? (?:devem|pode)", t):
        j = t[m.start(): m.start() + 230]
        if re.search(r"isenc|prova objetiva", j[:60]):
            continue
        p = RE_PERIODO.search(j)
        a = RE_ATE.search(j)
        if p and (not a or p.start() <= a.start()):
            fim = _data(p.group(2), base)
            ini = p.group(1)
            if fim:
                if "/" not in ini:
                    ini += f"/{fim.month}"
                ini = _data(ini if ini.count("/") == 2 else f"{ini}/{fim.year}", base)
                if ini and ini > fim:
                    ini = ini.replace(year=ini.year - 1)
                votos[fim] += 2
                if ini:
                    inicios[fim] = ini
        elif a:
            fim = _data(a.group(1), base)
            if fim:
                votos[fim] += 1
    if votos:
        fim = max(votos, key=lambda d: (votos[d], d))
        if date.today() - timedelta(days=200) < fim < date.today() + timedelta(days=300):
            campos["fim"] = fim.isoformat()
            if fim in inicios:
                campos["inicio"] = inicios[fim].isoformat()
    provas = Counter()
    for m in re.finditer(r"provas?\b[^.;]{0,130}?(\d{1,2}/\d{1,2}(?:/\d{4})?)", t):
        if not re.search(r"inscri|isenc|taxa|recurso|gabarito|resultado", m.group(0)):
            d = _data(m.group(1), base)
            if d and d.isoformat() > campos.get("fim", ""):
                provas[d.isoformat()] += 1
    if provas:
        campos["prova"] = provas.most_common(1)[0][0]
    taxas = sorted({x for m in re.finditer(r"taxas?\b[^.;]{0,20}(?:[^;]{0,110})", t)
                    for x in re.findall(r"r\$ ?(\d{2,3}(?:,\d{2})?)(?!\d|\.\d)", m.group(0))},
                   key=lambda x: float(x.replace(",", ".")))
    if taxas:
        campos["taxa"] = "R$ " + taxas[0] + (f" a R$ {taxas[-1]}" if len(taxas) > 1 else "")
    bancas = Counter()
    for n, p, _ in BANCAS:
        for m in p.finditer(t):
            perto = t[max(0, m.start() - 110): m.end() + 90]
            bancas[n] += 3 if re.search(r"banca|organiza|inscri|site d|portal d|responsavel", perto) else 0
    if bancas and bancas.most_common(1)[0][1]:
        campos["banca"] = bancas.most_common(1)[0][0]
    niveis = [n for n, p in [("Fundamental", r"(?:nivel|ensino) fundamental"), ("Médio", r"(?:nivel|ensino) medio|niveis medio"),
                             ("Técnico", r"(?:nivel|ensino|curso) tecnico"), ("Superior", r"(?:nivel|ensino) superior|graduacao|e superior")]
              if re.search(p, t)]
    if niveis:
        campos["niveis"] = niveis
    proprio = urllib.parse.urlsplit(url).netloc
    for a in corpo.todos("a"):
        h = urllib.parse.urljoin(url, a.attrs.get("href") or "")
        host = urllib.parse.urlsplit(h).netloc
        if not h.startswith("http"):
            continue
        if re.search(r"\.pdf($|\?)", h, re.I) and re.search(r"edital", sem_acento(a.texto() + h)):
            campos.setdefault("edital", h)
        if host != proprio and any(b[2] in host for b in BANCAS):
            campos.setdefault("oficial", h)
    return campos


# =====================================================================
# 10. DADOS E ATUALIZAÇÃO
# =====================================================================
CONCURSOS_NO_BUSCADOR = 40   # quantos concursos (Pará e nacionais) são pesquisados um a um em cada atualização
agora = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")


class Painel:
    def __init__(self):
        self.trava = threading.RLock()
        self.d = self.carregar()
        self.versao, self.cache = 1, (0, None)
        self.sem_internet = False
        self.passo = {"ativo": False, "fase": "", "feito": 0, "total": 0}

    # ---------- arquivo ----------
    @staticmethod
    def carregar():
        base = {"linhas": {}, "status": {}, "detalhes": {}, "favoritos": [], "historico": {}, "avisos": [], "quando": ""}
        try:
            with open(ARQ_DADOS, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("linhas"), dict):
                base.update(d)
        except (OSError, ValueError):
            pass
        nomes = {f[0] for f in FONTES}
        base["linhas"] = {k: v for k, v in base["linhas"].items() if k in nomes or k.startswith("Busca: ")}
        return base

    def salvar(self):
        with self.trava:
            texto = json.dumps(self.d, ensure_ascii=False)
        try:
            with open(ARQ_DADOS + ".tmp", "w", encoding="utf-8") as f:
                f.write(texto)
            os.replace(ARQ_DADOS + ".tmp", ARQ_DADOS)
        except OSError as e:
            print("Não consegui salvar os dados:", e)

    def mudou(self):
        self.versao += 1

    # ---------- visão pronta para a tela ----------
    def visao(self):
        with self.trava:
            chave = (self.versao, date.today())
            if self.cache[0] == chave:
                return self.cache[1]
            linhas = [r for v in self.d["linhas"].values() for r in v]
            grupos, gerais = agrupar(linhas)
            lista = [consolidar(g, self.d["detalhes"]) for g in grupos]
            limite = (date.today() - timedelta(days=60)).isoformat()
            lista = [c for c in lista if not (c["fim"] and c["fim"] < limite)]
            nomes = Counter(c["nome"] for c in lista)
            for c in lista:  # concursos diferentes do mesmo órgão ganham um complemento no nome
                if nomes[c["nome"]] > 1:
                    c["nome"] += f" ({c['vagas'] or ('até ' + c['fim'][8:] + '/' + c['fim'][5:7] if c['fim'] else c['situacao'].lower())})"
            por_chave = Counter(c["chave"] for c in lista)
            for c in lista:
                c["favorito"] = any(f["id"] == c["id"] or (f["chave"] == c["chave"] and (f["fim"] == c["fim"] or por_chave[c["chave"]] == 1))
                                    for f in self.d["favoritos"])
                h = self.d["historico"].get(c["id"], {})
                c["novo"] = bool(h.get("visto")) and h["visto"] >= (date.today() - timedelta(days=2)).isoformat()
            vistos, noticias = set(), []
            for r in sorted(gerais, key=lambda r: r["publicado"], reverse=True):
                k = sem_acento(r["concurso"])[:60]
                if k not in vistos:
                    vistos.add(k)
                    noticias.append({"titulo": r["concurso"], "link": r["link"], "site": r["veiculo"], "data": r["publicado"], "uf": r["uf"]})
            self.cache = (chave, {"concursos": lista, "noticias": noticias[:300], "lidas": len(linhas)})
            return self.cache[1]

    def estado(self):
        v = self.visao()
        with self.trava:
            sites = [{"nome": f[0], "url": f[1] if f[4] != "Buscador" else f[1].replace("&format=rss", ""), "grupo": f[4],
                      **self.d["status"].get(f[0], {"n": 0, "msg": "Ainda não consultado", "ok": None})} for f in FONTES]
            sites += [{"nome": n, "url": u, "grupo": "Só pelo navegador", "n": 0, "ok": None,
                       "msg": "Este site não permite leitura automática. Clique para abrir"} for n, u in SITES_MANUAIS]
            return {**v, "sites": sites, "quando": self.d["quando"], "passo": dict(self.passo), "versao": self.versao,
                    "avisos": self.d["avisos"][:30], "hoje": date.today().isoformat(), "ufs": UFS}

    # ---------- busca ----------
    def _paralelo(self, fase, funcao, itens, juntos=10):
        with self.trava:
            self.passo.update(fase=fase, feito=0, total=len(itens))

        def um(x):
            try:
                funcao(x)
            finally:
                with self.trava:
                    self.passo["feito"] += 1
        with ThreadPoolExecutor(juntos) as ex:
            list(ex.map(um, itens))

    def _fonte(self, f):
        try:
            linhas, erro = consultar(f), None
        except Exception as e:  # um site com problema não derruba os outros
            linhas, erro = None, explicar_erro(e)
        with self.trava:
            antigas = len(self.d["linhas"].get(f[0], []))
            if erro or (not linhas and f[2] != "rss"):
                msg = erro or "A página abriu, mas nenhum concurso foi reconhecido"
                self.d["status"][f[0]] = {"n": antigas, "ok": False, "msg": msg + (". Usando a consulta anterior" if antigas else "")}
            else:
                self.d["linhas"][f[0]] = linhas
                self.d["status"][f[0]] = {"n": len(linhas), "ok": True, "msg": "Lido em " + datetime.now().strftime("%d/%m às %H:%M")}
                self.mudou()

    def _pagina(self, item):
        link, publicado = item
        try:
            campos = ler_detalhes(baixar(link)[1], link, publicado)
        except Exception:  # sem resposta: fica com o que já tinha sido lido desta página
            campos = self.d["detalhes"].get(link, {}).get("campos", {})
        with self.trava:
            self.d["detalhes"][link] = {"em": agora(), "campos": campos}
            self.mudou()

    def _no_buscador(self, c):
        """Pesquisa um concurso pelo nome e guarda só o que for mesmo daquele órgão."""
        nome = re.sub(r":.*|\(.*?\)", "", c["nome"]).strip()
        uf = UFS.get(c["uf"], "") if c["uf"] != "BR" else ""
        achados = []
        for q in (f"concurso {nome} {uf}".strip(), f"concurso {nome} inscrições vagas"):
            try:
                achados += consultar(("Busca: " + nome, endereco_bing(q), "rss", "", "Buscador", 1))
            except Exception:
                continue
        unicos = {r["link"]: r for r in achados if (i := identificar(r)) and (
            i[0] == c["chave"] or i[0].split(":")[-1] == c["chave"].split(":")[-1])}
        with self.trava:
            if unicos:
                self.d["linhas"]["Busca: " + nome] = list(unicos.values())
                self.mudou()

    def _paginas_de(self, concursos, por_concurso=3, forcar=False):
        ontem = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
        saida, vistos = [], set()
        for c in concursos:
            n = 0
            for x in c["noticias"]:
                if x["link"] in ENDERECOS or x["link"] in vistos or n >= por_concurso:
                    continue
                lido = self.d["detalhes"].get(x["link"])
                if lido and lido["em"] > ontem and not forcar:
                    n += bool(lido["campos"])
                    continue
                vistos.add(x["link"])
                saida.append((x["link"], x["data"]))
                n += 1
        return saida

    def _prioridade(self):
        def falta(c):
            return sum(not c[k] for k in ("fim", "prova", "taxa", "banca", "niveis"))
        vivos = [c for c in self.visao()["concursos"] if c["situacao"] not in (ENCERRADA, NOTICIA)]
        ordem = {"PA": 0, "BR": 1, "": 2}
        return sorted(vivos, key=lambda c: (not c["favorito"], ordem.get(c["uf"], 3), not c["fim"], -falta(c), c["fim"]))

    def _exclusivo(self, funcao):
        with self.trava:
            if self.passo["ativo"]:
                return False
            self.passo.update(ativo=True, fase="Começando", feito=0, total=0)

        def rodar():
            try:
                funcao()
            except Exception as e:
                print("Erro na busca:", type(e).__name__, e)
            finally:
                self.salvar()
                with self.trava:
                    self.passo.update(ativo=False, fase="")
                    self.mudou()
        threading.Thread(target=rodar, daemon=True).start()
        return True

    def atualizar(self):
        def tudo():
            self._paralelo("Lendo os sites", self._fonte, FONTES, 12)
            self.sem_internet = not any(s.get("ok") for s in self.d["status"].values())
            if self.sem_internet:
                return  # mantém os dados salvos como estão
            alvo = [c for c in self._prioridade() if c["favorito"] or c["uf"] in ("PA", "BR")][:CONCURSOS_NO_BUSCADOR]
            self._paralelo("Pesquisando cada concurso no G1, R7 e outros jornais", self._no_buscador, alvo, 3)
            self._paralelo("Abrindo as páginas para confirmar prazo, prova e taxa", self._pagina,
                           self._paginas_de(self._prioridade())[:PAGINAS_POR_BUSCA], 10)
            with self.trava:
                if any(s.get("ok") for s in self.d["status"].values()):
                    self.d["quando"] = agora()
                self._faxina()
                self._comparar()
        return self._exclusivo(tudo)

    def aprofundar(self, ident):
        c = next((c for c in self.visao()["concursos"] if c["id"] == ident), None)

        def um():
            if c:
                self._paralelo("Pesquisando em todos os jornais", self._no_buscador, [c], 1)
                novo = [x for x in self.visao()["concursos"] if x["chave"] == c["chave"]]
                self._paralelo("Abrindo as páginas encontradas", self._pagina, self._paginas_de(novo, 12, True), 8)
        return bool(c) and self._exclusivo(um)

    def buscar(self, q):
        q = limpar(q)[:80]
        palavras = [p for p in sem_acento(q).split() if len(p) > 2 and p not in ("concurso", "prefeitura", "para", "edital", "vagas")]

        def achar():
            achados = {}

            def uma(consulta):
                try:
                    for r in consultar(("Busca: " + q, endereco_bing(consulta), "rss", "", "Buscador", 1)):
                        if all(p in sem_acento(r["concurso"] + " " + r["datas"]) for p in palavras):
                            achados[r["link"]] = r
                except Exception as e:
                    print("Busca:", explicar_erro(e))
            self._paralelo("Pesquisando em todos os jornais", uma, [
                f"concurso {q}", f"concurso {q} edital inscrições", f"concurso {q} site:g1.globo.com", f"concurso {q} site:r7.com",
                f"concurso {q} site:pciconcursos.com.br", f"concurso {q} banca vagas"], 2)
            with self.trava:
                if achados:
                    self.d["linhas"]["Busca: " + q] = list(achados.values())
                    self.mudou()
            alvo = [c for c in self.visao()["concursos"] if any(x["link"] in achados for x in c["noticias"])]
            self._paralelo("Abrindo as páginas encontradas", self._pagina, self._paginas_de(alvo, 6)[:40], 8)
        return bool(palavras) and self._exclusivo(achar)

    def _faxina(self):
        velho = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M")
        self.d["detalhes"] = {k: v for k, v in self.d["detalhes"].items() if v["em"] > velho}
        limite = (date.today() - timedelta(days=DIAS_NOTICIA)).isoformat()
        for k in [k for k in self.d["linhas"] if k.startswith("Busca: ")]:
            self.d["linhas"][k] = [r for r in self.d["linhas"][k] if r["publicado"] >= limite]
            if not self.d["linhas"][k]:
                del self.d["linhas"][k]
        self.mudou()

    def _comparar(self):
        """Compara com a atualização anterior e anota o que mudou."""
        hist, hoje = self.d["historico"], date.today().isoformat()
        primeira = not hist
        for c in self.visao()["concursos"]:
            h = hist.get(c["id"])
            if h and (c["uf"] in ("PA", "BR") or c["favorito"]):
                texto = ""
                if h["fim"] and c["fim"] and h["fim"] != c["fim"] and c["fim"] >= hoje:
                    br = lambda x: f"{x[8:]}/{x[5:7]}/{x[:4]}"
                    texto = f"Prazo mudou de {br(h['fim'])} para {br(c['fim'])}"
                elif h["sit"] != c["situacao"] and c["situacao"] in (ABERTA, EM_BREVE, EDITAL, SUSPENSA):
                    texto = f"Agora: {c['situacao'].lower()}"
                if texto:
                    self.d["avisos"].insert(0, {"id": c["id"], "nome": c["nome"], "texto": texto, "data": hoje})
            hist[c["id"]] = {"fim": c["fim"], "sit": c["situacao"], "visto": h["visto"] if h else ("" if primeira else hoje), "em": hoje}
        velho = (date.today() - timedelta(days=90)).isoformat()
        self.d["historico"] = {k: v for k, v in hist.items() if v["em"] > velho}
        self.d["avisos"] = self.d["avisos"][:60]
        self.mudou()

    def favoritar(self, ident):
        with self.trava:
            c = next((c for c in self.visao()["concursos"] if c["id"] == ident), None)
            if not c:
                return False
            if c["favorito"]:
                self.d["favoritos"] = [f for f in self.d["favoritos"] if not (f["id"] == ident or f["chave"] == c["chave"])]
            else:
                self.d["favoritos"].append({"id": ident, "chave": c["chave"], "fim": c["fim"]})
            self.mudou()
        self.salvar()
        return True

    def planilha(self, ids):
        def seguro(v):  # impede que o Excel trate um texto da internet como fórmula
            v = str(v)
            return "'" + v if v[:1] in ("=", "+", "-", "@") else v
        br = lambda x: f"{x[8:]}/{x[5:7]}/{x[:4]}" if x else ""
        todos = {c["id"]: c for c in self.visao()["concursos"]}
        saida = io.StringIO()
        w = csv.writer(saida, delimiter=";")
        w.writerow(["Concurso", "Abrangência", "Situação", "Inscrições de", "Inscrições até", "Prova", "Vagas", "Salário até",
                    "Escolaridade", "Taxa", "Banca", "Sites que noticiam", "Site oficial", "Edital", "Notícia principal"])
        for c in (todos[i] for i in ids if i in todos):
            w.writerow([seguro(x) for x in [
                c["nome"], "Nacional" if c["uf"] == "BR" else UFS.get(c["uf"], ""), c["situacao"], br(c["inicio"]), br(c["fim"]),
                br(c["prova"]), c["vagas"], f"{c['salario']:.2f}".replace(".", ",") if c["salario"] else "", ", ".join(c["niveis"]),
                c["taxa"], c["banca"], c["sites"], c["oficial"], c["edital"], c["noticias"][0]["link"]]])
        return saida.getvalue()


# =====================================================================
# 11. JANELA (TKINTER)
# =====================================================================
COR = {"fundo": "#eef2f1", "papel": "#ffffff", "tinta": "#14231f", "suave": "#55665f", "linha": "#d8e0dd", "verde": "#0b6b55",
       "verde2": "#dff0ea", "ambar": "#8a5a00", "ambar2": "#fbeecb", "verm": "#a8291c", "verm2": "#fbe1dc",
       "azul": "#23528a", "azul2": "#e0eaf6", "cinza2": "#e2e8e5"}
SITS = ["Abertos", "Abrem em breve", "Previstos", "Encerrados", "Tudo"]
ONDES = ["Pará e nacionais", "Só Pará", "Só nacionais", "Todo o Brasil"]
NIVEL = {"Qualquer escolaridade": "", "Nível médio": "Médio", "Nível técnico": "Técnico", "Nível superior": "Superior",
         "Nível fundamental": "Fundamental"}
COLS = [  # (id, título, largura, alinhamento, estica)
    ("fav", "★", 36, "center", False), ("fim", "Prazo", 92, "center", False), ("dias", "Faltam", 100, "center", False),
    ("nome", "Concurso", 200, "w", True), ("onde", "Onde", 92, "w", False), ("vagas", "Vagas", 96, "w", False),
    ("salario", "Salário até", 90, "e", False), ("nivel", "Escolaridade", 122, "w", False), ("sites", "Sites", 48, "center", False)]


def data_br(d):
    return f"{d[8:]}/{d[5:7]}/{d[:4]}" if d else ""


def dinheiro(v):
    return "R$ " + f"{round(v):,}".replace(",", ".") if v else ""


def nome_onde(uf):
    return "Nacional" if uf == "BR" else UFS.get(uf, "Não informado")


def tipo_de(c):
    s = c["situacao"]
    return ("Abertos" if s in (ABERTA, EDITAL) else "Abrem em breve" if s == EM_BREVE else
            "Encerrados" if s in (ENCERRADA, SUSPENSA) else "Notícias" if s == NOTICIA else "Previstos")


def faltam(c):
    """Texto da coluna 'Faltam' e a cor da linha."""
    t, hoje = tipo_de(c), date.today()
    if c["situacao"] == SUSPENSA:
        return "suspenso", "fechado"
    if t == "Encerrados":
        return "encerrado", "fechado"
    if t == "Abrem em breve":
        n = (date.fromisoformat(c["inicio"]) - hoje).days if c["inicio"] else 0
        return (f"abre em {n} dia{'s' if n > 1 else ''}" if n > 0 else "abre em breve"), "breve"
    if c["fim"]:
        n = (date.fromisoformat(c["fim"]) - hoje).days
        return ("fecha hoje" if n == 0 else "amanhã" if n == 1 else f"{n} dias"), "urgente" if n <= 7 else "aberta"
    return ("ver edital", "aberta") if t == "Abertos" else ("notícia", "") if t == "Notícias" else ("previsto", "previsto")


def passa(c, texto, sit, onde, nivel, perfil):
    if onde == ONDES[0] and c["uf"] not in ("PA", "BR", ""):
        return False
    if onde == ONDES[1] and c["uf"] != "PA" or onde == ONDES[2] and c["uf"] != "BR":
        return False
    if onde not in ONDES and UFS.get(c["uf"]) != onde:
        return False
    if nivel and nivel not in c["niveis"] or perfil and c["serve"] != "sim":
        return False
    palavras = sem_acento(texto).split()
    if palavras:
        t = sem_acento(" ".join([c["nome"], nome_onde(c["uf"]), c["uf"], c["cargos"], c["banca"], *c["niveis"],
                                 *(n["titulo"] + " " + n["site"] for n in c["noticias"])]))
        if not all(p in t for p in palavras):
            return False
    return sit == "Tudo" or tipo_de(c) == sit


ORDEM = {"fav": lambda c: not c["favorito"], "fim": lambda c: c["fim"] or c["inicio"] or "9", "dias": lambda c: c["fim"] or c["inicio"] or "9",
         "nome": lambda c: sem_acento(c["nome"]), "onde": lambda c: nome_onde(c["uf"]), "vagas": lambda c: c["nvagas"],
         "salario": lambda c: c["salario"], "nivel": lambda c: ", ".join(c["niveis"]), "sites": lambda c: c["sites"]}


def abrir_janela(painel=None, sozinho=True):
    import queue
    import tkinter as tk
    from tkinter import filedialog, font as tkfont, messagebox, ttk

    if sys.platform == "win32":  # letras nítidas em telas com zoom
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    painel = painel or Painel()

    class App:
        def __init__(self, raiz):
            self.raiz, self.e, self.sel, self.versao = raiz, None, None, -1
            self.fila, self.calculando, self.ordem, self.visiveis = queue.Queue(), False, ("fim", False), {}
            self.offline_avisado = False
            raiz.title("Painel de Concursos")
            raiz.configure(bg=COR["fundo"])
            self.px = max(1.0, raiz.winfo_fpixels("1i") / 96)
            larg, alt = min(int(1360 * self.px), raiz.winfo_screenwidth() - 40), min(int(800 * self.px), raiz.winfo_screenheight() - 90)
            raiz.geometry(f"{larg}x{alt}+20+20")
            raiz.minsize(int(900 * self.px), int(540 * self.px))
            familias = set(tkfont.families())
            self.f = next((x for x in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans", "Liberation Sans")
                           if x in familias), "TkDefaultFont")
            self.estilo()
            self.topo()
            self.corpo()
            raiz.protocol("WM_DELETE_WINDOW", self.sair)
            self.vigiar()
            if sozinho:
                self.relogio()

        # ---------- aparência ----------
        def estilo(self):
            s = ttk.Style()
            s.theme_use("clam")
            f, c = self.f, COR
            s.configure(".", background=c["fundo"], foreground=c["tinta"], font=(f, 11), bordercolor=c["linha"],
                        lightcolor=c["linha"], darkcolor=c["linha"], focuscolor=c["verde"])
            s.configure("Papel.TFrame", background=c["papel"])
            s.configure("Titulo.TLabel", background=c["papel"], font=(f, 17, "bold"))
            s.configure("Suave.TLabel", foreground=c["suave"], font=(f, 10))
            s.configure("SuaveP.TLabel", background=c["papel"], foreground=c["suave"], font=(f, 10))
            s.configure("TButton", background=c["papel"], padding=(12, 7))
            s.map("TButton", background=[("disabled", c["cinza2"]), ("active", c["verde2"])], foreground=[("disabled", c["suave"])])
            s.configure("Forte.TButton", background=c["verde"], foreground="white", font=(f, 11, "bold"))
            s.map("Forte.TButton", background=[("disabled", "#8fb0a6"), ("active", "#084f3f")], foreground=[("disabled", "white")])
            s.configure("Seg.Toolbutton", background=c["cinza2"], padding=(12, 6), relief="flat", borderwidth=0)
            s.map("Seg.Toolbutton", background=[("selected", c["verde"]), ("active", c["verde2"])],
                  foreground=[("selected", "white")])
            s.configure("TNotebook", background=c["fundo"], borderwidth=0, tabmargins=(14, 6, 14, 0))
            s.configure("TNotebook.Tab", padding=(16, 8), background=c["cinza2"], borderwidth=0)
            s.map("TNotebook.Tab", background=[("selected", c["papel"])], font=[("selected", (f, 11, "bold"))],
                  padding=[("selected", (16, 8))], expand=[("selected", (0, 0, 0, 0))])
            s.map("TCombobox", fieldbackground=[("readonly", c["papel"])], selectbackground=[("readonly", c["papel"])],
                  selectforeground=[("readonly", c["tinta"])])
            s.configure("TEntry", padding=7)
            alt = tkfont.Font(font=(f, 11)).metrics("linespace")
            s.configure("Treeview", rowheight=alt + int(14 * self.px), background=c["papel"], fieldbackground=c["papel"], borderwidth=0)
            s.configure("Treeview.Heading", font=(f, 10, "bold"), background=c["cinza2"], padding=6, relief="flat")
            s.map("Treeview", background=[("selected", c["verde"])], foreground=[("selected", "white")])
            s.configure("Horizontal.TProgressbar", background=c["verde"], troughcolor=c["cinza2"], thickness=6)
            self.raiz.option_add("*TCombobox*Listbox.font", (f, 11))

        def topo(self):
            t = ttk.Frame(self.raiz, style="Papel.TFrame", padding=(18, 12))
            t.pack(fill="x")
            esq = ttk.Frame(t, style="Papel.TFrame")
            esq.pack(side="left")
            ttk.Label(esq, text="Painel de Concursos", style="Titulo.TLabel").pack(anchor="w")
            self.quando = ttk.Label(esq, text="Abrindo os dados salvos", style="SuaveP.TLabel")
            self.quando.pack(anchor="w")
            self.bt = ttk.Button(t, text="Atualizar agora", style="Forte.TButton", command=self.atualizar)
            self.bt.pack(side="right")
            self.btb = ttk.Button(t, text="Buscar na internet", command=self.buscar)
            self.btb.pack(side="right", padx=(8, 12))
            self.q = tk.StringVar()
            ttk.Label(t, text="Buscar", style="SuaveP.TLabel").pack(side="left", padx=(28, 8))
            e = self.entrada = ttk.Entry(t, textvariable=self.q, font=(self.f, 12))
            e.pack(side="left", fill="x", expand=True)
            e.bind("<Return>", lambda _: self.buscar())
            e.bind("<Escape>", lambda _: self.q.set(""))
            self._espera = None
            self.q.trace_add("write", lambda *_: self.adiar())
            self.fr_passo = ttk.Frame(self.raiz, padding=(18, 6))
            self.passo = ttk.Label(self.fr_passo, text="", style="Suave.TLabel")
            self.passo.pack(anchor="w")
            self.barra = ttk.Progressbar(self.fr_passo, style="Horizontal.TProgressbar")
            self.barra.pack(fill="x", pady=(4, 0))

        def tabela(self, pai, colunas):
            q = ttk.Frame(pai)
            q.rowconfigure(0, weight=1)
            q.columnconfigure(0, weight=1)
            tv = ttk.Treeview(q, columns=[c[0] for c in colunas], show="headings", selectmode="browse")
            v, h = ttk.Scrollbar(q, orient="vertical", command=tv.yview), ttk.Scrollbar(q, orient="horizontal", command=tv.xview)

            def mostrar_h(a, b):  # a barra de baixo só aparece quando precisa
                h.grid_remove() if float(a) <= 0 and float(b) >= 1 else h.grid(row=1, column=0, sticky="ew")
                h.set(a, b)
            tv.configure(yscrollcommand=v.set, xscrollcommand=mostrar_h)
            tv.grid(row=0, column=0, sticky="nsew")
            v.grid(row=0, column=1, sticky="ns")
            for c, t, w, a, estica in colunas:
                tv.heading(c, text=t, anchor=a)
                tv.column(c, width=int(w * self.px), minwidth=int(min(w, 200 if estica else w) * self.px), anchor=a, stretch=estica)
            return q, tv

        def corpo(self):
            self.abas = ttk.Notebook(self.raiz)
            self.abas.pack(fill="both", expand=True)
            self.ac = ttk.Frame(self.abas, padding=(14, 10))
            self.abas.add(self.ac, text="Concursos")
            self.abas.bind("<<NotebookTabChanged>>", lambda _: self.trocou_aba())
            # a aba "Acompanhando" usa a mesma tabela, por isso é um quadro vazio que a recebe
            self.af, self.an, self.asi = (ttk.Frame(self.abas, padding=(14, 10)) for _ in range(3))
            self.abas.add(self.af, text="Acompanhando")
            self.abas.add(self.an, text="Outras notícias")
            self.abas.add(self.asi, text="Sites consultados")

            self.sit, self.onde = tk.StringVar(value=SITS[0]), tk.StringVar(value=ONDES[0])
            self.uf, self.nivel, self.perfil = tk.StringVar(value="Outro estado"), tk.StringVar(value="Qualquer escolaridade"), tk.BooleanVar()
            self.filtros = ttk.Frame(self.ac)
            self.filtros.pack(fill="x")
            f1, f2 = ttk.Frame(self.filtros), ttk.Frame(self.filtros)
            f1.pack(fill="x")
            f2.pack(fill="x", pady=(8, 0))
            self.bsit = {}
            for s in SITS:
                self.bsit[s] = ttk.Radiobutton(f1, text=s, value=s, variable=self.sit, style="Seg.Toolbutton", command=self.mostrar)
                self.bsit[s].pack(side="left", padx=(0, 2))
            for o in ONDES:
                ttk.Radiobutton(f2, text=o, value=o, variable=self.onde, style="Seg.Toolbutton",
                                command=lambda: (self.uf.set("Outro estado"), self.mostrar())).pack(side="left", padx=(0, 2))
            for var, ops, larg in ((self.uf, ["Outro estado"] + sorted(UFS.values(), key=sem_acento), 19),
                                   (self.nivel, list(NIVEL), 21)):
                c = ttk.Combobox(f2, textvariable=var, values=ops, width=larg, state="readonly")
                c.pack(side="left", padx=(12, 0), ipady=4)
                c.bind("<<ComboboxSelected>>", lambda _, v=var: self.escolheu(v))
            ttk.Checkbutton(f1, text="Combina com meu perfil", variable=self.perfil, command=self.mostrar).pack(side="left", padx=18)

            self.quadro = ttk.Frame(self.raiz)
            info = ttk.Frame(self.quadro)
            info.pack(fill="x", pady=(10, 6))
            self.conta = ttk.Label(info, text="", style="Suave.TLabel")
            self.conta.pack(side="left")
            ttk.Button(info, text="Salvar lista para Excel", command=self.exportar).pack(side="right")
            self.bmud = ttk.Button(info, text="O que mudou", command=self.mudancas)
            self.bmud.pack(side="right", padx=8)
            div = self.div = tk.PanedWindow(self.quadro, orient="horizontal", sashwidth=8, bg=COR["fundo"], bd=0)
            div.pack(fill="both", expand=True)
            q, self.tv = self.tabela(div, COLS)
            div.add(q, stretch="always", minsize=int(420 * self.px))
            for tag, cor in (("aberta", "papel"), ("urgente", "verm2"), ("breve", "ambar2"), ("previsto", "azul2"), ("fechado", "cinza2")):
                self.tv.tag_configure(tag, background=COR[cor])
            for c, *_ in COLS:
                self.tv.heading(c, command=lambda c=c: self.ordenar(c))
            self.tv.bind("<<TreeviewSelect>>", lambda _: self.escolher())
            self.tv.bind("<Button-1>", self.clique)
            self.tv.bind("<Double-1>", lambda ev: self.abrir_principal() if self.tv.identify_region(ev.x, ev.y) == "cell"
                         and self.tv.identify_column(ev.x) != "#1" else None)
            self.tv.bind("<Return>", lambda _: self.abrir_principal())
            self.tv.bind("<space>", lambda _: self.favoritar(self.sel))
            lado = ttk.Frame(div, style="Papel.TFrame", padding=(16, 14))
            div.add(lado, stretch="never", width=int(380 * self.px), minsize=int(300 * self.px))
            self.acoes = ttk.Frame(lado, style="Papel.TFrame")
            self.acoes.pack(side="bottom", fill="x", pady=(10, 0))
            self.boficial = ttk.Button(self.acoes, text="Site da banca", style="Forte.TButton", command=lambda: self.abrir_campo("oficial"))
            self.bedital = ttk.Button(self.acoes, text="Edital em PDF", command=lambda: self.abrir_campo("edital"))
            self.bfav = ttk.Button(self.acoes, text="☆ Acompanhar", command=lambda: self.favoritar(self.sel))
            self.bmais = ttk.Button(self.acoes, text="Buscar mais sobre este", command=lambda: self.pedir(painel.aprofundar, self.sel))
            self.acoes.columnconfigure((0, 1), weight=1, uniform="a")
            self.det = self.texto(lado)

            self.nota_n = ttk.Label(self.an, style="Suave.TLabel",
                                    text="Notícias que falam de vários concursos ou não dizem o órgão. Dois cliques abrem a notícia.")
            self.nota_n.pack(anchor="w", pady=(0, 8))
            q, self.tn = self.tabela(self.an, [("data", "Data", 100, "center", False), ("titulo", "Notícia", 700, "w", True),
                                               ("site", "Site", 190, "w", False)])
            q.pack(fill="both", expand=True)
            self.tn.bind("<Double-1>", lambda _: self.abrir_linha(self.tn, self.links_n))
            self.tn.bind("<Return>", lambda _: self.abrir_linha(self.tn, self.links_n))
            self.resumo = ttk.Label(self.asi, text="", style="Suave.TLabel")
            self.resumo.pack(anchor="w", pady=(0, 8))
            q, self.ts = self.tabela(self.asi, [("grupo", "Grupo", 150, "w", False), ("nome", "Site", 310, "w", False),
                                                ("n", "Lidos", 70, "center", False), ("msg", "Resultado", 500, "w", True)])
            q.pack(fill="both", expand=True)
            self.ts.tag_configure("ruim", background=COR["verm2"])
            self.ts.tag_configure("manual", background=COR["cinza2"])
            self.ts.bind("<Double-1>", lambda _: self.abrir_linha(self.ts, self.links_s))
            self.ts.bind("<Return>", lambda _: self.abrir_linha(self.ts, self.links_s))
            self.links_n, self.links_s = {}, {}
            self.quadro.pack(in_=self.ac, fill="both", expand=True)

        def texto(self, pai):
            fr = ttk.Frame(pai, style="Papel.TFrame")
            fr.pack(fill="both", expand=True)
            sb = ttk.Scrollbar(fr, orient="vertical")
            t = tk.Text(fr, wrap="word", relief="flat", bd=0, highlightthickness=0, bg=COR["papel"], fg=COR["tinta"], cursor="arrow",
                        font=(self.f, 11), state="disabled", yscrollcommand=sb.set, spacing1=2, spacing3=2, width=20)
            sb.configure(command=t.yview)
            sb.pack(side="right", fill="y")
            t.pack(side="left", fill="both", expand=True)
            f, x = self.f, int(112 * self.px)
            t.tag_configure("nome", font=(f, 15, "bold"))
            t.tag_configure("suave", foreground=COR["suave"], font=(f, 10))
            t.tag_configure("campo", tabs=(x,), lmargin2=x)
            t.tag_configure("rotulo", foreground=COR["suave"])
            t.tag_configure("valor", font=(f, 11, "bold"))
            t.tag_configure("sub", font=(f, 12, "bold"), spacing1=14, spacing3=4)
            t.tag_configure("link", foreground=COR["verde"], underline=True)
            for n, a, b in (("bom", "verde2", "verde"), ("atencao", "ambar2", "ambar"), ("ruim", "verm2", "verm")):
                t.tag_configure(n, background=COR[a], foreground=COR[b], lmargin1=8, lmargin2=8, rmargin=8, spacing1=6, spacing3=6)
            t.tag_bind("link", "<Enter>", lambda _: t.configure(cursor="hand2"))
            t.tag_bind("link", "<Leave>", lambda _: t.configure(cursor="arrow"))
            return t

        # ---------- dados -> tela ----------
        def vigiar(self):
            """Olha o motor de busca sem travar a janela: o cálculo pesado roda em outra linha de execução."""
            try:
                while True:
                    tipo, x = self.fila.get_nowait()
                    if tipo == "estado":
                        self.e, self.versao, self.calculando = x, x["versao"], False
                        self.pintar()
                    elif tipo == "falha":
                        self.calculando = False
            except queue.Empty:
                pass
            p = dict(painel.passo)
            ocupado = p["ativo"]
            if ocupado:
                self.passo.configure(text=p["fase"] + (f": {p['feito']} de {p['total']}" if p["total"] else ""))
                self.barra.configure(maximum=max(1, p["total"]), value=p["feito"])
                if not self.fr_passo.winfo_ismapped():
                    self.fr_passo.pack(fill="x", before=self.abas)
            elif self.fr_passo.winfo_ismapped():
                self.fr_passo.pack_forget()
            for b in (self.bt, self.btb, self.bmais):
                b.state(["disabled"] if ocupado else ["!disabled"])
            self.bt.configure(text="Atualizando…" if ocupado else "Atualizar agora")
            agora_ms = time.monotonic()
            if painel.versao != self.versao and not self.calculando and (not ocupado or agora_ms - getattr(self, "ultimo", -9) > 4):
                self.calculando, self.ultimo = True, agora_ms

                def calcular():
                    try:
                        self.fila.put(("estado", painel.estado()))
                    except Exception as erro:
                        print("Erro ao montar a lista:", type(erro).__name__, erro)
                        self.fila.put(("falha", None))
                threading.Thread(target=calcular, daemon=True).start()
            self.raiz.after(250, self.vigiar)

        def pintar(self):
            e, d = self.e, self.e["quando"]
            self.quando.configure(text=f"Sem internet: dados de {data_br(d[:10])}" if d and painel.sem_internet else
                                  "Sem internet e sem dados salvos" if painel.sem_internet else
                                  f"Atualizado em {data_br(d[:10])} às {d[11:]}" if d else "Ainda sem dados")
            n = sum(c["favorito"] for c in e["concursos"])
            self.abas.tab(self.af, text=f"Acompanhando ({n})" if n else "Acompanhando")
            self.bmud.configure(text=f"O que mudou ({len(e['avisos'])})" if e["avisos"] else "O que mudou")
            self.mostrar()
            pos = self.ts.yview()[0]
            self.ts.delete(*self.ts.get_children())
            self.links_s = {}
            for i, s in enumerate(e["sites"]):
                self.links_s[str(i)] = s["url"]
                self.ts.insert("", "end", iid=str(i), values=("Jornais (Bing)" if s["grupo"] == "Buscador" else s["grupo"], s["nome"],
                                                              s["n"] if s["ok"] is not None else "", s["msg"].replace("Clique", "Dois cliques")),
                               tags=("ruim",) if s["ok"] is False else ("manual",) if s["grupo"].startswith("Só") else ())
            self.ts.yview_moveto(pos)
            ruins = sum(s["ok"] is False for s in e["sites"])
            self.resumo.configure(text=f"{sum(bool(s['ok']) for s in e['sites'])} fontes lidas" + (f", {ruins} com problema" if ruins else "")
                                  + f". {e['lidas']} publicações viraram {len(e['concursos'])} concursos. Dois cliques abrem o site.")

        def na_favoritos(self):
            return self.abas.index("current") == 1

        def trocou_aba(self):
            i = self.abas.index("current")
            if i in (0, 1):
                self.quadro.pack_forget()
                self.quadro.pack(in_=(self.ac, self.af)[i], fill="both", expand=True)
                self.quadro.lift()
            else:
                self.quadro.pack_forget()
            self.mostrar()

        def adiar(self):
            if self._espera:
                self.raiz.after_cancel(self._espera)
            self._espera = self.raiz.after(200, self.mostrar)

        def escolheu(self, var):
            if var is self.uf:
                self.onde.set(self.uf.get() if self.uf.get() in UFS.values() else ONDES[0])
            self.mostrar()

        def mostrar(self):
            if not self.e:
                return
            filtro = (self.q.get(), self.onde.get(), NIVEL[self.nivel.get()], self.perfil.get())
            todos = self.e["concursos"]
            if self.na_favoritos():
                lista = [c for c in todos if c["favorito"]]
            else:
                base = [c for c in todos if passa(c, filtro[0], "Tudo", *filtro[1:])]
                por_tipo = Counter(tipo_de(c) for c in base)
                for s, b in self.bsit.items():
                    b.configure(text=f"{s}  {len(base) if s == 'Tudo' else por_tipo[s]}")
                lista = [c for c in base if self.sit.get() in ("Tudo", tipo_de(c))]
            col, desc = self.ordem
            lista = sorted(sorted(lista, key=ORDEM["nome"]), key=ORDEM[col], reverse=desc)
            pos, sel = self.tv.yview()[0], self.sel
            self.visiveis = {c["id"]: c for c in lista}
            self.tv.delete(*self.tv.get_children())
            for c in lista:
                texto, cor = faltam(c)
                self.tv.insert("", "end", iid=c["id"], tags=(cor,), values=(
                    "★" if c["favorito"] else "☆", data_br(c["fim"]) or (data_br(c["inicio"]) if c["inicio"] else "—"), texto,
                    c["nome"] + ("  • novo" if c["novo"] else ""), nome_onde(c["uf"]), c["vagas"] or "—", dinheiro(c["salario"]),
                    ", ".join(c["niveis"]), c["sites"]))
            for c, t, *_ in COLS:
                self.tv.heading(c, text=t + ((" ▼" if desc else " ▲") if c == col and c != "fav" else ""))
            if sel in self.visiveis:
                self.tv.selection_set(sel)
                self.tv.yview_moveto(pos)
            self.sel = sel if sel in self.visiveis else None
            n = len(lista)
            self.conta.configure(text=f"{n} concurso{'' if n == 1 else 's'}, sem repetição" if n else
                                 "Primeira busca em andamento. Os concursos vão aparecendo aqui." if painel.passo["ativo"] and not todos else
                                 "Marque a estrela de um concurso para acompanhar por aqui." if self.na_favoritos() else
                                 "Nada com esse texto. Use “Buscar na internet” para procurar nos sites." if filtro[0] else
                                 "Nenhum concurso com esses filtros. Tente “Tudo” ou “Todo o Brasil”.")
            self.detalhar()
            palavras = sem_acento(filtro[0]).split()
            self.tn.delete(*self.tn.get_children())
            self.links_n = {}
            for i, x in enumerate(self.e["noticias"]):
                if all(p in sem_acento(x["titulo"] + " " + x["site"]) for p in palavras):
                    self.links_n[str(i)] = x["link"]
                    self.tn.insert("", "end", iid=str(i), values=(data_br(x["data"]), x["titulo"], x["site"]))

        def detalhar(self):
            t, c = self.det, self.visiveis.get(self.sel)
            marca = (c and c["id"], t.yview()[0])
            t.configure(state="normal")
            t.delete("1.0", "end")
            for b in (self.boficial, self.bedital, self.bfav, self.bmais):
                b.grid_forget()
            if not c:
                t.insert("end", "Escolha um concurso na lista para ver prazo, prova, taxa e todas as notícias sobre ele.", "suave")
                t.configure(state="disabled")
                self.mostrado = None
                return
            t.insert("end", c["nome"] + "\n", "nome", f"{nome_onde(c['uf'])} · {c['situacao']}\n\n", "suave")
            prazo = ((data_br(c["inicio"]) + " a " if c["inicio"] else "até ") + data_br(c["fim"]) if c["fim"] else
                     "a partir de " + data_br(c["inicio"]) if c["inicio"] else "prazo não encontrado")
            for r, v in (("Inscrições", prazo), ("Prova", data_br(c["prova"])), ("Vagas", c["vagas"]),
                         ("Salário", "até " + dinheiro(c["salario"]) if c["salario"] else ""), ("Escolaridade", ", ".join(c["niveis"])),
                         ("Taxa", c["taxa"]), ("Banca", c["banca"]), ("Cargos", c["cargos"])):
                if v:
                    t.insert("end", r + "\t", ("campo", "rotulo"), str(v) + "\n", ("campo", "valor"))
            t.insert("end", "\n")
            n = len(c["confirmam"])
            if c["fim"]:
                t.insert("end", (f"Prazo confirmado por {n} sites: {', '.join(c['confirmam'])}." if n > 1 else
                                 "Prazo visto em um só site" + (f" ({c['confirmam'][0]})" if n else "") + ". Confira no edital.") + "\n",
                         "bom" if n > 1 else "atencao")
            if c["divergem"]:
                t.insert("end", "Outros sites dizem: " + "; ".join(f"{data_br(d)} ({', '.join(s)})" for d, s in c["divergem"]) + ".\n", "ruim")
            q = len(c["noticias"])
            t.insert("end", f"{q} página{'s' if q > 1 else ''} sobre este concurso\n", "sub")
            for i, x in enumerate(c["noticias"]):
                tag = f"l{i}"
                t.tag_bind(tag, "<Button-1>", lambda _, u=x["link"]: self.abrir(u))
                t.insert("end", x["titulo"], ("link", tag))
                t.insert("end", "\n" + " · ".join(p for p in (x["site"], data_br(x["data"]), "site oficial da banca" if x["oficial"] else "") if p)
                         + "\n\n", "suave")
            t.configure(state="disabled")
            if getattr(self, "mostrado", None) == marca[0]:
                t.yview_moveto(marca[1])
            self.mostrado = marca[0]
            self.bfav.configure(text="★ Acompanhando" if c["favorito"] else "☆ Acompanhar")
            botoes = [b for b, ok in ((self.boficial, c["oficial"]), (self.bedital, c["edital"]), (self.bfav, True), (self.bmais, True)) if ok]
            for i, b in enumerate(botoes):
                b.grid(row=i // 2, column=i % 2, sticky="ew", padx=3, pady=3)

        # ---------- ações ----------
        def escolher(self):
            s = self.tv.selection()
            if s and s[0] != self.sel:
                self.sel = s[0]
                self.detalhar()

        def clique(self, ev):
            if self.tv.identify_region(ev.x, ev.y) == "cell" and self.tv.identify_column(ev.x) == "#1":
                self.favoritar(self.tv.identify_row(ev.y))
                return "break"

        def favoritar(self, ident):
            c = self.visiveis.get(ident)
            if c:
                threading.Thread(target=painel.favoritar, args=(ident,), daemon=True).start()
                c["favorito"] = not c["favorito"]
                n = sum(x["favorito"] for x in self.e["concursos"])
                self.abas.tab(self.af, text=f"Acompanhando ({n})" if n else "Acompanhando")
                self.mostrar()

        def ordenar(self, col):
            self.ordem = (col, not self.ordem[1] if self.ordem[0] == col else col in ("vagas", "salario", "sites"))
            self.mostrar()

        def abrir(self, u):
            if str(u).startswith(("http://", "https://")):
                webbrowser.open(u)

        def abrir_campo(self, campo):
            c = self.visiveis.get(self.sel)
            if c:
                self.abrir(c[campo])

        def abrir_principal(self):
            c = self.visiveis.get(self.sel)
            if c:
                self.abrir(c["oficial"] or c["noticias"][0]["link"])

        def abrir_linha(self, tv, links):
            if tv.focus():
                self.abrir(links.get(tv.focus(), ""))

        def pedir(self, funcao, *args):
            """Pede uma busca ao motor sem travar a janela."""
            threading.Thread(target=funcao, args=args, daemon=True).start()

        def atualizar(self):
            self.pedir(painel.atualizar)

        def buscar(self):
            q = self.q.get().strip()
            if not q:
                messagebox.showinfo("Buscar na internet", "Escreva o nome do órgão ou da cidade no campo Buscar.")
                return self.entrada.focus_set()
            if painel.passo["ativo"]:
                return messagebox.showinfo("Buscar na internet", "Espere a busca atual terminar.")
            self.abas.select(0)
            self.sit.set("Tudo")
            self.onde.set("Todo o Brasil")
            self.uf.set("Outro estado")
            self.mostrar()
            self.pedir(painel.buscar, q)

        def mudancas(self):
            avisos = self.e["avisos"] if self.e else []
            if not avisos:
                return messagebox.showinfo("O que mudou", "Nada mudou nos concursos do Pará e nacionais desde a última atualização.")
            j = tk.Toplevel(self.raiz, bg=COR["papel"])
            j.title("O que mudou")
            j.geometry(f"{int(560 * self.px)}x{int(460 * self.px)}")
            j.transient(self.raiz)
            fr = ttk.Frame(j, style="Papel.TFrame", padding=16)
            fr.pack(fill="both", expand=True)
            t = self.texto(fr)
            t.configure(state="normal")
            for a in avisos:
                t.insert("end", a["nome"] + "\n", "valor", f"{a['texto']} · {data_br(a['data'])}\n\n", "suave")
            t.configure(state="disabled")
            j.bind("<Escape>", lambda _: j.destroy())
            j.focus_set()

        def exportar(self):
            ids = list(self.tv.get_children())
            if not ids:
                return messagebox.showinfo("Salvar", "Não há concursos nesta lista para salvar.")
            c = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="concursos.csv",
                                             filetypes=[("Planilha CSV (abre no Excel)", "*.csv")])
            if c:
                try:
                    with open(c, "w", encoding="utf-8-sig", newline="") as f:
                        f.write(painel.planilha(ids))
                    messagebox.showinfo("Salvar", f"{len(ids)} concursos salvos.")
                except OSError as erro:
                    messagebox.showerror("Salvar", f"Não consegui salvar. Feche o arquivo no Excel e tente de novo.\n\n{erro}")

        def relogio(self):
            velho = (datetime.now() - timedelta(hours=HORAS_ENTRE_BUSCAS)).strftime("%Y-%m-%d %H:%M")
            if painel.d["quando"] < velho:
                self.atualizar()
            self.raiz.after(5 * 60 * 1000, self.relogio)

        def sair(self):
            painel.salvar()
            self.raiz.destroy()

    raiz = tk.Tk()
    return raiz, App(raiz)


if __name__ == "__main__":
    abrir_janela()[0].mainloop()