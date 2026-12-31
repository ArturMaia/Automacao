# 📄 Conversor e Tradutor de Documentos

<!-- Salve um print da janela nesta pasta com o nome Tela.png e remova as marcas de comentário:
<p align="center">
  <img src="./Tela.png" alt="Janela do Conversor e Tradutor, com as abas Converter e Traduzir" width="800">
</p>
-->

Automação em Python que **converte PDF e Markdown** nos dois sentidos e **traduz documentos inteiros**, vários de uma vez, em uma janela simples.

A tradução roda no próprio computador: é gratuita, não tem limite de uso e não envia o texto para a internet. Foi pensada para quem precisa ler artigos em outros idiomas.

## ✨ Funcionalidades

- **PDF → Markdown**, com títulos, listas, tabelas e figuras.
- **Markdown → PDF**, em páginas A4.
- **Tradução de `.pdf`, `.md` e `.txt`**, com entrega em Markdown ou PDF.
- **49 idiomas no tradutor rápido** e 202 no tradutor completo.
- **Vários arquivos por vez**, com progresso e situação de cada um.
- **Arrastar e soltar** arquivos na janela.
- **Formatação preservada:** links, códigos, tabelas e figuras não são alterados pela tradução.
- **Referências bibliográficas** mantidas no idioma original, quando a seção tem um título reconhecido, como "References".
- **Glossário técnico** editável, para termos como *random forest*.
- **Nada é sobrescrito:** se o arquivo já existir, o novo recebe um número no nome.

## 🔄 Como funciona

```mermaid
flowchart LR
    A[PDF] --> B[Markdown]
    B --> C[Divisão em frases]
    C --> D[Tradução local]
    D --> E[Markdown traduzido]
    E --> F[PDF traduzido]
```

O Markdown é o formato intermediário. O programa separa o texto da formatação, traduz só o texto e monta o documento de novo.

## 🌐 Tradutores

| | Argos (padrão) | NLLB-200 |
|---|---|---|
| **Indicado para** | Uso geral e vários arquivos | Idiomas que o Argos não tem |
| **Velocidade** | Rápido | Bem mais lento |
| **Idiomas** | 49 | 202 |
| **Download** | Um pacote por par de idiomas | 1,4 GB, uma única vez |

Quando não existe um pacote direto entre dois idiomas, o Argos passa pelo inglês. É o caso de japonês → português, que usa dois pacotes.

## 🔧 Requisitos

- **Python 3.10 ou superior**
- **Tkinter**, já incluído na instalação padrão do Python no Windows
- Internet na primeira vez, para baixar as bibliotecas e os pacotes de idioma

O programa oferece instalar as bibliotecas que faltarem. Se preferir instalar antes:

```bash
pip install pymupdf4llm markdown ctranslate2 sentencepiece sacremoses subword-nmt tkinterdnd2
```

No Linux (Debian/Ubuntu), talvez seja necessário instalar o Tkinter:

```bash
sudo apt install python3-tk
```

## 🚀 Como executar

```bash
git clone https://github.com/ArturMaia/Automacao.git
cd Automacao/Conversor-Tradutor
python Conversor-Tradutor.py
```

## 🖱️ Como usar

### Converter

1. Escolha **PDF → Markdown** ou **Markdown → PDF**.
2. Adicione ou arraste os arquivos.
3. Clique em **Converter**.

### Traduzir

1. Escolha o **idioma original do arquivo** e o idioma em **Traduzir para**.
2. Escolha se quer receber em **Markdown** ou **PDF**.
3. Adicione ou arraste os arquivos. Todos precisam estar no mesmo idioma original.
4. Clique em **Traduzir**.

O resultado fica na mesma pasta do original, com o idioma no nome: `artigo.pdf` vira `artigo_pt.pdf`.

> 💡 Para revisar a tradução antes do PDF final, escolha Markdown, corrija o texto e use a aba **Converter**.

## ⚙️ Personalização

Edite as constantes no início do código:

| Constante | O que define |
|---|---|
| `GLOSSARIO` | Tradução fixa de termos técnicos, por par de idiomas |
| `MAIS_USADOS` | Idiomas que aparecem no topo da lista |
| `LARGURA_BUSCA` | Equilíbrio entre velocidade e cuidado no Argos (padrão: 2) |
| `CSS` | Aparência do PDF gerado |

## 🔒 Dados e privacidade

O conteúdo dos documentos não sai do computador. A internet é usada só para baixar as bibliotecas e os tradutores.

Os tradutores ficam em `.conversor_md/modelos`, na pasta do usuário. Para liberar espaço, feche o programa e apague essa pasta.

## ⚠️ Limitações

- **Revise antes de citar.** A tradução automática erra, principalmente em termos técnicos, siglas e fórmulas.
- O PDF gerado não repete a diagramação do original. Artigos em duas colunas, por exemplo, passam para uma.
- PDFs escaneados podem falhar, porque dependem de um programa de OCR, como o Tesseract.
- Negrito e itálico no meio das frases se perdem na tradução.
- A qualidade varia conforme o idioma.

## 🛠️ Tecnologias

- **Python** e **Tkinter:** programa e interface gráfica
- **[PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm):** leitura e criação de PDF
- **[CTranslate2](https://github.com/OpenNMT/CTranslate2):** execução dos modelos de tradução no processador
- **[Argos Translate](https://github.com/argosopentech/argos-translate):** pacotes de idioma do tradutor padrão
- **NLLB-200**, da Meta: tradutor opcional

## 📜 Licença dos modelos

O modelo NLLB-200 usa a licença **CC BY-NC 4.0**, que permite apenas uso não comercial. As bibliotecas e os pacotes do Argos têm licenças próprias, que devem ser consultadas antes de redistribuir o programa ou usá-lo comercialmente.

---

Feito por [Artur Maia](https://github.com/ArturMaia)
