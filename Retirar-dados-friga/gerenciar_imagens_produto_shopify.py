import os
import re
import base64
import requests

ACCESS_TOKEN = os.environ.get('SHOPIFY_ACCESS_TOKEN', '[CENSORED_SHOPIFY_ACCESS_TOKEN]')         # seu token que começa com 'shpat_'



SHOP = 'www-frigastore-com.myshopify.com'
PASTA_SALVAR = r'C:\Users\mikap\OneDrive\Desktop\Programação\Python\Retirar-dados-friga\friga_imagens'
API_VERSION = '2025-04'

# === URLs da API ===
url_graphql = f"https://{SHOP}/admin/api/{API_VERSION}/graphql.json"
headers = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

query = """
query {
  products(first: 1) {
    edges {
      node {
        id
        title
        images(first: 100) {
          edges {
            node {
              id
              originalSrc
              altText
            }
          }
        }
        variants(first: 100) {
          edges {
            node {
              id
              title
              image {
                originalSrc
              }
            }
          }
        }
      }
    }
  }
}
"""

response = requests.post(url_graphql, json={"query": query}, headers=headers)
data = response.json()

edges_produtos = data.get('data', {}).get('products', {}).get('edges', [])

if edges_produtos:
    produto_node = edges_produtos[0].get('node', {})
    produto_nome = produto_node.get('title', 'Nome não encontrado')
    imagens_produto = produto_node.get('images', {}).get('edges', [])
    variantes = produto_node.get('variants', {}).get('edges', [])
else:
    produto_node = {}
    produto_nome = 'Produto não encontrado'
    imagens_produto = []
    variantes = []

# Mapear imagens antigas por URL
imagens_anteriores = {
    img['node']['originalSrc']: img['node']['id'].split('/')[-1]
    for img in imagens_produto
}

# Extrair o ID numérico do produto
import base64 as b64
product_gid = produto_node['id']  # Ex: "gid://shopify/Product/1234567890"
product_id = re.search(r'\d+$', product_gid).group()

# Limpar nome do produto
nome_produto_limpo = re.sub(r'[^\w\s-]', '', produto_nome).replace(' ', '_')

# Obter imagem principal de cada variante
mapa_variantes = []
for v in variantes:
    imagem = v['node'].get('image')
    if imagem and imagem.get('originalSrc'):
        nome_variante_limpo = re.sub(r'[^\w\s-]', '', v['node']['title']).replace(' ', '_')
        variant_id = v['node']['id']  # Exemplo: "45696299467046" (ID da variante)
        
        mapa_variantes.append({
            'url': imagem['originalSrc'],
            'title': v['node']['title'],
            'nome_variante_limpo': nome_variante_limpo,
            'variant_id': variant_id  # Guardando o variant_id
        })

# Agrupar imagens por variante
agrupado_por_variante = []
indice_variavel = -1

for imagem in imagens_produto:
    imagem_url = imagem['node']['originalSrc']
    nova_variavel = next((v for v in mapa_variantes if v['url'] == imagem_url), None)

    if nova_variavel:
        agrupado_por_variante.append({
            'nome_variante_limpo': nova_variavel['nome_variante_limpo'],
            'variant_id': nova_variavel['variant_id'],  # Associando corretamente o variant_id
            'imagens': [imagem_url]
        })
        indice_variavel += 1
    elif indice_variavel >= 0:
        agrupado_por_variante[indice_variavel]['imagens'].append(imagem_url)
    else:
        agrupado_por_variante.append({
            'nome_variante_limpo': 'SemVariante',
            'imagens': [imagem_url]
        })
        indice_variavel = 0

# Loop principal para enviar imagens
url_rest_upload = f"https://{SHOP}/admin/api/{API_VERSION}/products/{product_id}/images.json"



# Loop principal para envio das imagens
for grupo in agrupado_por_variante:
    nome_variante = grupo['nome_variante_limpo']
    variant_id = grupo['variant_id']  # A variável que contém o ID da variante

    # Extrair apenas o número do ID da variante
    variant_id_numerico = re.search(r'(\d+)', variant_id).group(1)

    print(f"🔗 Link da API da Variante: https://{SHOP}/admin/api/{API_VERSION}/products/{product_id}/variants/{variant_id}.json")
    print(f"🔑 ID da variante coletado: {variant_id} (ID numérico extraído: {variant_id_numerico})")

    for i, img_url in enumerate(grupo['imagens'], start=1):
        novo_nome = f"FrigaStore_{nome_produto_limpo}_{nome_variante}_{i}.jpg"
        caminho_local = os.path.join(PASTA_SALVAR, novo_nome)
        print(f"⬇️ Baixando {img_url} como {novo_nome}...")

        try:
            # Baixar imagem
            img_data = requests.get(img_url).content
            with open(caminho_local, 'wb') as f:
                f.write(img_data)

            # Codificar para base64
            with open(caminho_local, 'rb') as f:
                encoded = base64.b64encode(f.read()).decode('utf-8')

            # Upload
            payload = {
                "image": {
                    "attachment": encoded,
                    "filename": novo_nome,
                    "variant_ids": [variant_id_numerico]  # Usando o ID numérico correto
                }
            }

            print(f"⬆️ Enviando {novo_nome} para o produto {product_id}...")

            upload_response = requests.post(url_rest_upload, headers=headers, json=payload)

            if upload_response.status_code == 200:
                print(f"✅ Enviado com sucesso: {novo_nome}")

                # === REMOVER imagem antiga correspondente ===
                if img_url in imagens_anteriores:
                    id_antigo = imagens_anteriores[img_url]
                    url_delete = f"https://{SHOP}/admin/api/{API_VERSION}/products/{product_id}/images/{id_antigo}.json"
                    delete_resp = requests.delete(url_delete, headers=headers)

                    if delete_resp.status_code == 200:
                        print(f"🗑️ Imagem antiga removida com sucesso (ID {id_antigo})")
                    else:
                        print(f"⚠️ Erro ao remover imagem antiga (ID {id_antigo}): {delete_resp.status_code}")
                else:
                    print("⚠️ Nenhuma imagem antiga correspondente encontrada para remoção.")
                print()
            else:
                print(f"❌ Falha ao enviar {novo_nome}: {upload_response.status_code}")
                print(upload_response.json())

        except Exception as e:
            print(f"❌ Erro ao processar {img_url}: {e}")