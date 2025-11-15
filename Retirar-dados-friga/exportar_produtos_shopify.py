import requests
import pandas as pd

SHOP = 'www-frigastore-com.myshopify.com'
ACCESS_TOKEN = '[CENSORED_SHOPIFY_ACCESS_TOKEN]'
API_VERSION = '2025-04'
url_graphql = f"https://{SHOP}/admin/api/{API_VERSION}/graphql.json"
headers = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

def fetch_products():
    all_data = []
    has_next_page = True
    cursor = None

    while has_next_page:
        query = f"""
        query {{
          products(first: 250 {f', after: "{cursor}"' if cursor else ''}) {{
            pageInfo {{
              hasNextPage
            }}
            edges {{
              cursor
              node {{
                id
                title
                handle
                descriptionHtml
                createdAt
                updatedAt
                images(first: 1) {{
                  edges {{
                    node {{
                      originalSrc
                      altText
                    }}
                  }}
                }}
                metafields(first: 10) {{
                  edges {{
                    node {{
                      namespace
                      key
                      value
                    }}
                  }}
                }}
                variants(first: 100) {{
                  edges {{
                    node {{
                      id
                      title
                      sku
                      price
                      inventoryQuantity
                      barcode
                      image {{
                        originalSrc
                      }}
                      metafields(first: 10) {{
                        edges {{
                          node {{
                            namespace
                            key
                            value
                          }}
                        }}
                      }}
                    }}
                  }}
                }}
              }}
            }}
          }}
        }}
        """

        try:
            response = requests.post(url_graphql, json={"query": query}, headers=headers)
            response.raise_for_status()
            print("Resposta bruta da API:")
            print(response.text)
            data = response.json()
        except requests.exceptions.RequestException as e:
            print("Erro de requisição:", e)
            return []
        except ValueError:
            print("Erro ao decodificar JSON:")
            print(response.text)
            return []

        if 'errors' in data:
            print("Erro na resposta GraphQL:")
            for err in data['errors']:
                print("-", err['message'])
            return []

        product_edges = data['data']['products']['edges']

        for product in product_edges:
            p = product['node']
            title = p['title']
            product_id = p['id']
            image = p['images']['edges'][0]['node'] if p['images']['edges'] else {}
            metafields_produto = {f"{m['node']['namespace']}.{m['node']['key']}": m['node']['value'] for m in p['metafields']['edges']}

            for variant in p['variants']['edges']:
                v = variant['node']
                metafields_var = {f"{m['node']['namespace']}.{m['node']['key']}": m['node']['value'] for m in v['metafields']['edges']}
                all_data.append({
                    'Produto': title,
                    'Handle': p['handle'],
                    'ID Produto': product_id,
                    'ID Variação': v['id'],
                    'Título Variação': v['title'],
                    'SKU': v.get('sku'),
                    'Preço': v.get('price'),
                    'Estoque': v.get('inventoryQuantity'),
                    'Código de Barras': v.get('barcode'),
                    'Peso': v.get('weight'),
                    'Unidade de Peso': v.get('weightUnit'),
                    'Imagem Produto': image.get('originalSrc', ''),
                    'Imagem Variação': v['image']['originalSrc'] if v.get('image') else '',
                    'Alt Text Produto': image.get('altText', ''),
                    'Descrição Produto (HTML)': p.get('descriptionHtml'),
                    'Criado em': p.get('createdAt'),
                    'Atualizado em': p.get('updatedAt'),
                    **metafields_produto,
                    **metafields_var
                })

            cursor = product_edges[-1]['cursor'] if product_edges else None
        has_next_page = data['data']['products']['pageInfo']['hasNextPage']

    return all_data

# === Execução ===
print("Coletando dados dos produtos...")
dados = fetch_products()

df = pd.DataFrame(dados)
df.to_excel("produtos_completos_shopify.xlsx", index=False)
print("Arquivo produtos_completos_shopify.xlsx gerado com sucesso!")