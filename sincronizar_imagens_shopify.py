import requests
import os
import re
import base64
import json
from PIL import Image
from io import BytesIO
from openpyxl import Workbook

ACCESS_TOKEN = os.environ.get('SHOPIFY_ACCESS_TOKEN')         # seu token que começa com 'shpat_'



SHOP = os.environ.get('SHOPIFY_SHOP_DOMAIN')
PASTA_SALVAR = r'C:\Users\ESTOQUE\Desktop\Scripts\Retirar-dados-friga\friga_imagens'
API_VERSION = '2025-04'

# === URLs da API ===
url_graphql = f"https://{SHOP}/admin/api/{API_VERSION}/graphql.json"
headers = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

# Planilha Excel
wb = Workbook()
ws = wb.active
ws.title = "Produtos"
ws.append(["Produto", "Variação", "Imagem vinculada"])

# Cursor para paginação
cursor = None
has_next_page = True

# === URLs da API ===
url_graphql = f"https://{SHOP}/admin/api/{API_VERSION}/graphql.json"
headers = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

after_part = f', after: "{cursor}"' if cursor else ''
query = f"""
query {{
  products(first: 1{after_part}) {{
        pageInfo {{
          hasNextPage
        }}
        edges {{
          cursor
          node {{
            id
            title
            images(first: 100) {{
              edges {{
                node {{
                  id
                  originalSrc
                  altText
                }}
              }}
            }}
            variants(first: 100) {{
              edges {{
                node {{
                  id
                  title
                  image {{
                    originalSrc
                  }}
                }}
              }}
            }}
          }}
        }}
      }}
    }}
    """

    response = requests.post(url_graphql, json={"query": query}, headers=headers)
    data = response.json()

    produto_edges = data.get('data', {}).get('products', {}).get('edges', [])
    page_info = data.get('data', {}).get('products', {}).get('pageInfo', {})
    has_next_page = page_info.get('hasNextPage', False)
    if produto_edges:
        cursor = produto_edges[-1]['cursor']

    for produto in produto_edges:
        node = produto['node']
        produto_nome = node['title']
        nome_produto_limpo = re.sub(r'[^\w\s-]', '', produto_nome).replace(' ', '_')
        produto_id_raw = node['id']
        produto_id = re.search(r'\d+$', produto_id_raw).group()

        imagens_produto = node.get('images', {}).get('edges', [])
        variantes = node.get('variants', {}).get('edges', [])

        imagens_anteriores = {
            img['node']['originalSrc']: img['node']['id'].split('/')[-1]
            for img in imagens_produto
        }

        mapa_variantes = []
        for v in variantes:
            imagem = v['node'].get('image')
            if imagem and imagem.get('originalSrc'):
                nome_variante_limpo = re.sub(r'[^\w\s-]', '', v['node']['title']).replace(' ', '_')
                mapa_variantes.append({
                    'url': imagem['originalSrc'],
                    'title': v['node']['title'],
                    'nome_variante_limpo': nome_variante_limpo,
                    'variant_id': v['node']['id']
                })

        agrupado_por_variante = []
        indice_variavel = -1

        for imagem in imagens_produto:
            imagem_url = imagem['node']['originalSrc']
            nova_variavel = next((v for v in mapa_variantes if v['url'] == imagem_url), None)

            if nova_variavel:
                agrupado_por_variante.append({
                    'nome_variante_limpo': nova_variavel['nome_variante_limpo'],
                    'variant_id': nova_variavel['variant_id'],
                    'titulo_variante': nova_variavel['title'],
                    'imagens': [imagem_url]
                })
                indice_variavel += 1
            elif indice_variavel >= 0:
                agrupado_por_variante[indice_variavel]['imagens'].append(imagem_url)
            else:
                agrupado_por_variante.append({
                    'nome_variante_limpo': 'SemVariante',
                    'variant_id': '',
                    'titulo_variante': 'SemVariante',
                    'imagens': [imagem_url]
                })
                indice_variavel = 0

        # Enviar imagens
        url_rest_upload = f"https://{SHOP}/admin/api/{API_VERSION}/products/{produto_id}/images.json"

        for grupo in agrupado_por_variante:
            nome_variante = grupo['nome_variante_limpo']
            variant_id = grupo['variant_id']
            titulo_variante = grupo['titulo_variante']

            variant_id_numerico = re.search(r'\d+', variant_id).group(0) if variant_id else None

            for i, img_url in enumerate(grupo['imagens'], start=1):
                nome_arquivo = f"{nome_produto_limpo}_{nome_variante}_{i}.webp"
                caminho_local = os.path.join(PASTA_SALVAR, nome_arquivo)

                try:
                    img_response = requests.get(img_url)
                    img = Image.open(BytesIO(img_response.content)).convert('RGB')

                    img.save(caminho_local, 'webp', quality=90)
                    print(f"🖼️ Convertida e salva: {nome_arquivo}")

                    with open(caminho_local, 'rb') as f:
                        encoded = base64.b64encode(f.read()).decode('utf-8')

                    payload = {
                        "image": {
                            "attachment": encoded,
                            "filename": nome_arquivo
                        }
                    }
                    if variant_id_numerico:
                        payload["image"]["variant_ids"] = [variant_id_numerico]

                    upload_resp = requests.post(url_rest_upload, headers=headers, json=payload)

                    if upload_resp.status_code == 200:
                        print(f"✅ Upload OK: {nome_arquivo}")
                    else:
                        print(f"❌ Upload falhou: {upload_resp.status_code} - {upload_resp.text}")

                    # Adicionar na planilha
                    ws.append([produto_nome, titulo_variante, img_url])

                except Exception as e:
                    print(f"⚠️ Erro com imagem {img_url}: {e}")

# Salvar a planilha
planilha_path = os.path.join(PASTA_SALVAR, 'produto_variacoes.xlsx')
wb.save(planilha_path)
print(f"📄 Planilha salva em: {planilha_path}")