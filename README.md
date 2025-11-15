# Sobre o Projeto: Friga

Friga é uma suíte de ferramentas desenvolvida em Python para automatizar e gerenciar tarefas complexas em uma loja Shopify. O projeto consiste em um conjunto de scripts independentes que utilizam as APIs REST e GraphQL da Shopify para manipular dados de produtos, com foco especial em gerenciamento de imagens e atualização de informações em massa.

As funcionalidades abrangem desde a sincronização e otimização de imagens de produtos, tradução de títulos usando IA (Google Gemini), até a geração de diagnósticos e relatórios detalhados em formato Excel para análise de dados.

## 🚀 Funcionalidades Principais

*   **Conexão com a API da Shopify:** Utiliza as APIs REST e GraphQL para ler e modificar dados de produtos, variantes e imagens.
*   **Tradução de Títulos de Produtos:** Conecta-se à API do Google Gemini para traduzir títulos de produtos do Português para o Inglês, gerando também slugs otimizados para URL.
*   **Sincronização e Gerenciamento de Imagens:**
    *   Realiza o upload em massa de imagens de uma pasta local para produtos Shopify que não possuem imagens.
    *   Utiliza correspondência "fuzzy" (por similaridade) para associar nomes de arquivos de imagem a títulos de produtos.
    *   Sincroniza, converte para `.webp`, e re-uploads de imagens, vinculando-as a variantes específicas de produtos.
    *   Deleta imagens antigas após o re-upload de versões novas e renomeadas.
*   **Atualização em Massa de Produtos:** Atualiza títulos de produtos na loja com base em uma planilha Excel, servindo como uma ferramenta para aplicar traduções ou outras alterações em lote.
*   **Diagnóstico e Relatórios:**
    *   Gera relatórios que identificam produtos sem nenhuma imagem ou que utilizam a imagem padrão "placeholder" da Shopify.
    *   Cria planilhas Excel detalhadas com dados de produtos, traduções, e logs de sincronização de imagens.
*   **Exportação de Dados:** Extrai informações completas de produtos, incluindo variantes, metafields, SKUs e inventário, e as salva em um arquivo Excel.

## 📂 Visão Geral dos Módulos/Arquivos

*   `analisador_imagens_produtos_shopify.py`:
    Este script identifica produtos na loja Shopify que não possuem imagens. Ele compara os títulos desses produtos com nomes de arquivos de imagem em uma pasta local (`IMAGE_DIR`). O script primeiro tenta uma correspondência exata e depois usa uma lógica de correspondência "fuzzy" (com `thefuzz`) para encontrar associações prováveis. Possui um modo `DRY_RUN` para simular as operações sem fazer uploads reais. Ao final, gera um relatório detalhado de produtos e imagens que não foram combinados.

*   `atualizar_titulos_produtos_shopify.py`:
    Ferramenta para atualização em massa dos títulos dos produtos. Ele lê uma planilha Excel (`produtos_traduzidos_com_sku.xlsx`) que deve conter uma coluna com os nomes atuais dos produtos (`nome_produto_pt`) e uma coluna com os novos nomes (`nome_traduzido_en`). O script localiza cada produto pelo título antigo e o atualiza com o novo. Também possui um modo `DRY_RUN` e gera um arquivo de saída com os produtos que não foram encontrados na loja.

*   `diagnostico_imagens_shopify.py`:
    Um script de relatório que varre todos os produtos da loja para identificar problemas com imagens. Ele gera uma lista de produtos que se enquadram em duas categorias: 1) produtos que não têm absolutamente nenhuma imagem associada e 2) produtos cuja imagem principal é a imagem "placeholder" padrão do Shopify.

*   `sincronizar_imagens_shopify.py`:
    Utiliza a API GraphQL para buscar produtos e suas imagens. Ele baixa as imagens, as converte para o formato `.webp` para otimização, e depois faz o upload novamente para a loja, vinculando cada imagem à sua variante de produto correspondente. O script também gera uma planilha Excel (`produto_variacoes.xlsx`) como um log das associações feitas.

*   `tradutor_produtos_shopify_sku.py`:
    Automatiza a tradução dos títulos dos produtos. Ele extrai todos os produtos da Shopify, envia cada título para a API do Google Gemini para tradução para o inglês e para a criação de um slug. O script possui um mecanismo de retentativa para lidar com limites de taxa da API. O resultado final, incluindo SKU, nome original, nome traduzido e slugs, é salvo em uma planilha Excel (`produtos_traduzidos_com_sku.xlsx`).

*   `Retirar-dados-friga/exportar_produtos_shopify.py`:
    Um script de exportação de dados completo. Usando GraphQL, ele percorre todos os produtos e extrai uma vasta gama de informações: dados do produto, dados de todas as variantes (SKU, preço, estoque), imagens, e metafields. Todos os dados coletados são consolidados e salvos em uma única planilha Excel (`produtos_completos_shopify.xlsx`).

*   `Retirar-dados-friga/gerenciar_imagens_produto_shopify.py`:
    Este script foca no gerenciamento de imagens para um único produto. Ele baixa as imagens existentes, as renomeia seguindo um padrão específico, faz o upload das novas imagens vinculando-as às variantes corretas e, crucialmente, deleta as imagens antigas da loja para evitar duplicatas.

## ⚙️ Como Usar

### 1. Dependências

Primeiro, instale todas as bibliotecas Python necessárias. É recomendado o uso de um ambiente virtual (`venv`).

```bash
pip install ShopifyAPI pandas openpyxl requests google-generative-ai python-dotenv thefuzz Pillow
```

### 2. Configuração

A maioria dos scripts depende de credenciais de API e URLs. A melhor prática é usar um arquivo `.env` na raiz do projeto.

Crie um arquivo chamado `.env` e adicione as seguintes variáveis (preencha com suas próprias chaves):

```env
# Para tradutor_produtos_shopify_sku.py e outros
SHOPIFY_STORE_URL="https://sua-loja.myshopify.com"
SHOPIFY_API_TOKEN="seu_token_de_acesso_admin"
GEMINI_API_KEY="sua_chave_de_api_do_gemini"

# Alias para outros scripts (use o mesmo token admin)
SHOPIFY_ACCESS_TOKEN="seu_token_de_acesso_admin"
ADMIN_API_ACCESS_TOKEN="seu_token_de_acesso_admin"
SHOPIFY_SHOP_DOMAIN="sua-loja.myshopify.com"
```

**Atenção:** Alguns scripts possuem configurações diretamente no código-fonte, como caminhos de arquivos e nomes de colunas. Verifique o topo de cada arquivo `.py` antes de executá-lo. Por exemplo:

*   Em `analisador_imagens_produtos_shopify.py`, configure o `IMAGE_DIR`.
*   Em `atualizar_titulos_produtos_shopify.py`, verifique o `EXCEL_FILENAME` e os nomes das colunas.

### 3. Execução

Cada script é executado de forma independente a partir do terminal. Navegue até o diretório do projeto e execute o script desejado.

**Exemplo 1: Traduzir produtos**

```bash
python tradutor_produtos_shopify_sku.py
```

**Exemplo 2: Encontrar produtos sem imagens e simular o upload**

(Certifique-se de que o modo `DRY_RUN = True` está ativado no script `analisador_imagens_produtos_shopify.py`)

```bash
python analisador_imagens_produtos_shopify.py
```

**Exemplo 3: Exportar todos os dados dos produtos**

```bash
python Retirar-dados-friga/exportar_produtos_shopify.py
```