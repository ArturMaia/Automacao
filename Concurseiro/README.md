# 📰 Noticiário Concurseiro

<!-- Salve um print da janela nesta pasta com o nome Tela.png e remova as marcas de comentário:
<p align="center">
  <img src="./Tela.png" alt="Janela do Noticiário Concurseiro com a lista de concursos" width="800">
</p>
-->

Automação em Python que consulta **97 fontes** sobre concursos públicos, junta as notícias repetidas e mostra **uma linha por concurso** em um painel desktop.

A mesma seleção costuma aparecer em vários sites, com títulos e até prazos diferentes. O programa cruza essas publicações, indica quantos sites confirmam o prazo e avisa quando há divergência.

## ✨ Funcionalidades

- **Coleta automática** ao abrir, se os dados salvos tiverem mais de 2 horas, e a cada 2 horas com o programa aberto.
- **Sem repetição:** agrupa as publicações que falam do mesmo concurso.
- **Conferência de prazos:** mostra os sites que confirmam a data e os que divergem.
- **Detalhes do concurso:** inscrições, prova, vagas, salário, escolaridade, taxa, banca e links, quando encontrados.
- **Filtros** por situação, estado, escolaridade e perfil profissional.
- **Acompanhamento** de concursos favoritos e lista do que mudou desde a última atualização.
- **Exportação para CSV**, que abre no Excel.
- **Consulta sem internet** aos dados da última atualização.

## 🔄 Como funciona

```mermaid
flowchart LR
    A[Coleta nas fontes] --> B[Leitura e limpeza]
    B --> C[Identificação do órgão]
    C --> D[Agrupamento das repetições]
    D --> E[Escolha do prazo por votação]
    E --> F[Painel e CSV]
```

1. **Coleta:** baixa páginas e feeds RSS em paralelo, com uma página por vez em cada site.
2. **Leitura:** extrai os dados com um leitor diferente para cada tipo de fonte.
3. **Identificação:** reconhece o órgão, o estado e a situação com expressões regulares.
4. **Agrupamento:** compara órgão, estado, cargo, vagas e datas para reunir publicações do mesmo concurso.
5. **Votação:** quando os sites divergem, dá mais peso às fontes mais confiáveis, como as bancas.

O programa usa regras escritas à mão. Não utiliza inteligência artificial.

## 🌐 Fontes

| Grupo | Quantidade |
|---|:---:|
| Listas de concursos | 38 |
| Buscas no Bing Notícias | 21 |
| Cursinhos | 15 |
| Portais de notícias | 12 |
| Bancas organizadoras, direto ou por listas | 8 |
| Publicações do Diário Oficial da União, via Valor Final | 3 |

A aba **Sites consultados** mostra o resultado da leitura de cada fonte. Ela também traz 7 sites oficiais que precisam ser abertos no navegador.

## 🔧 Requisitos

- **Python 3.9 ou superior**
- **Tkinter**, já incluído na instalação padrão do Python no Windows
- Conexão com a internet para atualizar os dados

Não é preciso instalar bibliotecas externas. No Linux (Debian/Ubuntu), talvez seja necessário instalar o Tkinter:

```bash
sudo apt install python3-tk
```

## 🚀 Como executar

```bash
git clone https://github.com/ArturMaia/Automacao.git
cd Automacao/Noticiario-Concurseiro
python Noticiario-Concurseiro.py
```

Na primeira vez, a lista começa vazia e é preenchida durante a busca.

## 🖱️ Como usar

1. Espere a atualização ou clique em **Atualizar agora**.
2. Filtre por situação, local ou escolaridade.
3. Clique em um concurso para ver os detalhes e as notícias.
4. Clique na estrela para acompanhá-lo.
5. Para procurar um órgão ou uma cidade, escreva o nome e clique em **Buscar na internet**.
6. Use **Salvar lista para Excel** para exportar os concursos exibidos.

## ⚙️ Personalização

O filtro **Combina com meu perfil** vem ajustado para geoprocessamento, cartografia, geografia e meio ambiente, e também inclui vagas de nível médio. Para adaptar à sua área, edite as constantes no início do código:

| Constante | O que define |
|---|---|
| `PERFIL_SIM` | Palavras que indicam vagas do seu interesse |
| `PERFIL_NAO` | Palavras de cargos fora do seu perfil |
| `FONTES` | Sites consultados |
| `BUSCAS` | Pesquisas feitas no Bing Notícias |
| `HORAS_ENTRE_BUSCAS` | Intervalo entre as atualizações (padrão: 2 horas) |
| `DIAS_NOTICIA` | Idade máxima das notícias lidas por RSS (padrão: 60 dias) |

## 🔒 Dados e privacidade

Os concursos, os favoritos e o histórico ficam no arquivo `dados_painel.json`, criado na pasta do programa. Para recomeçar do zero, feche o programa e apague esse arquivo.

## ⚠️ Limitações

- **Confira sempre o edital oficial.** Os dados são extraídos automaticamente e podem ter erros ou estar incompletos.
- Uma fonte pode parar de ser lida se o site mudar de formato ou bloquear o acesso.
- As atualizações só acontecem com o programa aberto.
- O programa consulta o `robots.txt` e não lê as páginas que ele bloqueia.

## 🛠️ Tecnologias

- **Python**, apenas com a biblioteca padrão
- **Tkinter:** interface gráfica
- **urllib** e **html.parser:** coleta e leitura das páginas
- **ThreadPoolExecutor:** consultas em paralelo
- **JSON** e **CSV:** armazenamento e exportação

---

Feito por [Artur Maia](https://github.com/ArturMaia)
